"""GitHub REST API client for webhook-independent pull request discovery."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

from auditor.orchestration.git_provider import _sanitize_error_text, validate_repository

logger = logging.getLogger(__name__)


class GitHubApiError(RuntimeError):
    """Structured error raised on GitHub REST API failures."""

    def __init__(
        self,
        message: str,
        status_code: int = 502,
        code: str = "GITHUB_API_ERROR",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.details = details or {}


@dataclass(frozen=True)
class PullRequestSummary:
    """Normalized pull request metadata returned by GitHub REST API."""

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
    labels: list[str] = field(default_factory=list)
    body_preview: str = ""
    head_repo_full_name: str | None = None


@dataclass(frozen=True)
class PullRequestPage:
    """Paginated response wrapper for discovered pull requests."""

    repository: str
    items: list[PullRequestSummary]
    page: int
    per_page: int
    has_next: bool
    rate_limit_remaining: int | None = None
    rate_limit_reset: str | None = None


def _sanitize(text: str, token: str | None) -> str:
    cleaned = text or ""
    if token:
        cleaned = cleaned.replace(token, "[REDACTED]")
    cleaned = re.sub(r"gh[pousr]_[A-Za-z0-9]+", "[REDACTED]", cleaned)
    cleaned = re.sub(r"github_pat_[A-Za-z0-9_]+", "[REDACTED]", cleaned)
    return _sanitize_error_text(cleaned)


class GitHubPullRequestClient:
    """Lightweight httpx-based client for manual GitHub PR discovery."""

    def __init__(
        self,
        token: str | None = None,
        base_url: str = "https://api.github.com",
        timeout_seconds: float = 15.0,
        client: httpx.Client | None = None,
    ):
        self.token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._custom_client = client

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AI-Code-Auditor",
        }
        tok = (self.token or "").strip()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        return headers

    def _get_client(self) -> tuple[httpx.Client, bool]:
        if self._custom_client is not None:
            return self._custom_client, False
        return (
            httpx.Client(
                timeout=self.timeout_seconds,
                verify=True,
                follow_redirects=False,
            ),
            True,
        )

    def list_pull_requests(
        self,
        repository_full_name: str,
        state: str = "open",
        page: int = 1,
        per_page: int = 30,
        sort: str = "updated",
        direction: str = "desc",
    ) -> PullRequestPage:
        """Fetch paginated pull requests for a GitHub repository (owner/repo)."""
        try:
            validate_repository(repository_full_name, allow_local_repos=False)
        except Exception as exc:
            raise GitHubApiError(
                f"Invalid repository identifier '{repository_full_name}': {exc}",
                status_code=400,
                code="INVALID_REPOSITORY_NAME",
            ) from exc

        owner, repo = repository_full_name.strip().split("/", 1)
        safe_page = max(1, int(page))
        safe_per_page = max(1, min(100, int(per_page)))
        url = f"{self.base_url}/repos/{owner}/{repo}/pulls"
        params = {
            "state": state if state in ("open", "closed", "all") else "open",
            "page": safe_page,
            "per_page": safe_per_page,
            "sort": sort if sort in ("created", "updated", "popularity", "long-running") else "updated",
            "direction": direction if direction in ("asc", "desc") else "desc",
        }

        client, should_close = self._get_client()
        try:
            resp = client.get(url, headers=self._headers(), params=params)
        except httpx.TimeoutException as exc:
            raise GitHubApiError(
                f"GitHub API request timed out for '{repository_full_name}'.",
                status_code=504,
                code="GITHUB_TIMEOUT",
            ) from exc
        except httpx.HTTPError as exc:
            raise GitHubApiError(
                f"Network error contacting GitHub API: {_sanitize(str(exc), self.token)}",
                status_code=502,
                code="GITHUB_NETWORK_ERROR",
            ) from exc
        finally:
            if should_close:
                client.close()

        rl_remaining_raw = resp.headers.get("x-ratelimit-remaining")
        rl_reset = resp.headers.get("x-ratelimit-reset")
        rl_remaining = int(rl_remaining_raw) if (rl_remaining_raw and rl_remaining_raw.isdigit()) else None

        if resp.status_code == 401:
            raise GitHubApiError(
                "GitHub authentication failed (401). Verify GITHUB_TOKEN configuration.",
                status_code=401,
                code="GITHUB_AUTH_FAILED",
            )
        if resp.status_code == 403:
            if rl_remaining == 0 or "rate limit" in resp.text.lower():
                raise GitHubApiError(
                    "GitHub API rate limit exceeded. Wait for reset or configure GITHUB_TOKEN.",
                    status_code=429,
                    code="GITHUB_RATE_LIMITED",
                    details={"rate_limit_reset": rl_reset, "rate_limit_remaining": rl_remaining},
                )
            raise GitHubApiError(
                f"Access denied by GitHub API for '{repository_full_name}' (403).",
                status_code=403,
                code="GITHUB_FORBIDDEN",
                details={"rate_limit_remaining": rl_remaining},
            )
        if resp.status_code == 404:
            raise GitHubApiError(
                f"Repository '{repository_full_name}' not found or not accessible on GitHub.",
                status_code=404,
                code="GITHUB_REPO_NOT_FOUND",
            )
        if resp.status_code == 429:
            raise GitHubApiError(
                "GitHub API rate limit exceeded (429).",
                status_code=429,
                code="GITHUB_RATE_LIMITED",
                details={"rate_limit_reset": rl_reset, "rate_limit_remaining": rl_remaining},
            )
        if resp.status_code >= 400:
            raise GitHubApiError(
                f"GitHub API returned HTTP {resp.status_code}: {_sanitize(resp.text[:250], self.token)}",
                status_code=502,
                code="GITHUB_API_ERROR",
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise GitHubApiError(
                "GitHub API returned invalid JSON.",
                status_code=502,
                code="GITHUB_INVALID_RESPONSE",
            ) from exc

        if not isinstance(payload, list):
            raise GitHubApiError(
                "GitHub API returned an unexpected payload structure.",
                status_code=502,
                code="GITHUB_INVALID_RESPONSE",
            )

        items: list[PullRequestSummary] = []
        for pr in payload:
            if not isinstance(pr, dict):
                continue
            head = pr.get("head") or {}
            base = pr.get("base") or {}
            user = pr.get("user") or {}
            head_repo = head.get("repo") or {}
            labels_raw = pr.get("labels") or []
            labels = [str(lbl.get("name")) for lbl in labels_raw if isinstance(lbl, dict) and lbl.get("name")]
            body = str(pr.get("body") or "")
            items.append(
                PullRequestSummary(
                    number=int(pr.get("number") or 0),
                    title=str(pr.get("title") or "").strip(),
                    author=str(user.get("login") or "unknown"),
                    state=str(pr.get("state") or "open"),
                    draft=bool(pr.get("draft", False)),
                    base_ref=str(base.get("ref") or ""),
                    base_sha=str(base.get("sha") or ""),
                    head_ref=str(head.get("ref") or ""),
                    head_sha=str(head.get("sha") or ""),
                    html_url=str(pr.get("html_url") or ""),
                    created_at=str(pr.get("created_at") or ""),
                    updated_at=str(pr.get("updated_at") or ""),
                    labels=labels,
                    body_preview=body[:240],
                    head_repo_full_name=str(head_repo.get("full_name")) if head_repo.get("full_name") else None,
                )
            )

        has_next = "next" in resp.links or len(payload) == safe_per_page
        return PullRequestPage(
            repository=repository_full_name,
            items=items,
            page=safe_page,
            per_page=safe_per_page,
            has_next=has_next,
            rate_limit_remaining=rl_remaining,
            rate_limit_reset=rl_reset,
        )
