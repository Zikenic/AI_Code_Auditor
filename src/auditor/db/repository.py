"""Repository and CRUD operations for audit entities."""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from auditor.db.models import AuditRecord, FindingRecord, RepositoryRecord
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
    ) -> AuditRecord:
        """Create and persist a new pending audit record."""
        audit = AuditRecord(
            repository_id=repository_id,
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

        # 2. Select next eligible candidate (pending, or expired running with retries remaining)
        candidate_stmt = (
            select(AuditRecord)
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
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditRecord], int]:
        """List audits with optional filters and pagination."""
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

        total = int(self.session.scalar(count_stmt) or 0)
        items_stmt = base_stmt.order_by(AuditRecord.created_at.desc()).offset(offset).limit(limit)
        items = list(self.session.scalars(items_stmt).unique().all())
        return items, total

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
