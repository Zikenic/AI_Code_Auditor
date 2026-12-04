"""Finding verification feedback API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from auditor.api.schemas import ErrorResponse, FindingFeedbackRequest, FindingFeedbackResponse
from auditor.api.security import require_api_token
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db

router = APIRouter(prefix="/api/v1/findings", tags=["findings"], dependencies=[Depends(require_api_token)])


@router.patch(
    "/{finding_id}/feedback",
    response_model=FindingFeedbackResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Finding not found."},
        422: {"model": ErrorResponse, "description": "Validation failed."},
    },
)
def submit_finding_feedback(
    finding_id: str,
    payload: FindingFeedbackRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> FindingFeedbackResponse:
    """Record reviewer verification status and feedback note on a finding."""
    repo = AuditRepository(db)
    finding = repo.update_finding_feedback(
        finding_id=finding_id,
        verification_status=payload.verification_status,
        feedback_note=payload.feedback_note,
        feedback_by=payload.feedback_by,
    )
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "FINDING_NOT_FOUND",
                "message": f"Finding '{finding_id}' does not exist.",
                "details": {"finding_id": finding_id},
            },
        )
    db.commit()
    return FindingFeedbackResponse(
        finding_id=finding.id,
        audit_id=finding.audit_id,
        verification_status=finding.verification_status,
        feedback_note=finding.feedback_note,
        feedback_by=finding.feedback_by,
        feedback_at=finding.feedback_at.isoformat() if finding.feedback_at else None,
    )
