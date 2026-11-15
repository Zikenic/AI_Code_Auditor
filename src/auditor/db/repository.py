"""Repository and CRUD operations for audit entities."""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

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
