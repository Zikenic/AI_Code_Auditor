"""Bulk PR discovery, batch review orchestration, overview metrics, and runtime settings API."""

from __future__ import annotations

import inspect
import logging
import math
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auditor.api.audits import REPO_NAME_RE
from auditor.api.processor import DispatcherAuditProcessor, IAuditProcessor
from auditor.api.security import require_api_token
from auditor.api.webhooks import get_audit_processor, get_session_provider
from auditor.db.models import AuditBatchRecord, AuditRecord
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db
from auditor.feedback.reporter import GitHubPRFeedbackReporter
from auditor.llm.guardrails import (
    DEFAULT_BATCH_BUDGET_USD,
    DEFAULT_MAX_FILE_BYTES,
    DEFAULT_MAX_INPUT_CHARS,
    DEFAULT_MAX_INPUT_TOKENS,
    DEFAULT_PER_AUDIT_BUDGET_USD,
    SharedBudgetTracker,
    estimate_cost_usd,
)
from auditor.orchestration.github_client import GitHubApiError, GitHubPullRequestClient

logger = logging.getLogger(__name__)

MAX_BATCH_SIZE = int(os.environ.get("AUDITOR_MAX_BATCH_SIZE", "10"))
DEFAULT_MAX_CONCURRENCY = int(os.environ.get("AUDITOR_BATCH_MAX_CONCURRENCY", "2"))

router = APIRouter(prefix="/api/v1", tags=["batches"], dependencies=[Depends(require_api_token)])

# Injectable GitHub PR client for tests
_github_pr_client: GitHubPullRequestClient | None = None

# Per-batch execution locks & active runner tracking for safe concurrency and startup reconciliation
_batch_locks_guard = threading.Lock()
_batch_locks: dict[str, threading.Lock] = {}
_active_batch_ids: set[str] = set()


class BudgetRestorationError(RuntimeError):
    """Raised when cumulative batch spending cannot be safely restored from persistent storage."""

    def __init__(self, message: str, status_code: int = 503, code: str = "BUDGET_RESTORATION_ERROR"):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def _get_batch_lock(batch_id: str) -> threading.Lock:
    with _batch_locks_guard:
        lk = _batch_locks.get(batch_id)
        if lk is None:
            lk = threading.Lock()
            _batch_locks[batch_id] = lk
        return lk


def _parse_non_negative_float(value: Any, field_name: str, audit_id: str) -> float:
    if value is None:
        return 0.0
    if isinstance(value, bool):
        raise BudgetRestorationError(
            f"Malformed boolean value for usage.{field_name} on audit {audit_id}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        )
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise BudgetRestorationError(
            f"Malformed numeric value for usage.{field_name} on audit {audit_id}: {value!r}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        ) from exc
    if math.isnan(num) or math.isinf(num) or num < 0.0:
        raise BudgetRestorationError(
            f"Invalid out-of-range value for usage.{field_name} on audit {audit_id}: {value!r}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        )
    return num


def _parse_non_negative_int(value: Any, field_name: str, audit_id: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        raise BudgetRestorationError(
            f"Malformed boolean value for usage.{field_name} on audit {audit_id}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        )
    try:
        num = int(value)
    except (TypeError, ValueError) as exc:
        raise BudgetRestorationError(
            f"Malformed integer value for usage.{field_name} on audit {audit_id}: {value!r}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        ) from exc
    if num < 0:
        raise BudgetRestorationError(
            f"Negative value for usage.{field_name} on audit {audit_id}: {value!r}.",
            status_code=409,
            code="MALFORMED_BUDGET_METADATA",
        )
    return num


def get_github_pr_client() -> GitHubPullRequestClient:
    global _github_pr_client
    if _github_pr_client is None:
        return GitHubPullRequestClient()
    return _github_pr_client


def set_github_pr_client(client: GitHubPullRequestClient | None) -> None:
    global _github_pr_client
    _github_pr_client = client


# ---------------------------------------------------------------------------
# Request / Response Schemas
# ---------------------------------------------------------------------------


class BatchPRInput(BaseModel):
    pr_number: int = Field(..., ge=1)
    title: str = Field(default="")
    author: str = Field(default="unknown")
    base_sha: str | None = Field(default=None)
    head_sha: str = Field(..., min_length=7, max_length=64)
    html_url: str | None = Field(default=None)
    base_ref: str | None = Field(default=None)
    head_ref: str | None = Field(default=None)


class BatchPreviewRequest(BaseModel):
    repository: str = Field(..., min_length=1)
    configuration: Literal["A", "B", "C", "D"] = "A"
    pull_requests: list[BatchPRInput] = Field(..., min_length=1)
    force_rescan: bool = False
    budget_limit_usd: float | None = Field(default=None, ge=0.0, le=500.0)
    per_audit_budget_usd: float | None = Field(default=None, ge=0.0, le=100.0)


class BatchCreateRequest(BaseModel):
    repository: str = Field(..., min_length=1)
    configuration: Literal["A", "B", "C", "D"] = "A"
    pull_requests: list[BatchPRInput] = Field(..., min_length=1)
    max_concurrency: int = Field(default=DEFAULT_MAX_CONCURRENCY, ge=1, le=5)
    budget_limit_usd: float | None = Field(default=DEFAULT_BATCH_BUDGET_USD, ge=0.0, le=500.0)
    per_audit_budget_usd: float | None = Field(default=DEFAULT_PER_AUDIT_BUDGET_USD, ge=0.0, le=100.0)
    publish_github_comments: bool = Field(
        default=False,
        description="Disabled by default for bulk reviews; requires explicit opt-in.",
    )
    force_rescan: bool = False
    sync: bool = Field(default=False, description="Execute batch synchronously (primarily for deterministic tests).")


class PreviousReviewInfo(BaseModel):
    audit_id: str
    status: str
    configuration: str
    head_commit: str
    finding_count: int
    same_commit: bool
    created_at: str


class DiscoveredPRResponseItem(BaseModel):
    number: int
    title: str
    author: str
    state: str
    draft: bool
    base_ref: str
    base_sha: str
    head_ref: str
    head_sha: str
    html_url: str
    created_at: str
    updated_at: str
    labels: list[str] = Field(default_factory=list)
    body_preview: str = ""
    previous_review: PreviousReviewInfo | None = None


class DiscoveredPRPageResponse(BaseModel):
    repository: str
    items: list[DiscoveredPRResponseItem]
    page: int
    per_page: int
    has_next: bool
    rate_limit_remaining: int | None = None
    rate_limit_reset: str | None = None


class BatchAuditItemResponse(BaseModel):
    audit_id: str
    pr_number: int | None
    title: str | None = None
    author: str | None = None
    head_commit: str
    base_commit: str | None
    configuration: str
    status: str
    finding_count: int
    duration_seconds: float | None = None
    error_message: str | None = None
    estimated_cost_usd: float = 0.0
    actual_cost_usd: float = 0.0
    unknown_cost_usd: float = 0.0
    total_tokens: int = 0
    retry_count: int = 0
    guardrail_warnings: list[str] = Field(default_factory=list)


class BatchRetryRequest(BaseModel):
    audit_ids: list[str] | None = Field(
        default=None,
        description="Optional list of specific failed audit IDs to retry; retries all failed if omitted.",
    )


class BatchResponse(BaseModel):
    batch_id: str
    repository: str
    configuration: str
    status: str
    max_concurrency: int
    budget_limit_usd: float | None = None
    per_audit_budget_usd: float | None = None
    estimated_cost_usd: float = 0.0
    reserved_cost_usd: float = 0.0
    actual_cost_usd: float = 0.0
    unknown_cost_usd: float = 0.0
    unknown_cost_count: int = 0
    remaining_budget_usd: float | None = None
    total_tokens: int = 0
    publish_github_comments: bool = False
    force_rescan: bool = False
    total_count: int = 0
    pending_count: int = 0
    running_count: int = 0
    completed_count: int = 0
    partial_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    skipped_items: list[dict[str, Any]] = Field(default_factory=list)
    audits: list[BatchAuditItemResponse] = Field(default_factory=list)
    created_at: str
    updated_at: str
    completed_at: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _validate_repo_name(full_name: str) -> str:
    cleaned = full_name.strip()
    if not REPO_NAME_RE.match(cleaned) or "/" not in cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_REPOSITORY_NAME",
                "message": f"Invalid repository identifier '{full_name}'. Expected 'owner/repo'.",
                "details": {"repository": full_name},
            },
        )
    return cleaned


def _estimate_pr_tokens(config: str) -> tuple[int, int]:
    """Conservative per-PR token estimate for preview/budget planning (clearly labeled as estimate)."""
    cfg = config.upper()
    if cfg == "A":
        return 0, 0
    if cfg == "B":
        return 6000, 1500
    if cfg == "C":
        return 8000, 2000
    return 11000, 2000  # Config D (diff + static + repo context)


def _serialize_batch(batch: AuditBatchRecord, include_audits: bool = True) -> BatchResponse:
    audits = list(batch.audits or [])
    counts = {"pending": 0, "running": 0, "completed": 0, "partial": 0, "failed": 0}
    audit_items: list[BatchAuditItemResponse] = []
    for a in sorted(audits, key=lambda x: (x.pr_number or 0, x.created_at)):
        if a.status in counts:
            counts[a.status] += 1
        elif a.status == "superseded":
            counts["completed"] += 1
        prov = a.provenance or {}
        usage = prov.get("usage") if isinstance(prov.get("usage"), dict) else {}
        gr = prov.get("guardrails") if isinstance(prov.get("guardrails"), dict) else {}
        if include_audits:
            audit_items.append(
                BatchAuditItemResponse(
                    audit_id=a.id,
                    pr_number=a.pr_number,
                    title=prov.get("pr_title"),
                    author=prov.get("pr_author"),
                    head_commit=a.head_commit,
                    base_commit=a.base_commit,
                    configuration=a.configuration,
                    status=a.status,
                    finding_count=len(a.findings or []),
                    duration_seconds=a.duration_seconds,
                    error_message=a.error_message,
                    estimated_cost_usd=float(usage.get("estimated_cost_usd") or 0.0),
                    actual_cost_usd=float(
                        usage.get("cumulative_actual_cost_usd", usage.get("actual_cost_usd")) or 0.0
                    ),
                    unknown_cost_usd=float(
                        usage.get("cumulative_unknown_cost_usd", usage.get("unknown_cost_usd")) or 0.0
                    ),
                    total_tokens=int(usage.get("cumulative_total_tokens", usage.get("total_tokens")) or 0),
                    retry_count=int(a.retry_count or 0),
                    guardrail_warnings=list(gr.get("warnings") or []),
                )
            )

    meta = batch.metadata_json or {}
    snap = meta.get("last_budget_snapshot") if isinstance(meta.get("last_budget_snapshot"), dict) else {}
    unknown_cost = float(meta.get("unknown_cost_usd", snap.get("unknown_cost_usd", 0.0)) or 0.0)
    unknown_count = int(meta.get("unknown_cost_count", snap.get("unknown_cost_count", 0)) or 0)
    reserved_cost = float(meta.get("reserved_cost_usd", snap.get("reserved_cost_usd", 0.0)) or 0.0)
    remaining_budget = (
        round(max(0.0, float(batch.budget_limit_usd) - batch.actual_cost_usd - unknown_cost - reserved_cost), 6)
        if batch.budget_limit_usd is not None
        else None
    )
    return BatchResponse(
        batch_id=batch.id,
        repository=batch.repository.full_name if batch.repository else "unknown",
        configuration=batch.configuration,
        status=batch.status,
        max_concurrency=batch.max_concurrency,
        budget_limit_usd=batch.budget_limit_usd,
        per_audit_budget_usd=batch.per_audit_budget_usd,
        estimated_cost_usd=round(batch.estimated_cost_usd, 6),
        reserved_cost_usd=round(reserved_cost, 6),
        actual_cost_usd=round(batch.actual_cost_usd, 6),
        unknown_cost_usd=round(unknown_cost, 6),
        unknown_cost_count=unknown_count,
        remaining_budget_usd=remaining_budget,
        total_tokens=batch.total_tokens,
        publish_github_comments=batch.publish_github_comments,
        force_rescan=batch.force_rescan,
        total_count=len(audits),
        pending_count=counts["pending"],
        running_count=counts["running"],
        completed_count=counts["completed"],
        partial_count=counts["partial"],
        failed_count=counts["failed"],
        skipped_count=batch.skipped_count,
        skipped_items=list(meta.get("skipped_items") or []),
        audits=audit_items,
        created_at=batch.created_at.isoformat(),
        updated_at=batch.updated_at.isoformat(),
        completed_at=batch.completed_at.isoformat() if batch.completed_at else None,
    )


def _build_restored_budget_tracker(
    batch_id: str,
    budget_limit_usd: float | None,
    per_audit_budget_usd: float | None,
    session_provider,
    require_valid_accounting: bool = True,
) -> SharedBudgetTracker:
    """Restore previously committed and unknown spending from DB; fail closed on any error.

    Raises BudgetRestorationError if the database query fails, the batch record is missing,
    or any audit contains malformed/negative accounting metadata.
    """
    tracker = SharedBudgetTracker(
        batch_limit_usd=budget_limit_usd,
        per_audit_limit_usd=per_audit_budget_usd,
    )
    gen = session_provider()
    sess: Session = next(gen)
    try:
        repo = AuditRepository(sess)
        batch = repo.get_batch(batch_id)
        if not batch:
            raise BudgetRestorationError(
                f"Batch '{batch_id}' not found while restoring budget accounting.",
                status_code=404,
                code="BATCH_NOT_FOUND",
            )
        committed = 0.0
        reserved = 0.0
        unknown = 0.0
        unknown_count = 0
        per_audit_committed: dict[str, float] = {}
        per_audit_reserved: dict[str, float] = {}
        per_audit_unknown: dict[str, float] = {}
        p_tok = 0
        c_tok = 0
        for a in batch.audits or []:
            prov = a.provenance
            if prov is None:
                continue
            if not isinstance(prov, dict):
                raise BudgetRestorationError(
                    f"Malformed provenance object on audit {a.id}.",
                    status_code=409,
                    code="MALFORMED_BUDGET_METADATA",
                )
            usage = prov.get("usage")
            if usage is None:
                continue
            if not isinstance(usage, dict):
                raise BudgetRestorationError(
                    f"Malformed provenance.usage object on audit {a.id}.",
                    status_code=409,
                    code="MALFORMED_BUDGET_METADATA",
                )
            a_act = _parse_non_negative_float(
                usage.get("cumulative_actual_cost_usd", usage.get("actual_cost_usd")),
                "actual_cost_usd",
                a.id,
            )
            a_res = _parse_non_negative_float(usage.get("reserved_cost_usd"), "reserved_cost_usd", a.id)
            a_unk = _parse_non_negative_float(
                usage.get("cumulative_unknown_cost_usd", usage.get("unknown_cost_usd")),
                "unknown_cost_usd",
                a.id,
            )
            if a_act > 0:
                committed += a_act
                per_audit_committed[a.id] = a_act
            if a_res > 0:
                reserved += a_res
                per_audit_reserved[a.id] = a_res
            if a_unk > 0:
                unknown += a_unk
                unknown_count += 1
                per_audit_unknown[a.id] = a_unk
            p_tok += _parse_non_negative_int(usage.get("prompt_tokens"), "prompt_tokens", a.id)
            c_tok += _parse_non_negative_int(usage.get("completion_tokens"), "completion_tokens", a.id)

        # Conservative consistency check against persisted batch-level totals
        batch_actual = _parse_non_negative_float(batch.actual_cost_usd, "batch.actual_cost_usd", batch_id)
        if batch_actual > committed + 1e-6:
            logger.warning(
                "Batch %s actual_cost_usd ($%.4f) exceeds sum of audits ($%.4f); using conservative max.",
                batch_id,
                batch_actual,
                committed,
            )
            committed = batch_actual

        meta = batch.metadata_json if isinstance(batch.metadata_json, dict) else {}
        meta_reserved = _parse_non_negative_float(meta.get("reserved_cost_usd"), "batch.reserved_cost_usd", batch_id)
        if meta_reserved > reserved + 1e-6:
            reserved = meta_reserved

        meta_unknown = _parse_non_negative_float(meta.get("unknown_cost_usd"), "batch.unknown_cost_usd", batch_id)
        if meta_unknown > unknown + 1e-6:
            unknown = meta_unknown
            unknown_count = max(unknown_count, int(meta.get("unknown_cost_count") or 1))

        tracker.restore_state(
            committed_usd=committed,
            per_audit_committed=per_audit_committed,
            reserved_usd=reserved,
            per_audit_reserved=per_audit_reserved,
            unknown_cost_usd=unknown,
            unknown_cost_count=unknown_count,
            per_audit_unknown=per_audit_unknown,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
        )
    except BudgetRestorationError:
        if require_valid_accounting:
            raise
    except Exception as exc:
        if require_valid_accounting:
            raise BudgetRestorationError(
                f"Unable to restore budget state for batch '{batch_id}': {exc}",
                status_code=503,
                code="BUDGET_RESTORATION_ERROR",
            ) from exc
        logger.warning("Skipping budget restoration for non-paid Config A batch %s: %s", batch_id, exc)
    finally:
        try:
            next(gen, None)
        except StopIteration:
            pass
    return tracker


def _preserve_prior_usage_before_retry(audit: AuditRecord) -> None:
    """Fold prior attempt cost/tokens into cumulative fields so retries never erase spending history."""
    prov = dict(audit.provenance or {})
    usage = dict(prov.get("usage") or {})
    prev_act = _parse_non_negative_float(
        usage.get("cumulative_actual_cost_usd", usage.get("actual_cost_usd")),
        "actual_cost_usd",
        audit.id,
    )
    prev_unk = _parse_non_negative_float(
        usage.get("cumulative_unknown_cost_usd", usage.get("unknown_cost_usd")),
        "unknown_cost_usd",
        audit.id,
    )
    prev_tok = _parse_non_negative_int(
        usage.get("cumulative_total_tokens", usage.get("total_tokens")),
        "total_tokens",
        audit.id,
    )
    usage["cumulative_actual_cost_usd"] = round(prev_act, 6)
    usage["cumulative_unknown_cost_usd"] = round(prev_unk, 6)
    usage["cumulative_total_tokens"] = prev_tok
    # Clear per-attempt slots so next attempt adds cleanly without double-counting
    usage["actual_cost_usd"] = 0.0
    usage["unknown_cost_usd"] = 0.0
    usage["total_tokens"] = 0
    usage["attempts"] = int(usage.get("attempts") or 1) + 1
    prov["usage"] = usage
    audit.provenance = prov


def _invoke_processor(
    processor: IAuditProcessor,
    audit_id: str,
    session: Session,
    claim_token: str | None,
    worker_id: str | None,
) -> None:
    """Invoke process_audit using signature inspection (never broad TypeError retry)."""
    sig = inspect.signature(processor.process_audit)
    params = sig.parameters
    accepts_kwargs = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    kwargs: dict[str, Any] = {}
    if accepts_kwargs or "claim_token" in params:
        kwargs["claim_token"] = claim_token
    if accepts_kwargs or "worker_id" in params:
        kwargs["worker_id"] = worker_id
    processor.process_audit(audit_id, session, **kwargs)


def _run_batch_audit_ids(
    batch_id: str,
    audit_ids: list[str],
    max_concurrency: int,
    budget_limit_usd: float | None,
    per_audit_budget_usd: float | None,
    base_processor: IAuditProcessor,
    lease_seconds: float = 120.0,
    heartbeat_interval_seconds: float | None = None,
    is_paid_config: bool = True,
) -> None:
    """Execute batch audit IDs using durable atomic claiming, periodic heartbeats, and persistent budgets."""
    session_provider = get_session_provider()
    batch_lock = _get_batch_lock(batch_id)
    effective_hb = (
        heartbeat_interval_seconds
        if heartbeat_interval_seconds is not None
        else max(0.5, min(5.0, lease_seconds / 4.0))
    )

    with batch_lock:
        with _batch_locks_guard:
            _active_batch_ids.add(batch_id)
        try:
            shared_budget = _build_restored_budget_tracker(
                batch_id=batch_id,
                budget_limit_usd=budget_limit_usd,
                per_audit_budget_usd=per_audit_budget_usd,
                session_provider=session_provider,
                require_valid_accounting=is_paid_config,
            )

            # Durably persist each reservation BEFORE external LLM dispatch
            def _persist_reservation(aid: str, audit_reserved: float, batch_reserved: float, ticket_id: str) -> None:
                res_gen = session_provider()
                res_sess: Session = next(res_gen)
                try:
                    res_repo = AuditRepository(res_sess)
                    a_rec = res_repo.get_audit(aid)
                    if a_rec is not None:
                        prov = dict(a_rec.provenance or {})
                        usage = dict(prov.get("usage") or {})
                        usage["reserved_cost_usd"] = round(audit_reserved, 6)
                        usage["reservation_ticket_id"] = ticket_id
                        prov["usage"] = usage
                        a_rec.provenance = prov
                    b_rec = res_repo.get_batch(batch_id)
                    if b_rec is not None:
                        meta = dict(b_rec.metadata_json or {})
                        meta["reserved_cost_usd"] = round(batch_reserved, 6)
                        b_rec.metadata_json = meta
                    res_sess.commit()
                except Exception:
                    res_sess.rollback()
                    raise
                finally:
                    try:
                        next(res_gen, None)
                    except StopIteration:
                        pass

            reconciled_audit_ids: set[str] = set()
            reconciled_lock = threading.Lock()

            def _persist_reconcile(
                aid: str,
                audit_committed: float,
                batch_committed: float,
                audit_reserved: float,
                batch_reserved: float,
                chunk_p_tokens: int,
                chunk_c_tokens: int,
                ticket_id: str,
            ) -> None:
                with reconciled_lock:
                    reconciled_audit_ids.add(aid)
                rec_gen = session_provider()
                rec_sess: Session = next(rec_gen)
                try:
                    rec_repo = AuditRepository(rec_sess)
                    a_rec = rec_repo.get_audit(aid)
                    if a_rec is not None:
                        prov = dict(a_rec.provenance or {})
                        usage = dict(prov.get("usage") or {})
                        seen_tickets = list(usage.get("reconciled_ticket_ids") or [])
                        if ticket_id not in seen_tickets:
                            seen_tickets.append(ticket_id)
                            usage["reconciled_ticket_ids"] = seen_tickets
                            usage["prompt_tokens"] = int(usage.get("prompt_tokens") or 0) + chunk_p_tokens
                            usage["completion_tokens"] = int(usage.get("completion_tokens") or 0) + chunk_c_tokens
                            usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
                            prev_cum_tok = int(usage.get("cumulative_total_tokens") or 0)
                            usage["cumulative_total_tokens"] = prev_cum_tok + chunk_p_tokens + chunk_c_tokens
                        usage["cumulative_actual_cost_usd"] = round(audit_committed, 6)
                        usage["actual_cost_usd"] = round(audit_committed, 6)
                        usage["reserved_cost_usd"] = round(audit_reserved, 6)
                        prov["usage"] = usage
                        a_rec.provenance = prov
                    b_rec = rec_repo.get_batch(batch_id)
                    if b_rec is not None:
                        b_rec.actual_cost_usd = round(max(float(b_rec.actual_cost_usd or 0.0), batch_committed), 6)
                        meta = dict(b_rec.metadata_json or {})
                        meta["reserved_cost_usd"] = round(batch_reserved, 6)
                        b_rec.metadata_json = meta
                    rec_sess.commit()
                except Exception:
                    rec_sess.rollback()
                    raise
                finally:
                    try:
                        next(rec_gen, None)
                    except StopIteration:
                        pass

            def _persist_unknown(
                aid: str,
                audit_unknown: float,
                batch_unknown: float,
                batch_unknown_count: int,
                audit_reserved: float,
                batch_reserved: float,
                ticket_id: str,
            ) -> None:
                with reconciled_lock:
                    reconciled_audit_ids.add(aid)
                unk_gen = session_provider()
                unk_sess: Session = next(unk_gen)
                try:
                    unk_repo = AuditRepository(unk_sess)
                    a_rec = unk_repo.get_audit(aid)
                    if a_rec is not None:
                        prov = dict(a_rec.provenance or {})
                        usage = dict(prov.get("usage") or {})
                        usage["cumulative_unknown_cost_usd"] = round(audit_unknown, 6)
                        usage["unknown_cost_usd"] = round(audit_unknown, 6)
                        usage["reserved_cost_usd"] = round(audit_reserved, 6)
                        prov["usage"] = usage
                        a_rec.provenance = prov
                    b_rec = unk_repo.get_batch(batch_id)
                    if b_rec is not None:
                        meta = dict(b_rec.metadata_json or {})
                        meta["unknown_cost_usd"] = round(batch_unknown, 6)
                        meta["unknown_cost_count"] = max(int(meta.get("unknown_cost_count") or 0), batch_unknown_count)
                        meta["reserved_cost_usd"] = round(batch_reserved, 6)
                        b_rec.metadata_json = meta
                    unk_sess.commit()
                except Exception:
                    unk_sess.rollback()
                    raise
                finally:
                    try:
                        next(unk_gen, None)
                    except StopIteration:
                        pass

            shared_budget.on_reserve = _persist_reservation
            shared_budget.on_reconcile = _persist_reconcile
            shared_budget.on_unknown = _persist_unknown

            if isinstance(base_processor, DispatcherAuditProcessor) and getattr(
                base_processor, "_use_production_factory", False
            ):
                worker_processor: IAuditProcessor = DispatcherAuditProcessor(
                    workspace_provider=base_processor.workspace_provider,
                    feedback_reporter=base_processor.feedback_reporter,
                    env_path=base_processor.env_path,
                    budget_tracker=shared_budget,
                )
            else:
                worker_processor = base_processor

            def _run_single(aid: str) -> None:
                worker_id = f"batch-{batch_id[:8]}-{threading.get_ident()}"
                claim_gen = session_provider()
                claim_sess: Session = next(claim_gen)
                claim_token: str | None = None
                prior_actual = 0.0
                prior_unknown = 0.0
                prior_tokens = 0
                try:
                    claim_repo = AuditRepository(claim_sess)
                    claimed = claim_repo.claim_specific_job(
                        aid, worker_id=worker_id, lease_seconds=max(1, int(math.ceil(lease_seconds)))
                    )
                    if not claimed:
                        claim_sess.rollback()
                        logger.info("Batch %s skipping audit %s (already claimed or not pending).", batch_id, aid)
                        return
                    claim_token = claimed.claim_token
                    u = (
                        (claimed.provenance or {}).get("usage")
                        if isinstance((claimed.provenance or {}).get("usage"), dict)
                        else {}
                    )
                    prior_actual = float(u.get("cumulative_actual_cost_usd", 0.0) or 0.0)
                    prior_unknown = float(u.get("cumulative_unknown_cost_usd", 0.0) or 0.0)
                    prior_tokens = int(u.get("cumulative_total_tokens", 0) or 0)
                    claim_sess.commit()
                except Exception as exc:
                    claim_sess.rollback()
                    logger.exception("Batch %s failed claiming audit %s: %s", batch_id, aid, exc)
                    return
                finally:
                    try:
                        next(claim_gen, None)
                    except StopIteration:
                        pass

                # Start dedicated heartbeat thread using its own DB session
                stop_hb = threading.Event()

                def _heartbeat_loop() -> None:
                    while not stop_hb.wait(timeout=effective_hb):
                        hb_gen = session_provider()
                        hb_sess: Session = next(hb_gen)
                        try:
                            renewed = AuditRepository(hb_sess).heartbeat_audit(
                                aid, worker_id=worker_id, claim_token=claim_token
                            )
                            hb_sess.commit()
                            if not renewed:
                                # Ownership lost or audit reached terminal state: stop renewing.
                                return
                        except Exception as hb_err:
                            hb_sess.rollback()
                            logger.debug("Batch heartbeat error for %s: %s", aid, hb_err)
                        finally:
                            try:
                                next(hb_gen, None)
                            except StopIteration:
                                pass

                hb_thread = threading.Thread(target=_heartbeat_loop, daemon=True, name=f"hb-{aid[:8]}")
                hb_thread.start()

                gen = session_provider()
                sess: Session = next(gen)
                try:
                    _invoke_processor(worker_processor, aid, sess, claim_token=claim_token, worker_id=worker_id)

                    repo = AuditRepository(sess)
                    rec = repo.get_audit(aid)
                    if rec:
                        prov = dict(rec.provenance or {})
                        usage = dict(prov.get("usage") or {})
                        with reconciled_lock:
                            tracked_durably = aid in reconciled_audit_ids
                        if tracked_durably:
                            # Authoritative cumulative totals already persisted per chunk by SharedBudgetTracker
                            snap_a = shared_budget.audit_usage(aid)
                            usage["cumulative_actual_cost_usd"] = round(snap_a["actual_cost_usd"], 6)
                            usage["cumulative_unknown_cost_usd"] = round(snap_a["unknown_cost_usd"], 6)
                            usage["reserved_cost_usd"] = round(snap_a["reserved_cost_usd"], 6)
                            cur_tok = int(usage.get("total_tokens") or 0)
                            usage["cumulative_total_tokens"] = max(
                                int(usage.get("cumulative_total_tokens") or 0),
                                prior_tokens + cur_tok,
                            )
                        else:
                            cur_act = float(usage.get("actual_cost_usd") or 0.0)
                            cur_unk = float(usage.get("unknown_cost_usd") or 0.0)
                            cur_tok = int(usage.get("total_tokens") or 0)
                            usage["cumulative_actual_cost_usd"] = round(prior_actual + cur_act, 6)
                            usage["cumulative_unknown_cost_usd"] = round(prior_unknown + cur_unk, 6)
                            usage["cumulative_total_tokens"] = prior_tokens + cur_tok
                        prov["usage"] = usage
                        rec.provenance = prov
                        sess.commit()
                    repo.update_batch_rollup(batch_id)
                    sess.commit()
                except Exception as exc:
                    logger.exception("Batch %s audit %s raised unexpected error: %s", batch_id, aid, exc)
                    try:
                        sess.rollback()
                        repo = AuditRepository(sess)
                        rec = repo.get_audit(aid)
                        if rec and rec.status not in ("completed", "partial", "failed"):
                            repo.update_audit_status(
                                aid,
                                status="failed",
                                error_message=str(exc),
                                claim_token=claim_token,
                                worker_id=worker_id,
                            )
                            sess.commit()
                        repo.update_batch_rollup(batch_id)
                        sess.commit()
                    except Exception:
                        sess.rollback()
                finally:
                    stop_hb.set()
                    hb_thread.join(timeout=2.0)
                    try:
                        next(gen, None)
                    except StopIteration:
                        pass

            max_workers = max(1, min(max_concurrency, len(audit_ids) or 1, 5))
            with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix=f"batch-{batch_id[:8]}") as pool:
                futures = [pool.submit(_run_single, aid) for aid in audit_ids]
                for fut in futures:
                    try:
                        fut.result()
                    except Exception:
                        pass

            # Final batch rollup & budget snapshot persistence
            gen = session_provider()
            sess = next(gen)
            try:
                repo = AuditRepository(sess)
                batch = repo.update_batch_rollup(batch_id)
                if batch:
                    snap = shared_budget.snapshot()
                    meta = dict(batch.metadata_json or {})
                    meta["last_budget_snapshot"] = snap
                    meta["unknown_cost_usd"] = max(
                        float(meta.get("unknown_cost_usd") or 0.0), float(snap["unknown_cost_usd"])
                    )
                    meta["unknown_cost_count"] = max(
                        int(meta.get("unknown_cost_count") or 0), int(snap["unknown_cost_count"])
                    )
                    batch.metadata_json = meta
                    if snap["actual_cost_usd"] > 0 and batch.actual_cost_usd == 0.0:
                        batch.actual_cost_usd = snap["actual_cost_usd"]
                    sess.commit()
            except Exception as exc:
                logger.exception("Failed finalizing batch %s rollup: %s", batch_id, exc)
                sess.rollback()
            finally:
                try:
                    next(gen, None)
                except StopIteration:
                    pass
        finally:
            with _batch_locks_guard:
                _active_batch_ids.discard(batch_id)


def reconcile_unfinished_batches(session_provider=None, lease_seconds: int = 120) -> dict[str, int]:
    """Safely reconcile unfinished batches after restart without silently re-spending money.

    - Completed and partial audits are untouched.
    - Active running claims (fresh heartbeat) are untouched.
    - Expired running claims transition to 'failed' (eligible for explicit retry).
    - Interrupted pending audits with no live executor transition their batch to 'paused'
      so users can explicitly inspect budget state and resume.
    """
    provider = session_provider or get_session_provider()
    gen = provider()
    sess: Session = next(gen)
    expired_total = 0
    batches_paused = 0
    batches_finalized = 0
    try:
        from sqlalchemy import select as sa_select

        repo = AuditRepository(sess)
        active_ids_copy: set[str]
        with _batch_locks_guard:
            active_ids_copy = set(_active_batch_ids)

        stmt = sa_select(AuditBatchRecord).where(AuditBatchRecord.status.in_(["pending", "running", "paused"]))
        candidates = list(sess.scalars(stmt).all())
        for batch in candidates:
            if batch.id in active_ids_copy:
                continue
            exp = repo.recover_stale_batch_jobs(batch.id, lease_seconds=lease_seconds)
            expired_total += exp
            sess.flush()
            refreshed = repo.get_batch(batch.id)
            if not refreshed:
                continue
            statuses = [a.status for a in (refreshed.audits or [])]
            has_pending = any(s == "pending" for s in statuses)
            has_live_running = any(s == "running" for s in statuses)
            if has_pending:
                # Always preserve actual/unknown cost rollup and keep batch paused requiring explicit resume.
                was_paused = refreshed.status == "paused"
                repo.update_batch_rollup(refreshed.id)
                refreshed.status = "paused"
                refreshed.completed_at = None
                meta = dict(refreshed.metadata_json or {})
                meta["recovery_reason"] = "interrupted_pending_requires_resume"
                refreshed.metadata_json = meta
                if not was_paused:
                    batches_paused += 1
            elif not has_live_running:
                repo.update_batch_rollup(refreshed.id)
                batches_finalized += 1
        sess.commit()
    except Exception:
        sess.rollback()
        raise
    finally:
        try:
            next(gen, None)
        except StopIteration:
            pass
    return {
        "expired_recovered": expired_total,
        "batches_paused": batches_paused,
        "batches_finalized": batches_finalized,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/repositories/{owner}/{repo_name}/pulls", response_model=DiscoveredPRPageResponse)
def discover_repository_pulls(
    owner: str,
    repo_name: str,
    state: str = Query(default="open", pattern="^(open|closed|all)$"),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),  # noqa: B008
) -> DiscoveredPRPageResponse:
    """Manually fetch pull requests from GitHub REST API without configuring a webhook."""
    full_name = _validate_repo_name(f"{owner}/{repo_name}")
    client = get_github_pr_client()
    try:
        pr_page = client.list_pull_requests(
            repository_full_name=full_name,
            state=state,
            page=page,
            per_page=per_page,
        )
    except GitHubApiError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc), "details": exc.details},
        ) from exc

    repo = AuditRepository(db)
    repo_rec = repo.get_repository_by_name(full_name)
    items: list[DiscoveredPRResponseItem] = []
    for pr in pr_page.items:
        prev: PreviousReviewInfo | None = None
        if repo_rec:
            latest = repo.get_latest_audit_for_pr(repo_rec.id, pr.number)
            if latest:
                prev = PreviousReviewInfo(
                    audit_id=latest.id,
                    status=latest.status,
                    configuration=latest.configuration,
                    head_commit=latest.head_commit,
                    finding_count=len(latest.findings or []),
                    same_commit=(latest.head_commit.lower() == pr.head_sha.lower()),
                    created_at=latest.created_at.isoformat(),
                )
        items.append(
            DiscoveredPRResponseItem(
                number=pr.number,
                title=pr.title,
                author=pr.author,
                state=pr.state,
                draft=pr.draft,
                base_ref=pr.base_ref,
                base_sha=pr.base_sha,
                head_ref=pr.head_ref,
                head_sha=pr.head_sha,
                html_url=pr.html_url,
                created_at=pr.created_at,
                updated_at=pr.updated_at,
                labels=pr.labels,
                body_preview=pr.body_preview,
                previous_review=prev,
            )
        )

    return DiscoveredPRPageResponse(
        repository=full_name,
        items=items,
        page=pr_page.page,
        per_page=pr_page.per_page,
        has_next=pr_page.has_next,
        rate_limit_remaining=pr_page.rate_limit_remaining,
        rate_limit_reset=pr_page.rate_limit_reset,
    )


@router.post("/batches/preview")
def preview_batch_review(
    payload: BatchPreviewRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Preview workload, duplicate detection, and estimated AI consumption before starting a batch."""
    full_name = _validate_repo_name(payload.repository)
    if len(payload.pull_requests) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "BATCH_SIZE_EXCEEDED",
                "message": f"Batch size {len(payload.pull_requests)} exceeds configured limit of {MAX_BATCH_SIZE} PRs.",
                "details": {"max_batch_size": MAX_BATCH_SIZE, "requested": len(payload.pull_requests)},
            },
        )

    repo = AuditRepository(db)
    repo_rec = repo.get_repository_by_name(full_name)
    est_in, est_out = _estimate_pr_tokens(payload.configuration)
    per_pr_cost = estimate_cost_usd(est_in, est_out)

    will_run: list[dict[str, Any]] = []
    will_skip: list[dict[str, Any]] = []
    seen_keys: set[tuple[int, str]] = set()

    for pr in payload.pull_requests:
        key = (pr.pr_number, pr.head_sha.lower())
        if key in seen_keys:
            will_skip.append({"pr_number": pr.pr_number, "head_sha": pr.head_sha, "reason": "duplicate_in_request"})
            continue
        seen_keys.add(key)
        if not payload.force_rescan and repo_rec:
            existing = repo.get_active_audit_for_pr(
                repository_id=repo_rec.id,
                head_commit=pr.head_sha,
                pr_number=pr.pr_number,
                configuration=payload.configuration,
            )
            if existing:
                will_skip.append(
                    {
                        "pr_number": pr.pr_number,
                        "head_sha": pr.head_sha,
                        "reason": f"already_{existing.status}",
                        "existing_audit_id": existing.id,
                    }
                )
                continue
        will_run.append(
            {
                "pr_number": pr.pr_number,
                "title": pr.title,
                "head_sha": pr.head_sha,
                "estimated_tokens": est_in + est_out,
                "estimated_cost_usd": per_pr_cost,
            }
        )

    total_est_cost = round(len(will_run) * per_pr_cost, 6)
    exceeds_budget = payload.budget_limit_usd is not None and total_est_cost > payload.budget_limit_usd
    return {
        "repository": full_name,
        "configuration": payload.configuration,
        "max_batch_size": MAX_BATCH_SIZE,
        "to_run_count": len(will_run),
        "skipped_count": len(will_skip),
        "will_run": will_run,
        "will_skip": will_skip,
        "estimated_prompt_tokens_total": len(will_run) * est_in,
        "estimated_completion_tokens_total": len(will_run) * est_out,
        "estimated_total_tokens": len(will_run) * (est_in + est_out),
        "estimated_cost_usd": total_est_cost,
        "is_estimate": True,
        "budget_limit_usd": payload.budget_limit_usd,
        "exceeds_batch_budget_estimate": exceeds_budget,
        "note": "Token and cost figures are heuristic estimates based on selected configuration and may differ from actual API billing.",
    }


@router.post("/batches", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch_review(
    payload: BatchCreateRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> BatchResponse:
    """Create and launch a webhook-independent bulk PR review batch."""
    full_name = _validate_repo_name(payload.repository)
    if len(payload.pull_requests) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "BATCH_SIZE_EXCEEDED",
                "message": f"Batch size {len(payload.pull_requests)} exceeds configured limit of {MAX_BATCH_SIZE} PRs.",
                "details": {"max_batch_size": MAX_BATCH_SIZE, "requested": len(payload.pull_requests)},
            },
        )

    repo = AuditRepository(db)
    repo_rec = repo.get_or_create_repository(full_name=full_name, html_url=f"https://github.com/{full_name}")

    est_in, est_out = _estimate_pr_tokens(payload.configuration)
    per_pr_cost = estimate_cost_usd(est_in, est_out)

    accepted_prs: list[BatchPRInput] = []
    skipped_items: list[dict[str, Any]] = []
    seen_keys: set[tuple[int, str]] = set()

    for pr in payload.pull_requests:
        key = (pr.pr_number, pr.head_sha.lower())
        if key in seen_keys:
            skipped_items.append({"pr_number": pr.pr_number, "head_sha": pr.head_sha, "reason": "duplicate_in_request"})
            continue
        seen_keys.add(key)

        if not payload.force_rescan:
            existing = repo.get_active_audit_for_pr(
                repository_id=repo_rec.id,
                head_commit=pr.head_sha,
                pr_number=pr.pr_number,
                configuration=payload.configuration,
            )
            if existing:
                skipped_items.append(
                    {
                        "pr_number": pr.pr_number,
                        "head_sha": pr.head_sha,
                        "reason": f"duplicate_existing_{existing.status}",
                        "existing_audit_id": existing.id,
                    }
                )
                continue
        accepted_prs.append(pr)

    total_est_cost = round(len(accepted_prs) * per_pr_cost, 6)
    batch = repo.create_batch(
        repository_id=repo_rec.id,
        configuration=payload.configuration,
        max_concurrency=payload.max_concurrency,
        budget_limit_usd=payload.budget_limit_usd,
        per_audit_budget_usd=payload.per_audit_budget_usd,
        estimated_cost_usd=total_est_cost,
        publish_github_comments=payload.publish_github_comments,
        force_rescan=payload.force_rescan,
        skipped_count=len(skipped_items),
        metadata_json={"skipped_items": skipped_items},
    )

    created_audit_ids: list[str] = []
    for pr in accepted_prs:
        prov: dict[str, Any] = {
            "trigger": "bulk_pr_manual",
            "batch_id": batch.id,
            "publish_github_comments": payload.publish_github_comments,
            "pr_title": pr.title,
            "pr_author": pr.author,
            "pr_url": pr.html_url,
            "base_ref": pr.base_ref,
            "head_ref": pr.head_ref,
            "usage": {
                "estimated_cost_usd": per_pr_cost,
                "actual_cost_usd": 0.0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        }
        audit = repo.create_audit(
            repository_id=repo_rec.id,
            batch_id=batch.id,
            request_id=f"batch-{uuid.uuid4().hex[:16]}",
            head_commit=pr.head_sha,
            base_commit=pr.base_sha,
            pr_number=pr.pr_number,
            configuration=payload.configuration,
            provenance=prov,
        )
        created_audit_ids.append(audit.id)

    if not created_audit_ids:
        batch.status = "completed"
    db.commit()

    processor = get_audit_processor()
    if created_audit_ids:
        if payload.sync:
            _run_batch_audit_ids(
                batch_id=batch.id,
                audit_ids=created_audit_ids,
                max_concurrency=payload.max_concurrency,
                budget_limit_usd=payload.budget_limit_usd,
                per_audit_budget_usd=payload.per_audit_budget_usd,
                base_processor=processor,
            )
            db.expire_all()
        else:
            t = threading.Thread(
                target=_run_batch_audit_ids,
                kwargs={
                    "batch_id": batch.id,
                    "audit_ids": created_audit_ids,
                    "max_concurrency": payload.max_concurrency,
                    "budget_limit_usd": payload.budget_limit_usd,
                    "per_audit_budget_usd": payload.per_audit_budget_usd,
                    "base_processor": processor,
                },
                daemon=True,
                name=f"batch-runner-{batch.id[:8]}",
            )
            t.start()

    refreshed = repo.get_batch(batch.id)
    assert refreshed is not None
    return _serialize_batch(refreshed)


@router.get("/batches")
def list_batches(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """List bulk PR review batches with summary progress counts."""
    repo = AuditRepository(db)
    batches, total = repo.list_batches(limit=limit, offset=offset)
    return {
        "items": [_serialize_batch(b, include_audits=False).model_dump() for b in batches],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/batches/reconcile")
def trigger_batch_reconciliation() -> dict[str, int]:
    """Manually trigger idempotent reconciliation of interrupted batches."""
    return reconcile_unfinished_batches(get_session_provider())


@router.get("/batches/{batch_id}", response_model=BatchResponse)
def get_batch_detail(
    batch_id: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> BatchResponse:
    """Read-only batch detail endpoint (never mutates running jobs during polling)."""
    repo = AuditRepository(db)
    batch = repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "BATCH_NOT_FOUND", "message": f"Batch '{batch_id}' does not exist.", "details": None},
        )
    return _serialize_batch(batch, include_audits=True)


def _dispatch_retry(
    batch: AuditBatchRecord,
    target_audits: list[AuditRecord],
    sync: bool,
    db: Session,
) -> BatchResponse:
    repo = AuditRepository(db)
    is_paid = batch.configuration.upper() != "A"
    # Fail closed BEFORE mutating audit statuses if budget restoration fails for paid configs
    try:
        _build_restored_budget_tracker(
            batch_id=batch.id,
            budget_limit_usd=batch.budget_limit_usd,
            per_audit_budget_usd=batch.per_audit_budget_usd,
            session_provider=get_session_provider(),
            require_valid_accounting=is_paid,
        )
    except BudgetRestorationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc), "details": {"batch_id": batch.id}},
        ) from exc

    retry_ids: list[str] = []
    try:
        for audit in target_audits:
            _preserve_prior_usage_before_retry(audit)
            audit.status = "pending"
            audit.error_message = None
            audit.completed_at = None
            audit.locked_by = None
            audit.locked_at = None
            audit.claim_token = None
            retry_ids.append(audit.id)
    except BudgetRestorationError as exc:
        db.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc), "details": {"batch_id": batch.id}},
        ) from exc

    if not retry_ids:
        return _serialize_batch(batch, include_audits=True)

    batch.status = "running"
    batch.completed_at = None
    db.commit()

    processor = get_audit_processor()
    if sync:
        _run_batch_audit_ids(
            batch_id=batch.id,
            audit_ids=retry_ids,
            max_concurrency=batch.max_concurrency,
            budget_limit_usd=batch.budget_limit_usd,
            per_audit_budget_usd=batch.per_audit_budget_usd,
            base_processor=processor,
            is_paid_config=is_paid,
        )
        db.expire_all()
    else:
        t = threading.Thread(
            target=_run_batch_audit_ids,
            kwargs={
                "batch_id": batch.id,
                "audit_ids": retry_ids,
                "max_concurrency": batch.max_concurrency,
                "budget_limit_usd": batch.budget_limit_usd,
                "per_audit_budget_usd": batch.per_audit_budget_usd,
                "base_processor": processor,
                "is_paid_config": is_paid,
            },
            daemon=True,
            name=f"batch-retry-{batch.id[:8]}",
        )
        t.start()

    refreshed = repo.get_batch(batch.id)
    assert refreshed is not None
    return _serialize_batch(refreshed, include_audits=True)


@router.post("/batches/{batch_id}/resume", response_model=BatchResponse)
def resume_paused_batch(
    batch_id: str,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),  # noqa: B008
) -> BatchResponse:
    """Explicitly resume pending audits in an interrupted/paused batch after validating budget state."""
    repo = AuditRepository(db)
    batch = repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "BATCH_NOT_FOUND", "message": f"Batch '{batch_id}' does not exist.", "details": None},
        )
    pending_ids = [a.id for a in (batch.audits or []) if a.status == "pending"]
    if not pending_ids:
        repo.update_batch_rollup(batch.id)
        db.commit()
        refreshed = repo.get_batch(batch.id)
        assert refreshed is not None
        return _serialize_batch(refreshed, include_audits=True)

    is_paid = batch.configuration.upper() != "A"
    try:
        _build_restored_budget_tracker(
            batch_id=batch.id,
            budget_limit_usd=batch.budget_limit_usd,
            per_audit_budget_usd=batch.per_audit_budget_usd,
            session_provider=get_session_provider(),
            require_valid_accounting=is_paid,
        )
    except BudgetRestorationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc), "details": {"batch_id": batch.id}},
        ) from exc

    batch.status = "running"
    meta = dict(batch.metadata_json or {})
    meta.pop("recovery_reason", None)
    batch.metadata_json = meta
    db.commit()

    processor = get_audit_processor()
    if sync:
        _run_batch_audit_ids(
            batch_id=batch.id,
            audit_ids=pending_ids,
            max_concurrency=batch.max_concurrency,
            budget_limit_usd=batch.budget_limit_usd,
            per_audit_budget_usd=batch.per_audit_budget_usd,
            base_processor=processor,
            is_paid_config=is_paid,
        )
        db.expire_all()
    else:
        t = threading.Thread(
            target=_run_batch_audit_ids,
            kwargs={
                "batch_id": batch.id,
                "audit_ids": pending_ids,
                "max_concurrency": batch.max_concurrency,
                "budget_limit_usd": batch.budget_limit_usd,
                "per_audit_budget_usd": batch.per_audit_budget_usd,
                "base_processor": processor,
                "is_paid_config": is_paid,
            },
            daemon=True,
            name=f"batch-resume-{batch.id[:8]}",
        )
        t.start()

    refreshed = repo.get_batch(batch.id)
    assert refreshed is not None
    return _serialize_batch(refreshed, include_audits=True)


@router.post("/batches/{batch_id}/retry-failed", response_model=BatchResponse)
def retry_failed_batch_jobs(
    batch_id: str,
    sync: bool = Query(default=False),
    payload: BatchRetryRequest | None = None,
    db: Session = Depends(get_db),  # noqa: B008
) -> BatchResponse:
    """Retry failed audits in a batch (all failed by default, or specific audit_ids if provided)."""
    repo = AuditRepository(db)
    batch = repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "BATCH_NOT_FOUND", "message": f"Batch '{batch_id}' does not exist.", "details": None},
        )

    allowed_ids = set(payload.audit_ids) if (payload and payload.audit_ids) else None
    targets = [
        a
        for a in (batch.audits or [])
        if a.status == "failed" and (allowed_ids is None or a.id in allowed_ids)
    ]
    return _dispatch_retry(batch, targets, sync=sync, db=db)


@router.post("/batches/{batch_id}/audits/{audit_id}/retry", response_model=BatchResponse)
def retry_single_batch_audit(
    batch_id: str,
    audit_id: str,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),  # noqa: B008
) -> BatchResponse:
    """Independently retry one failed audit within a batch while preserving all other audits and cumulative budget."""
    repo = AuditRepository(db)
    batch = repo.get_batch(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "BATCH_NOT_FOUND", "message": f"Batch '{batch_id}' does not exist.", "details": None},
        )

    target = next((a for a in (batch.audits or []) if a.id == audit_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "AUDIT_NOT_IN_BATCH",
                "message": f"Audit '{audit_id}' does not belong to batch '{batch_id}'.",
                "details": None,
            },
        )
    if target.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "AUDIT_NOT_RETRYABLE",
                "message": f"Audit '{audit_id}' is in status '{target.status}' and cannot be retried.",
                "details": None,
            },
        )
    return _dispatch_retry(batch, [target], sync=sync, db=db)


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)) -> dict[str, Any]:  # noqa: B008
    """Return live dashboard statistics aggregated from persistent database records."""
    repo = AuditRepository(db)
    stats = repo.get_overview_stats()
    recent_items: list[dict[str, Any]] = []
    for a in stats.pop("recent_audits"):
        recent_items.append(
            {
                "audit_id": a.id,
                "batch_id": a.batch_id,
                "repository": a.repository.full_name if a.repository else "unknown",
                "pr_number": a.pr_number,
                "configuration": a.configuration,
                "status": a.status,
                "finding_count": len(a.findings or []),
                "duration_seconds": a.duration_seconds,
                "created_at": a.created_at.isoformat(),
            }
        )
    stats["recent_activity"] = recent_items
    return stats


@router.get("/settings/runtime")
def get_runtime_settings() -> dict[str, Any]:
    """Return safe, non-secret runtime configuration and guardrail limits."""
    import auditor.llm.credentials as credentials_mod

    llm_configured = False
    llm_model = None
    try:
        creds = credentials_mod.load_gateway_credentials()
        llm_configured = True
        llm_model = creds.model_id
    except Exception:
        llm_configured = False

    return {
        "max_batch_size": MAX_BATCH_SIZE,
        "default_max_concurrency": DEFAULT_MAX_CONCURRENCY,
        "default_per_audit_budget_usd": DEFAULT_PER_AUDIT_BUDGET_USD,
        "default_batch_budget_usd": DEFAULT_BATCH_BUDGET_USD,
        "max_input_chars": DEFAULT_MAX_INPUT_CHARS,
        "max_input_tokens": DEFAULT_MAX_INPUT_TOKENS,
        "max_file_bytes": DEFAULT_MAX_FILE_BYTES,
        "github_token_configured": bool(os.environ.get("GITHUB_TOKEN", "").strip()),
        "github_feedback_enabled": os.environ.get("GITHUB_FEEDBACK_ENABLED", "").lower() in ("true", "1", "yes"),
        "llm_credentials_configured": llm_configured,
        "llm_model": llm_model,
        "api_auth_enabled": bool(os.environ.get("AUDITOR_API_TOKEN", "").strip()),
    }


@router.post("/audits/{audit_id}/publish-feedback")
def approve_and_publish_feedback(
    audit_id: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Explicit human-approved publication of audit summary comment to GitHub PR."""
    repo = AuditRepository(db)
    audit: AuditRecord | None = repo.get_audit(audit_id)
    if not audit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "AUDIT_NOT_FOUND", "message": f"Audit '{audit_id}' does not exist.", "details": None},
        )
    reporter = GitHubPRFeedbackReporter(enabled=True)
    result = reporter.publish_audit_feedback(audit_id, db)
    return {
        "audit_id": audit_id,
        "status": result.status.value,
        "comment_id": result.comment_id,
        "message": result.message,
        "error": result.error,
    }
