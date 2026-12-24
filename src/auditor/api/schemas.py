"""API request, response, and error envelope schemas."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ErrorDetail(BaseModel):
    """Inner error payload for the canonical JSON error envelope."""

    code: str = Field(..., description="Stable machine-readable error token.")
    message: str = Field(..., description="Human-readable explanation.")
    details: Any = Field(default=None, description="Diagnostic data or validation error details.")


class ErrorResponse(BaseModel):
    """Canonical project-specific JSON error envelope."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str = Field(default="healthy", description="Application readiness status.")
    database: str = Field(default="connected", description="Database connection health.")
    version: str = Field(default="0.1.0", description="API version.")


class WebhookAcceptedResponse(BaseModel):
    """Response returned upon successful webhook acceptance and audit enqueue."""

    audit_id: str = Field(..., description="Stable audit resource identifier.")
    status: str = Field(default="pending", description="Initial lifecycle state.")
    repository_id: str = Field(..., description="Repository full name.")
    pr_number: int | None = Field(default=None, description="Pull Request number.")
    head_commit: str = Field(..., description="Commit SHA of PR head.")
    message: str = Field(default="Audit enqueued for background execution.", description="Informational message.")


class WebhookIgnoredResponse(BaseModel):
    """Response returned when an authenticated event is ignored."""

    status: str = Field(default="ignored", description="Event was received and ignored.")
    message: str = Field(..., description="Reason the event was ignored.")


class AuditCreateRequest(BaseModel):
    """Direct audit creation request schema."""

    repository: str = Field(..., min_length=1, description="Repository identifier (e.g. 'owner/repo').")
    head_commit: str = Field(..., min_length=1, description="Target commit SHA.")
    base_commit: str | None = Field(default=None, description="Base commit SHA for differential analysis.")
    pr_number: int | None = Field(default=None, description="Associated Pull Request number if applicable.")
    configuration: str = Field(default="D", description="Audit configuration (A, B, C, or D).")
    workspace_path: str | None = Field(default=None, description="Path to local checked-out workspace.")
    sync: bool = Field(default=False, description="Whether to execute synchronously before returning.")


class FindingDetail(BaseModel):
    """Normalized finding representation in audit detail response."""

    id: str
    tool_name: str
    detection_layer: str
    category_id: int
    primary_cwe: str
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    severity: str
    title: str
    description: str
    suggestion: str | None = None
    verification_status: str = "unverified"
    feedback_note: str | None = None
    feedback_by: str | None = None
    feedback_at: str | None = None


class AuditResponse(BaseModel):
    """Detailed audit representation."""

    audit_id: str
    request_id: str
    status: str
    repository: str
    head_commit: str
    base_commit: str | None = None
    pr_number: int | None = None
    configuration: str
    created_at: str
    completed_at: str | None = None
    duration_seconds: float | None = None
    error_message: str | None = None
    finding_count: int = 0
    findings: list[FindingDetail] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    superseded_by_audit_id: str | None = None
    cache_hit_from_audit_id: str | None = None
    batch_id: str | None = None


class AuditListItem(BaseModel):
    """Summary representation of an audit for list/history views."""

    audit_id: str
    request_id: str
    status: str
    repository: str
    head_commit: str
    base_commit: str | None = None
    pr_number: int | None = None
    configuration: str
    created_at: str
    completed_at: str | None = None
    duration_seconds: float | None = None
    error_message: str | None = None
    finding_count: int = 0
    superseded_by_audit_id: str | None = None
    cache_hit_from_audit_id: str | None = None
    batch_id: str | None = None


class AuditListResponse(BaseModel):
    """Paginated audit history response."""

    items: list[AuditListItem] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class FindingFeedbackRequest(BaseModel):
    """Reviewer verification feedback payload for a finding."""

    verification_status: Literal["unverified", "confirmed", "false_positive"]
    feedback_note: str | None = None
    feedback_by: str | None = None


class FindingFeedbackResponse(BaseModel):
    """Updated finding feedback state."""

    finding_id: str
    audit_id: str
    verification_status: str
    feedback_note: str | None = None
    feedback_by: str | None = None
    feedback_at: str | None = None


ALLOWED_REPO_POLICY_KEYS = frozenset(
    {"include_globs", "exclude_globs", "enabled_categories", "min_severity", "max_api_cost_usd"}
)


class RepositoryPolicyConfig(BaseModel):
    """Strict repository audit policy configuration (rejects arbitrary or secret keys)."""

    model_config = ConfigDict(extra="forbid")

    include_globs: list[str] | None = None
    exclude_globs: list[str] | None = None
    enabled_categories: list[int] | None = None
    min_severity: Literal["low", "medium", "high", "critical"] | None = None
    max_api_cost_usd: float | None = Field(default=None, ge=0.0, le=1000.0)

    @field_validator("enabled_categories")
    @classmethod
    def _validate_categories(cls, val: list[int] | None) -> list[int] | None:
        if val is not None:
            for item in val:
                if item < 1 or item > 6:
                    raise ValueError("Category IDs must be between 1 and 6.")
        return val


def sanitize_stored_repo_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Strip unknown or legacy keys from stored repository config on read."""
    if not isinstance(raw, dict):
        return {}
    filtered = {k: v for k, v in raw.items() if k in ALLOWED_REPO_POLICY_KEYS}
    try:
        validated = RepositoryPolicyConfig(**filtered)
        return validated.model_dump(exclude_none=True)
    except Exception:
        return {}


class RepositoryConfigRequest(BaseModel):
    """Repository audit policy and configuration update payload."""

    default_configuration: Literal["A", "B", "C", "D"] | None = None
    config: RepositoryPolicyConfig | None = None


class RepositoryConfigResponse(BaseModel):
    """Repository configuration representation."""

    id: str
    full_name: str
    html_url: str | None = None
    default_configuration: str
    config: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str
