"""Repository listing and audit policy configuration API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from auditor.api.audits import REPO_NAME_RE
from auditor.api.schemas import (
    ErrorResponse,
    RepositoryConfigRequest,
    RepositoryConfigResponse,
    sanitize_stored_repo_config,
)
from auditor.api.security import require_api_token
from auditor.db.models import RepositoryRecord
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db

router = APIRouter(
    prefix="/api/v1/repositories",
    tags=["repositories"],
    dependencies=[Depends(require_api_token)],
)


def _validate_repo_path_parts(owner: str, repo_name: str) -> str:
    full_name = f"{owner}/{repo_name}"
    if not REPO_NAME_RE.match(full_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_REPOSITORY_NAME",
                "message": f"Invalid repository identifier: '{full_name}'.",
                "details": {"repository": full_name},
            },
        )
    return full_name


def _serialize_repo(repo_rec: RepositoryRecord) -> RepositoryConfigResponse:
    return RepositoryConfigResponse(
        id=repo_rec.id,
        full_name=repo_rec.full_name,
        html_url=repo_rec.html_url,
        default_configuration=repo_rec.default_configuration,
        config=sanitize_stored_repo_config(repo_rec.config),
        created_at=repo_rec.created_at.isoformat(),
        updated_at=repo_rec.updated_at.isoformat(),
    )


@router.get(
    "",
    response_model=list[RepositoryConfigResponse],
)
def list_repositories(
    db: Session = Depends(get_db),  # noqa: B008
) -> list[RepositoryConfigResponse]:
    """List all monitored repositories and their audit configurations."""
    repo = AuditRepository(db)
    return [_serialize_repo(r) for r in repo.list_repositories()]


@router.get(
    "/{owner}/{repo_name}/config",
    response_model=RepositoryConfigResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Repository not found."},
    },
)
def get_repository_config(
    owner: str,
    repo_name: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> RepositoryConfigResponse:
    """Retrieve configuration for a specific owner/repo."""
    full_name = _validate_repo_path_parts(owner, repo_name)
    repo = AuditRepository(db)
    record = repo.get_repository_by_name(full_name)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "REPOSITORY_NOT_FOUND",
                "message": f"Repository '{full_name}' does not exist.",
                "details": {"repository": full_name},
            },
        )
    return _serialize_repo(record)


@router.put(
    "/{owner}/{repo_name}/config",
    response_model=RepositoryConfigResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Validation failed."},
    },
)
def update_repository_config(
    owner: str,
    repo_name: str,
    payload: RepositoryConfigRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> RepositoryConfigResponse:
    """Create or update audit configuration for a specific owner/repo."""
    full_name = _validate_repo_path_parts(owner, repo_name)
    repo = AuditRepository(db)
    record = repo.update_repository_config(
        full_name=full_name,
        default_configuration=payload.default_configuration,
        config=payload.config.model_dump(exclude_none=True) if payload.config is not None else None,
    )
    db.commit()
    db.refresh(record)
    return _serialize_repo(record)
