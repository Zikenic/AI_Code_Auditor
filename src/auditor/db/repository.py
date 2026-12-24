"""Repository and CRUD operations for audit entities."""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from auditor.db.models import AuditBatchRecord, AuditRecord, FindingRecord, RepositoryRecord
from auditor.models.finding import PredictedFinding

logger = logging.getLogger(__name__)


class AuditRepository:
    """Encapsulates transactional CRUD operations for repositories, audits, and findings."""

    def __init__(self, session: Session):
        self.session = session

    def get_or_create_repository(
        self,
        full_name: str,
        html_url: str | None = None,
    ) -> RepositoryRecord:
        """Retrieve existing repository record or create a new one."""
        stmt = select(RepositoryRecord).where(RepositoryRecord.full_name == full_name)
        repo = self.session.scalar(stmt)
        if repo is None:
            repo = RepositoryRecord(full_name=full_name, html_url=html_url)
            self.session.add(repo)
            self.session.flush()
        return repo

    def get_audit_by_delivery_id(self, delivery_id: str) -> AuditRecord | None:
        """Retrieve audit by GitHub delivery identifier (for idempotency)."""
        stmt = select(AuditRecord).where(AuditRecord.delivery_id == delivery_id)
        return self.session.scalar(stmt)

    def get_audit(self, audit_id: str) -> AuditRecord | None:
        """Retrieve audit by its primary audit_id."""
        stmt = select(AuditRecord).where(AuditRecord.id == audit_id)
        return self.session.scalar(stmt)

    def get_audit_by_request_id(self, request_id: str) -> AuditRecord | None:
        """Retrieve audit by client idempotency request_id."""
        stmt = select(AuditRecord).where(AuditRecord.request_id == request_id)
        return self.session.scalar(stmt)

    def create_audit(
        self,
        repository_id: str,
        request_id: str,
        head_commit: str,
        base_commit: str | None = None,
        pr_number: int | None = None,
        configuration: str = "D",
        delivery_id: str | None = None,
        provenance: dict[str, Any] | None = None,
        batch_id: str | None = None,
    ) -> AuditRecord:
        """Create and persist a new pending audit record."""
        audit = AuditRecord(
            repository_id=repository_id,
            batch_id=batch_id,
            request_id=request_id,
            head_commit=head_commit,
            base_commit=base_commit,
            pr_number=pr_number,
            configuration=configuration,
            delivery_id=delivery_id,
            status="pending",
            provenance=provenance or {},
        )
        self.session.add(audit)
        self.session.flush()
        return audit

    def update_audit_status(
        self,
        audit_id: str,
        status: str,
        error_message: str | None = None,
        duration_seconds: float | None = None,
        provenance: dict[str, Any] | None = None,
        claim_token: str | None = None,
        worker_id: str | None = None,
    ) -> AuditRecord | None:
        """Update lifecycle status, error message, and completion metadata with claim fencing."""
        audit = self.get_audit(audit_id)
        if not audit:
            return None

        # Enforce claim fencing if claim_token or worker_id is specified,
        # or if audit currently has an active claim token and the caller didn't provide matching credentials
        if claim_token is not None and audit.claim_token != claim_token:
            logger.warning(
                "Fencing violation: update_audit_status for %s rejected (claim_token mismatch: provided=%s, current=%s)",
                audit_id,
                claim_token,
                audit.claim_token,
            )
            return None

        if worker_id is not None and audit.locked_by != worker_id:
            logger.warning(
                "Fencing violation: update_audit_status for %s rejected (worker_id mismatch: provided=%s, current=%s)",
                audit_id,
                worker_id,
                audit.locked_by,
            )
            return None

        audit.status = status
        if error_message is not None:
            audit.error_message = error_message
        if duration_seconds is not None:
            audit.duration_seconds = duration_seconds
        if provenance is not None:
            updated_prov = dict(audit.provenance)
            updated_prov.update(provenance)
            audit.provenance = updated_prov

        if status in ("completed", "partial", "failed"):
            audit.completed_at = datetime.now(UTC)
            audit.locked_by = None
            audit.locked_at = None
            audit.claim_token = None

        self.session.flush()
        return audit

    def claim_next_job(
        self,
        worker_id: str,
        lease_seconds: int = 120,
    ) -> AuditRecord | None:
        """Atomically claim the next eligible audit job (pending or expired running lease).

        Uses SQLite BEGIN IMMEDIATE where applicable to ensure race-free atomic claiming
        across competing worker processes. Transitions claimed job to 'running' with
        lease timestamp, unique claim token, and incremented retry count. Automatically
        marks abandoned jobs that have exhausted max_retries as 'failed'.
        """
        bind = self.session.get_bind()
        if bind and bind.dialect.name == "sqlite":
            try:
                self.session.connection().execute(text("BEGIN IMMEDIATE"))
            except Exception:
                pass

        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=lease_seconds)

        # 1. First, mark expired running jobs that have exceeded max_retries as failed
        expired_stmt = (
            select(AuditRecord)
            .where(AuditRecord.status == "running")
            .where(
                (AuditRecord.last_heartbeat_at.is_not(None) & (AuditRecord.last_heartbeat_at < cutoff))
                | (AuditRecord.last_heartbeat_at.is_(None) & (AuditRecord.locked_at < cutoff))
            )
        )
        expired_audits = list(self.session.scalars(expired_stmt).all())
        for exp in expired_audits:
            if exp.retry_count >= exp.max_retries:
                exp.status = "failed"
                exp.error_message = (
                    f"Audit execution abandoned: exceeded max retries ({exp.max_retries}) without completion."
                )
                exp.locked_by = None
                exp.locked_at = None
                exp.claim_token = None
                exp.completed_at = now
                self.session.flush()

        # 2. Select next eligible candidate (non-batch jobs; batch coordinator claims batch items directly)
        candidate_stmt = (
            select(AuditRecord)
            .where(AuditRecord.batch_id.is_(None))
            .where(
                (AuditRecord.status == "pending")
                | (
                    (AuditRecord.status == "running")
                    & (
                        (AuditRecord.last_heartbeat_at.is_not(None) & (AuditRecord.last_heartbeat_at < cutoff))
                        | (AuditRecord.last_heartbeat_at.is_(None) & (AuditRecord.locked_at < cutoff))
                    )
                    & (AuditRecord.retry_count < AuditRecord.max_retries)
                )
            )
            .order_by(AuditRecord.created_at.asc())
            .limit(1)
        )

        job = self.session.scalar(candidate_stmt)
        if job is None:
            return None

        # 3. Atomically claim with unique per-attempt claim token
        new_claim_token = uuid.uuid4().hex
        job.status = "running"
        job.locked_by = worker_id
        job.claim_token = new_claim_token
        job.locked_at = now
        job.last_heartbeat_at = now
        job.retry_count += 1
        self.session.flush()
        return job

    def claim_specific_job(
        self,
        audit_id: str,
        worker_id: str,
        lease_seconds: int = 120,
    ) -> AuditRecord | None:
        """Atomically claim a specific audit job using SQLite BEGIN IMMEDIATE + claim fencing."""
        bind = self.session.get_bind()
        if bind and bind.dialect.name == "sqlite":
            try:
                self.session.connection().execute(text("BEGIN IMMEDIATE"))
            except Exception:
                pass

        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=lease_seconds)

        job = self.get_audit(audit_id)
        if job is None:
            return None

        is_expired_running = False
        if job.status == "running":
            ref_ts = job.last_heartbeat_at or job.locked_at
            if ref_ts is not None:
                if ref_ts.tzinfo is None:
                    ref_ts = ref_ts.replace(tzinfo=UTC)
                is_expired_running = ref_ts < cutoff and job.retry_count < job.max_retries

        if job.status != "pending" and not is_expired_running:
            return None

        job.status = "running"
        job.locked_by = worker_id
        job.claim_token = uuid.uuid4().hex
        job.locked_at = now
        job.last_heartbeat_at = now
        job.retry_count += 1
        self.session.flush()
        return job

    def recover_stale_batch_jobs(self, batch_id: str, lease_seconds: int = 120) -> int:
        """Mark expired running batch audits as failed so they can be retried cleanly."""
        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=lease_seconds)
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.batch_id == batch_id)
            .where(AuditRecord.status == "running")
        )
        recovered = 0
        for job in self.session.scalars(stmt).all():
            ref_ts = job.last_heartbeat_at or job.locked_at
            if ref_ts is None:
                continue
            if ref_ts.tzinfo is None:
                ref_ts = ref_ts.replace(tzinfo=UTC)
            if ref_ts < cutoff:
                # Convert any unresolved outstanding reservation conservatively into unknown consumption
                prov = dict(job.provenance or {})
                usage = dict(prov.get("usage") or {}) if isinstance(prov.get("usage"), dict) else {}
                outstanding_res = float(usage.get("reserved_cost_usd") or 0.0)
                if outstanding_res > 0.0:
                    prev_unk = float(usage.get("cumulative_unknown_cost_usd", usage.get("unknown_cost_usd")) or 0.0)
                    usage["cumulative_unknown_cost_usd"] = round(prev_unk + outstanding_res, 6)
                    usage["unknown_cost_usd"] = round(float(usage.get("unknown_cost_usd") or 0.0) + outstanding_res, 6)
                    usage["reserved_cost_usd"] = 0.0
                    usage["reservation_converted_to_unknown"] = True
                    prov["usage"] = usage
                    job.provenance = prov

                job.status = "failed"
                job.error_message = (
                    f"Batch execution interrupted (lease expired after {lease_seconds}s); eligible for retry."
                )
                job.locked_by = None
                job.locked_at = None
                job.claim_token = None
                job.completed_at = now
                recovered += 1
        if recovered:
            self.session.flush()
        return recovered

    def heartbeat_audit(
        self,
        audit_id: str,
        worker_id: str,
        claim_token: str | None = None,
    ) -> bool:
        """Renew lease timestamp for an active running audit with claim fencing."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.id == audit_id)
            .where(AuditRecord.locked_by == worker_id)
            .where(AuditRecord.status == "running")
        )
        if claim_token is not None:
            stmt = stmt.where(AuditRecord.claim_token == claim_token)
        audit = self.session.scalar(stmt)
        if audit:
            audit.last_heartbeat_at = datetime.now(UTC)
            self.session.flush()
            return True
        return False

    def release_job(
        self,
        audit_id: str,
        worker_id: str,
        final_status: str,
        claim_token: str | None = None,
        error_message: str | None = None,
        duration_seconds: float | None = None,
        provenance: dict[str, Any] | None = None,
    ) -> AuditRecord | None:
        """Release lease ownership and finalize audit status with strict claim fencing."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.id == audit_id)
            .where(AuditRecord.locked_by == worker_id)
        )
        if claim_token is not None:
            stmt = stmt.where(AuditRecord.claim_token == claim_token)
        audit = self.session.scalar(stmt)
        if not audit:
            # Stale worker rejection: permissive fallback removed
            logger.warning(
                "Fencing violation: Worker %s with claim_token %s cannot release audit %s (not current owner)",
                worker_id,
                claim_token,
                audit_id,
            )
            return None

        audit.status = final_status
        audit.locked_by = None
        audit.locked_at = None
        audit.claim_token = None
        if error_message is not None:
            audit.error_message = error_message
        if duration_seconds is not None:
            audit.duration_seconds = duration_seconds
        if provenance is not None:
            updated_prov = dict(audit.provenance)
            updated_prov.update(provenance)
            audit.provenance = updated_prov

        if final_status in ("completed", "partial", "failed"):
            audit.completed_at = datetime.now(UTC)

        self.session.flush()
        return audit

    def get_active_audit_for_pr(
        self,
        repository_id: str,
        head_commit: str,
        pr_number: int | None = None,
        configuration: str = "D",
    ) -> AuditRecord | None:
        """Retrieve an existing in-flight or completed audit for exact same PR coordinates."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.head_commit == head_commit)
            .where(AuditRecord.configuration == configuration)
            .where(AuditRecord.status.in_(["pending", "running", "completed"]))
        )
        if pr_number is not None:
            stmt = stmt.where(AuditRecord.pr_number == pr_number)
        return self.session.scalar(stmt)

    def get_queue_stats(self) -> dict[str, int]:
        """Observability helper returning counts of pending, running, completed, and failed jobs."""
        from sqlalchemy import func

        stmt = select(AuditRecord.status, func.count(AuditRecord.id)).group_by(AuditRecord.status)
        rows = self.session.execute(stmt).all()
        return {status: count for status, count in rows}

    def persist_findings(
        self,
        audit_id: str,
        findings: list[PredictedFinding],
        claim_token: str | None = None,
        worker_id: str | None = None,
    ) -> list[FindingRecord]:
        """Save normalized predicted findings linked to an audit with claim fencing."""
        audit = self.get_audit(audit_id)
        if not audit:
            return []

        if claim_token is not None and audit.claim_token != claim_token:
            logger.warning(
                "Fencing violation: persist_findings for %s rejected (claim_token mismatch: provided=%s, current=%s)",
                audit_id,
                claim_token,
                audit.claim_token,
            )
            return []

        if worker_id is not None and audit.locked_by != worker_id:
            logger.warning(
                "Fencing violation: persist_findings for %s rejected (worker_id mismatch: provided=%s, current=%s)",
                audit_id,
                worker_id,
                audit.locked_by,
            )
            return []

        records: list[FindingRecord] = []
        for f in findings:
            rec = FindingRecord(
                id=f.finding_id,
                audit_id=audit_id,
                detection_layer=str(f.detection_layer),
                tool_name=f.tool_name,
                category_id=f.category_id,
                primary_cwe=f.primary_cwe,
                alternative_cwes=f.alternative_cwes,
                file_path=f.file_path,
                start_line=f.start_line,
                end_line=f.end_line,
                severity=str(f.severity),
                confidence=str(f.confidence),
                title=f.title,
                description=f.description,
                suggestion=f.suggestion,
                provenance=f.provenance,
            )
            self.session.add(rec)
            records.append(rec)
        self.session.flush()
        return records

    def get_findings_for_audit(self, audit_id: str) -> list[FindingRecord]:
        """Retrieve all findings associated with an audit run."""
        stmt = select(FindingRecord).where(FindingRecord.audit_id == audit_id)
        return list(self.session.scalars(stmt).all())

    def record_feedback_result(
        self,
        audit_id: str,
        feedback_status: str,
        comment_id: int | None = None,
        error: str | None = None,
    ) -> AuditRecord | None:
        """Record PR feedback publication outcome in audit provenance."""
        audit = self.get_audit(audit_id)
        if not audit:
            return None

        feedback_info: dict[str, Any] = {
            "status": feedback_status,
            "comment_id": comment_id,
            "updated_at": datetime.now(UTC).isoformat(),
        }
        if error:
            feedback_info["error"] = error

        prov = dict(audit.provenance or {})
        existing_feedback = dict(prov.get("feedback") or {})
        existing_feedback.update(feedback_info)
        prov["feedback"] = existing_feedback
        audit.provenance = prov
        self.session.flush()
        return audit

    def acquire_write_lock(self) -> None:
        """Acquire an exclusive SQLite write lock before check-then-insert operations."""
        bind = self.session.get_bind()
        if not bind or bind.dialect.name != "sqlite":
            return
        if self.session.in_transaction():
            self.session.rollback()
        for attempt in range(8):
            try:
                self.session.connection().execute(text("BEGIN IMMEDIATE"))
                return
            except Exception as exc:
                if "locked" in str(exc).lower() and attempt < 7:
                    self.session.rollback()
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise

    def find_inflight_audit(
        self,
        repository_id: str,
        head_commit: str,
        configuration: str,
    ) -> AuditRecord | None:
        """Return active pending/running non-superseded audit for (repository, head_commit, configuration)."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.head_commit == head_commit)
            .where(AuditRecord.configuration == configuration)
            .where(AuditRecord.status.in_(["pending", "running"]))
            .where(AuditRecord.superseded_by_audit_id.is_(None))
            .order_by(AuditRecord.created_at.desc())
            .limit(1)
        )
        return self.session.scalar(stmt)

    def has_published_pr_feedback(
        self,
        repository_id: str,
        pr_number: int,
        head_commit: str,
    ) -> bool:
        """Return True if PR feedback was already published/updated for (repository, pr_number, head_commit)."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.pr_number == pr_number)
            .where(AuditRecord.head_commit == head_commit)
        )
        for audit in self.session.scalars(stmt).all():
            fb = (audit.provenance or {}).get("feedback")
            if isinstance(fb, dict) and fb.get("status") in ("published", "updated"):
                return True
        return False

    def find_cached_audit(
        self,
        repository_id: str,
        head_commit: str,
        configuration: str,
    ) -> AuditRecord | None:
        """Return latest completed non-superseded audit matching (repository, head_commit, configuration)."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.head_commit == head_commit)
            .where(AuditRecord.configuration == configuration)
            .where(AuditRecord.status == "completed")
            .where(AuditRecord.superseded_by_audit_id.is_(None))
            .order_by(AuditRecord.completed_at.desc(), AuditRecord.created_at.desc())
            .limit(1)
        )
        return self.session.scalar(stmt)

    def clone_findings_from_audit(self, source_audit_id: str, target_audit_id: str) -> int:
        """Clone findings from a cached audit into a target audit with fresh IDs."""
        source_findings = self.get_findings_for_audit(source_audit_id)
        for idx, src in enumerate(source_findings, start=1):
            cloned = FindingRecord(
                id=f"{target_audit_id}-cache-{idx}",
                audit_id=target_audit_id,
                detection_layer=src.detection_layer,
                tool_name=src.tool_name,
                category_id=src.category_id,
                primary_cwe=src.primary_cwe,
                alternative_cwes=list(src.alternative_cwes or []),
                file_path=src.file_path,
                start_line=src.start_line,
                end_line=src.end_line,
                severity=src.severity,
                confidence=src.confidence,
                title=src.title,
                description=src.description,
                suggestion=src.suggestion,
                provenance=dict(src.provenance or {}),
                verification_status="unverified",
            )
            self.session.add(cloned)
        self.session.flush()
        return len(source_findings)

    def supersede_older_pr_audits(
        self,
        repository_id: str,
        pr_number: int,
        latest_head_commit: str,
        new_audit_id: str,
    ) -> int:
        """Mark older in-flight PR audits on prior commits as superseded by new_audit_id."""
        stmt = (
            select(AuditRecord)
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.pr_number == pr_number)
            .where(AuditRecord.id != new_audit_id)
            .where(AuditRecord.head_commit != latest_head_commit)
            .where(AuditRecord.status.in_(["pending", "running"]))
            .where(AuditRecord.superseded_by_audit_id.is_(None))
        )
        stale_audits = list(self.session.scalars(stmt).all())
        now = datetime.now(UTC)
        for stale in stale_audits:
            stale.superseded_by_audit_id = new_audit_id
            if stale.status == "pending":
                stale.status = "superseded"
                stale.completed_at = now
        self.session.flush()
        return len(stale_audits)

    def is_audit_superseded(self, audit_id: str) -> bool:
        """Check whether an audit has been superseded by a newer commit on the same PR."""
        audit = self.get_audit(audit_id)
        if not audit:
            return False
        if audit.superseded_by_audit_id is not None or audit.status == "superseded":
            return True
        if audit.pr_number is not None:
            newer_stmt = (
                select(AuditRecord.id)
                .where(AuditRecord.repository_id == audit.repository_id)
                .where(AuditRecord.pr_number == audit.pr_number)
                .where(AuditRecord.head_commit != audit.head_commit)
                .where(AuditRecord.created_at > audit.created_at)
                .limit(1)
            )
            if self.session.scalar(newer_stmt) is not None:
                return True
        return False

    def list_audits(
        self,
        repository_full_name: str | None = None,
        pr_number: int | None = None,
        status: str | None = None,
        configuration: str | None = None,
        batch_id: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditRecord], int]:
        """List audits with optional filters, sorting, and pagination."""
        base_stmt = select(AuditRecord).options(
            joinedload(AuditRecord.repository),
            joinedload(AuditRecord.findings),
        )
        count_stmt = select(func.count(AuditRecord.id))

        if repository_full_name:
            base_stmt = base_stmt.join(RepositoryRecord, AuditRecord.repository_id == RepositoryRecord.id).where(
                RepositoryRecord.full_name.ilike(f"%{repository_full_name}%")
            )
            count_stmt = count_stmt.join(RepositoryRecord, AuditRecord.repository_id == RepositoryRecord.id).where(
                RepositoryRecord.full_name.ilike(f"%{repository_full_name}%")
            )

        if pr_number is not None:
            base_stmt = base_stmt.where(AuditRecord.pr_number == pr_number)
            count_stmt = count_stmt.where(AuditRecord.pr_number == pr_number)

        if status:
            base_stmt = base_stmt.where(AuditRecord.status == status)
            count_stmt = count_stmt.where(AuditRecord.status == status)

        if configuration:
            base_stmt = base_stmt.where(AuditRecord.configuration == configuration.upper())
            count_stmt = count_stmt.where(AuditRecord.configuration == configuration.upper())

        if batch_id:
            base_stmt = base_stmt.where(AuditRecord.batch_id == batch_id)
            count_stmt = count_stmt.where(AuditRecord.batch_id == batch_id)

        sort_col_map = {
            "created_at": AuditRecord.created_at,
            "duration_seconds": AuditRecord.duration_seconds,
            "status": AuditRecord.status,
            "configuration": AuditRecord.configuration,
            "pr_number": AuditRecord.pr_number,
        }
        sort_col = sort_col_map.get(sort_by, AuditRecord.created_at)
        order_expr = sort_col.asc() if sort_order.lower() == "asc" else sort_col.desc()

        total = int(self.session.scalar(count_stmt) or 0)
        items_stmt = base_stmt.order_by(order_expr).offset(offset).limit(limit)
        items = list(self.session.scalars(items_stmt).unique().all())
        return items, total

    def create_batch(
        self,
        repository_id: str,
        configuration: str,
        max_concurrency: int = 2,
        budget_limit_usd: float | None = None,
        per_audit_budget_usd: float | None = None,
        estimated_cost_usd: float = 0.0,
        publish_github_comments: bool = False,
        force_rescan: bool = False,
        skipped_count: int = 0,
        metadata_json: dict[str, Any] | None = None,
    ) -> AuditBatchRecord:
        """Create and persist a bulk PR review batch record."""
        batch = AuditBatchRecord(
            repository_id=repository_id,
            configuration=configuration.upper(),
            status="pending",
            max_concurrency=max_concurrency,
            budget_limit_usd=budget_limit_usd,
            per_audit_budget_usd=per_audit_budget_usd,
            estimated_cost_usd=round(estimated_cost_usd, 6),
            actual_cost_usd=0.0,
            total_tokens=0,
            publish_github_comments=publish_github_comments,
            force_rescan=force_rescan,
            skipped_count=skipped_count,
            metadata_json=metadata_json or {},
        )
        self.session.add(batch)
        self.session.flush()
        return batch

    def get_batch(self, batch_id: str) -> AuditBatchRecord | None:
        """Retrieve a batch record with repository and linked audits."""
        stmt = (
            select(AuditBatchRecord)
            .options(
                joinedload(AuditBatchRecord.repository),
                joinedload(AuditBatchRecord.audits).joinedload(AuditRecord.findings),
            )
            .where(AuditBatchRecord.id == batch_id)
        )
        return self.session.scalar(stmt)

    def list_batches(self, limit: int = 50, offset: int = 0) -> tuple[list[AuditBatchRecord], int]:
        """List bulk review batches ordered by newest first."""
        count_stmt = select(func.count(AuditBatchRecord.id))
        total = int(self.session.scalar(count_stmt) or 0)
        stmt = (
            select(AuditBatchRecord)
            .options(
                joinedload(AuditBatchRecord.repository),
                joinedload(AuditBatchRecord.audits).joinedload(AuditRecord.findings),
            )
            .order_by(AuditBatchRecord.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self.session.scalars(stmt).unique().all())
        return items, total

    def get_latest_audit_for_pr(
        self,
        repository_id: str,
        pr_number: int,
    ) -> AuditRecord | None:
        """Return the most recent audit record for a given repository and PR number."""
        stmt = (
            select(AuditRecord)
            .options(joinedload(AuditRecord.findings))
            .where(AuditRecord.repository_id == repository_id)
            .where(AuditRecord.pr_number == pr_number)
            .order_by(AuditRecord.created_at.desc())
            .limit(1)
        )
        return self.session.scalar(stmt)

    def update_batch_rollup(self, batch_id: str) -> AuditBatchRecord | None:
        """Recompute batch status, actual cost, and token totals from linked audits."""
        batch = self.get_batch(batch_id)
        if not batch:
            return None

        audits = list(batch.audits or [])
        statuses = [a.status for a in audits]
        actual_cost = 0.0
        unknown_cost = 0.0
        unknown_count = 0
        reserved_cost = 0.0
        total_tokens = 0
        for a in audits:
            usage = (a.provenance or {}).get("usage")
            if isinstance(usage, dict):
                actual_cost += float(usage.get("cumulative_actual_cost_usd", usage.get("actual_cost_usd")) or 0.0)
                u_unk = float(usage.get("cumulative_unknown_cost_usd", usage.get("unknown_cost_usd")) or 0.0)
                if u_unk > 0:
                    unknown_cost += u_unk
                    unknown_count += 1
                reserved_cost += float(usage.get("reserved_cost_usd") or 0.0)
                total_tokens += int(usage.get("cumulative_total_tokens", usage.get("total_tokens")) or 0)

        batch.actual_cost_usd = round(actual_cost, 6)
        batch.total_tokens = total_tokens
        batch.updated_at = datetime.now(UTC)

        meta = dict(batch.metadata_json or {})
        meta["unknown_cost_usd"] = round(unknown_cost, 6)
        meta["unknown_cost_count"] = unknown_count
        meta["reserved_cost_usd"] = round(reserved_cost, 6)
        if batch.budget_limit_usd is not None:
            meta["remaining_budget_usd"] = round(
                max(0.0, float(batch.budget_limit_usd) - actual_cost - unknown_cost - reserved_cost), 6
            )
        batch.metadata_json = meta

        if not audits:
            batch.status = "completed"
            batch.completed_at = datetime.now(UTC)
        elif any(s == "running" for s in statuses):
            batch.status = "running"
            batch.completed_at = None
        elif any(s == "pending" for s in statuses):
            if any(s in ("completed", "partial", "failed") for s in statuses):
                batch.status = "running"
            else:
                batch.status = "pending"
            batch.completed_at = None
        elif all(s == "completed" for s in statuses):
            batch.status = "completed"
            batch.completed_at = datetime.now(UTC)
        elif all(s == "failed" for s in statuses):
            batch.status = "failed"
            batch.completed_at = datetime.now(UTC)
        else:
            batch.status = "partial"
            batch.completed_at = datetime.now(UTC)

        self.session.flush()
        return batch

    def get_overview_stats(self) -> dict[str, Any]:
        """Compute live dashboard statistics directly from persistent database records."""
        status_rows = self.session.execute(
            select(AuditRecord.status, func.count(AuditRecord.id)).group_by(AuditRecord.status)
        ).all()
        status_counts = {str(s): int(c) for s, c in status_rows}
        total_audits = sum(status_counts.values())

        sev_rows = self.session.execute(
            select(FindingRecord.severity, func.count(FindingRecord.id)).group_by(FindingRecord.severity)
        ).all()
        severity_counts = {str(sev).lower(): int(c) for sev, c in sev_rows}

        fb_rows = self.session.execute(
            select(FindingRecord.verification_status, func.count(FindingRecord.id)).group_by(
                FindingRecord.verification_status
            )
        ).all()
        feedback_counts = {str(vs): int(c) for vs, c in fb_rows}

        layer_rows = self.session.execute(
            select(FindingRecord.detection_layer, func.count(FindingRecord.id)).group_by(FindingRecord.detection_layer)
        ).all()
        layer_counts = {str(layer): int(c) for layer, c in layer_rows}

        total_tokens = 0
        total_actual_cost = 0.0
        total_estimated_cost = 0.0
        usage_recorded_audits = 0
        for prov in self.session.scalars(select(AuditRecord.provenance)).all():
            if isinstance(prov, dict):
                usage = prov.get("usage")
                if isinstance(usage, dict):
                    usage_recorded_audits += 1
                    total_tokens += int(usage.get("total_tokens") or 0)
                    total_actual_cost += float(usage.get("actual_cost_usd") or 0.0)
                    total_estimated_cost += float(usage.get("estimated_cost_usd") or 0.0)

        recent_stmt = (
            select(AuditRecord)
            .options(joinedload(AuditRecord.repository), joinedload(AuditRecord.findings))
            .order_by(AuditRecord.created_at.desc())
            .limit(8)
        )
        recent = list(self.session.scalars(recent_stmt).unique().all())
        batch_count = int(self.session.scalar(select(func.count(AuditBatchRecord.id))) or 0)

        return {
            "total_audits": total_audits,
            "completed_audits": status_counts.get("completed", 0),
            "running_audits": status_counts.get("running", 0),
            "pending_audits": status_counts.get("pending", 0),
            "partial_audits": status_counts.get("partial", 0),
            "failed_audits": status_counts.get("failed", 0),
            "superseded_audits": status_counts.get("superseded", 0),
            "total_batches": batch_count,
            "total_findings": sum(severity_counts.values()),
            "findings_by_severity": {
                "critical": severity_counts.get("critical", 0),
                "high": severity_counts.get("high", 0),
                "medium": severity_counts.get("medium", 0),
                "low": severity_counts.get("low", 0),
            },
            "findings_by_layer": layer_counts,
            "feedback_stats": {
                "confirmed": feedback_counts.get("confirmed", 0),
                "false_positive": feedback_counts.get("false_positive", 0),
                "unverified": feedback_counts.get("unverified", 0),
            },
            "usage": {
                "audits_with_usage": usage_recorded_audits,
                "total_tokens": total_tokens,
                "total_estimated_cost_usd": round(total_estimated_cost, 6),
                "total_actual_cost_usd": round(total_actual_cost, 6),
            },
            "recent_audits": recent,
        }

    def list_repositories(self) -> list[RepositoryRecord]:
        """List all registered repositories ordered by name."""
        stmt = select(RepositoryRecord).order_by(RepositoryRecord.full_name.asc())
        return list(self.session.scalars(stmt).all())

    def get_repository_by_name(self, full_name: str) -> RepositoryRecord | None:
        """Retrieve a repository record by full_name."""
        stmt = select(RepositoryRecord).where(RepositoryRecord.full_name == full_name)
        return self.session.scalar(stmt)

    def update_repository_config(
        self,
        full_name: str,
        default_configuration: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> RepositoryRecord:
        """Create or update repository configuration settings."""
        repo = self.get_or_create_repository(full_name=full_name)
        if default_configuration is not None:
            repo.default_configuration = default_configuration
        if config is not None:
            merged = dict(repo.config or {})
            merged.update(config)
            repo.config = merged
        self.session.flush()
        return repo

    def get_finding(self, finding_id: str) -> FindingRecord | None:
        """Retrieve a single finding record by ID."""
        stmt = select(FindingRecord).where(FindingRecord.id == finding_id)
        return self.session.scalar(stmt)

    def update_finding_feedback(
        self,
        finding_id: str,
        verification_status: str,
        feedback_note: str | None = None,
        feedback_by: str | None = None,
    ) -> FindingRecord | None:
        """Update reviewer verification feedback on a finding."""
        finding = self.get_finding(finding_id)
        if not finding:
            return None
        finding.verification_status = verification_status
        finding.feedback_note = feedback_note
        finding.feedback_by = feedback_by
        finding.feedback_at = datetime.now(UTC)
        self.session.flush()
        return finding
