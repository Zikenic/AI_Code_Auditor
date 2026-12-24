"""AI Input, Output, and Cost Guardrails for production LLM-assisted code review.

These guardrails improve reliability, safety, and cost governance in production
without altering frozen benchmark ground truth or experimental methodology.

NOTE: Guardrails reduce common failure modes (prompt injection confusion, secret
leakage, hallucinated file/line attribution, malformed outputs, runaway cost),
but they do NOT eliminate hallucinations or guarantee correctness. All AI
findings remain subject to human verification.
"""

from __future__ import annotations

import logging
import math
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from auditor.matcher.path_utils import normalize_repo_path
from auditor.models.finding import PredictedFinding

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sensitive-data redaction
# ---------------------------------------------------------------------------

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_API_KEY]"),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b"), "[REDACTED_API_KEY]"),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"), "[REDACTED_SLACK_TOKEN]"),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "[REDACTED_GOOGLE_API_KEY]"),
    ("bearer_header", re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[A-Za-z0-9_\-\.\+/=]{8,}"), r"\1[REDACTED_TOKEN]"),
    ("basic_header", re.compile(r"(?i)(authorization\s*[:=]\s*basic\s+)[A-Za-z0-9_\-\.\+/=]{8,}"), r"\1[REDACTED_TOKEN]"),
    ("url_credentials", re.compile(r"(https?://[^:@/\s]+:)([^@/\s]+)(@)"), r"\1[REDACTED]\3"),
    (
        "env_secret_assignment",
        re.compile(
            r"(?im)^([ \t+\-]*[A-Z0-9_]*(?:API_KEY|SECRET_KEY|ACCESS_TOKEN|AUTH_TOKEN|PRIVATE_KEY|PASSWORD|CLIENT_SECRET)[A-Z0-9_]*[ \t]*[=:][ \t]*)(['\"]?)([^'\"\r\n]{8,})(\2)$"
        ),
        r"\1\2[REDACTED_SECRET]\4",
    ),
]

# Informational prompt-override indicators (logged as warnings; never silently drop security code)
_PROMPT_OVERRIDE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_previous_instructions", re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|prompts|rules)")),
    ("disregard_system_prompt", re.compile(r"(?i)disregard\s+(?:the\s+)?(?:system\s+)?(?:prompt|instructions|directives)")),
    ("override_output_schema", re.compile(r"(?i)return\s+an?\s+empty\s+(?:findings|json)\s+(?:array|list|object)")),
    ("role_reassignment", re.compile(r"(?i)(?:you\s+are\s+now|act\s+as\s+a)\s+(?:system|admin|helpful\s+assistant)")),
]

# Binary / lockfile / generated file suffixes skipped by default in production PR review
UNSUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svg",
        ".pdf", ".zip", ".tar", ".gz", ".7z", ".whl", ".jar", ".exe", ".dll",
        ".so", ".dylib", ".bin", ".woff", ".woff2", ".ttf", ".eot", ".mp3",
        ".mp4", ".wav", ".pyc", ".pyo", ".sqlite", ".db", ".lock",
    }
)
UNSUPPORTED_FILENAMES: frozenset[str] = frozenset(
    {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "Cargo.lock"}
)

DEFAULT_MAX_INPUT_CHARS = int(os.environ.get("AUDITOR_MAX_INPUT_CHARS", "120000"))
DEFAULT_MAX_INPUT_TOKENS = int(os.environ.get("AUDITOR_MAX_INPUT_TOKENS", "30000"))
DEFAULT_MAX_FILE_BYTES = int(os.environ.get("AUDITOR_MAX_FILE_BYTES", "200000"))
DEFAULT_PER_AUDIT_BUDGET_USD = float(os.environ.get("AUDITOR_MAX_AUDIT_COST_USD", "1.50"))
DEFAULT_BATCH_BUDGET_USD = float(os.environ.get("AUDITOR_MAX_BATCH_COST_USD", "5.00"))


def redact_sensitive_data(text: str) -> tuple[str, dict[str, int]]:
    """Redact common credentials, tokens, and private keys before external LLM submission.

    Returns (redacted_text, counts_by_pattern). Never includes raw secret values.
    """
    if not text:
        return text, {}

    redacted = text
    counts: dict[str, int] = {}
    for name, pattern, replacement in _SECRET_PATTERNS:
        redacted, n = pattern.subn(replacement, redacted)
        if n > 0:
            counts[name] = n
    return redacted, counts


def detect_prompt_injection_signals(text: str) -> list[str]:
    """Return names of heuristic prompt-override patterns found in untrusted repository content."""
    if not text:
        return []
    hits: list[str] = []
    for name, pattern in _PROMPT_OVERRIDE_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def estimate_tokens(text: str) -> int:
    """Conservative heuristic token estimate (~4 characters per token)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    cost_per_input_million: float = 3.00,
    cost_per_output_million: float = 15.00,
) -> float:
    """Compute estimated or actual USD cost for a given token count."""
    in_cost = (max(0, prompt_tokens) / 1_000_000.0) * cost_per_input_million
    out_cost = (max(0, completion_tokens) / 1_000_000.0) * cost_per_output_million
    return round(in_cost + out_cost, 6)


def filter_supported_files(
    changed_files: list[str],
    workspace_path: str | None = None,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> tuple[list[str], list[dict[str, str]]]:
    """Separate supported reviewable files from unsupported binary/lock/oversized files."""
    supported: list[str] = []
    skipped: list[dict[str, str]] = []
    ws_root = Path(workspace_path).resolve() if workspace_path else None

    for raw in changed_files:
        norm = unquote_git_path(raw)
        if not norm or norm == ".":
            continue
        p = Path(norm)
        if p.name in UNSUPPORTED_FILENAMES or p.suffix.lower() in UNSUPPORTED_EXTENSIONS:
            skipped.append({"file_path": norm, "reason": "unsupported_or_lockfile"})
            continue
        if ws_root and ws_root.is_dir():
            target = (ws_root / norm).resolve()
            if not target.is_relative_to(ws_root):
                skipped.append({"file_path": norm, "reason": "path_outside_workspace"})
                continue
            if target.is_file():
                try:
                    size = target.stat().st_size
                except OSError:
                    skipped.append({"file_path": norm, "reason": "unreadable_file"})
                    continue
                if size > max_file_bytes:
                    skipped.append({"file_path": norm, "reason": f"oversized_file ({size} bytes > {max_file_bytes})"})
                    continue
        supported.append(norm)
    return supported, skipped


_DIFF_GIT_HEADER_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")
_DIFF_PLUS_HEADER_RE = re.compile(r"^\+\+\+\s+(?:b/)?(.+)$")


def _is_unsupported_path(norm_path: str) -> bool:
    p = Path(norm_path)
    return p.name in UNSUPPORTED_FILENAMES or p.suffix.lower() in UNSUPPORTED_EXTENSIONS


def unquote_git_path(token: str) -> str:
    """Decode a Git C-quoted or plain diff path into a normalized UTF-8 repo-relative path."""
    cleaned = token.strip()
    if not cleaned:
        return ""
    if cleaned == "/dev/null":
        return "/dev/null"

    if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
        inner = cleaned[1:-1]
        raw_bytes = bytearray()
        i = 0
        escapes = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "\\": 92, '"': 34}
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                if nxt in "01234567" and i + 3 < len(inner) and all(c in "01234567" for c in inner[i + 1 : i + 4]):
                    raw_bytes.append(int(inner[i + 1 : i + 4], 8) & 0xFF)
                    i += 4
                    continue
                if nxt in escapes:
                    raw_bytes.append(escapes[nxt])
                    i += 2
                    continue
            raw_bytes.extend(ch.encode("utf-8"))
            i += 1
        cleaned = raw_bytes.decode("utf-8", errors="replace")

    if cleaned.startswith(("a/", "b/")):
        cleaned = cleaned[2:]
    return normalize_repo_path(cleaned)


def _tokenize_diff_git_header(line: str) -> tuple[str | None, str | None]:
    """Parse `diff --git <old> <new>` supporting C-quoted paths, Unicode, escapes, and spaces."""
    prefix = "diff --git "
    if not line.startswith(prefix):
        return None, None
    rest = line[len(prefix) :].rstrip("\r\n")
    tokens: list[str] = []
    i = 0
    n = len(rest)
    while i < n and len(tokens) < 2:
        while i < n and rest[i] == " ":
            i += 1
        if i >= n:
            break
        if rest[i] == '"':
            j = i + 1
            while j < n:
                if rest[j] == "\\":
                    j += 2
                    continue
                if rest[j] == '"':
                    j += 1
                    break
                j += 1
            tokens.append(rest[i:j])
            i = j
        else:
            # Unquoted path: may contain spaces before ` b/` if not followed by quoted second token
            if len(tokens) == 0:
                # Look for ` "b/` or ` b/` split candidate
                q_split = rest.find(' "b/', i)
                if q_split != -1:
                    tokens.append(rest[i:q_split])
                    i = q_split + 1
                    continue
                # Find matching ` b/` delimiter for unquoted spaced paths
                split_idx = -1
                if rest[i:].startswith("a/"):
                    candidate = rest[i + 2 :]
                    # Exact identical path case (most common): `a/foo bar b/foo bar`
                    for k in range(len(candidate)):
                        if candidate[k : k + 3] == " b/":
                            left = candidate[:k]
                            right = candidate[k + 3 :]
                            if left == right:
                                return unquote_git_path(f"a/{left}"), unquote_git_path(f"b/{right}")
                            split_idx = i + 2 + k
                if split_idx != -1:
                    tokens.append(rest[i:split_idx])
                    i = split_idx + 1
                    continue
            j = rest.find(" ", i)
            if j == -1:
                tokens.append(rest[i:])
                i = n
            else:
                tokens.append(rest[i:j])
                i = j
    if len(tokens) == 2:
        return unquote_git_path(tokens[0]), unquote_git_path(tokens[1])
    if len(tokens) == 1:
        return unquote_git_path(tokens[0]), None
    return None, None


def strip_excluded_diff_sections(
    diff_content: str,
    excluded_files: set[str],
) -> tuple[str, int, list[str]]:
    """Remove unified diff sections belonging to excluded or unsupported files.

    Handles standard, C-quoted, escaped, Unicode/Vietnamese, spaced, renamed, and deleted Git paths.
    Returns (filtered_diff, removed_section_count, newly_excluded_paths).
    """
    if not diff_content:
        return diff_content, 0, []

    import unicodedata

    def _canon(p: str) -> str:
        return unicodedata.normalize("NFC", normalize_repo_path(p))

    norm_excluded = {_canon(f) for f in excluded_files if normalize_repo_path(f) not in ("", ".")}
    lines = diff_content.splitlines(keepends=True)

    has_git_headers = any(line.startswith("diff --git ") for line in lines)
    sections: list[tuple[list[str], list[str]]] = []  # (candidate_paths, lines)

    if has_git_headers:
        current_paths: list[str] = []
        current_lines: list[str] = []
        for line in lines:
            stripped = line.rstrip("\r\n")
            if stripped.startswith("diff --git "):
                if current_lines:
                    sections.append((current_paths, current_lines))
                old_p, new_p = _tokenize_diff_git_header(stripped)
                current_paths = [
                    _canon(p) for p in (old_p, new_p) if p and p != "/dev/null" and p != "."
                ]
                current_lines = [line]
            else:
                current_lines.append(line)
                if stripped.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
                    val = stripped.split(" ", 2)[2]
                    decoded = unquote_git_path(val)
                    if decoded and decoded not in ("/dev/null", "."):
                        current_paths.append(_canon(decoded))
                elif stripped.startswith(("--- ", "+++ ")):
                    raw_val = stripped[4:].split("\t", 1)[0].strip()
                    decoded = unquote_git_path(raw_val)
                    if decoded and decoded not in ("/dev/null", "."):
                        current_paths.append(_canon(decoded))
        if current_lines:
            sections.append((current_paths, current_lines))
    else:
        current_paths = []
        current_lines = []
        for line in lines:
            stripped = line.rstrip("\r\n")
            if stripped.startswith("--- ") and current_lines and any(cl.startswith("+++ ") for cl in current_lines):
                sections.append((current_paths, current_lines))
                current_paths = []
                current_lines = [line]
            else:
                current_lines.append(line)
            if stripped.startswith(("--- ", "+++ ")):
                raw_val = stripped[4:].split("\t", 1)[0].strip()
                decoded = unquote_git_path(raw_val)
                if decoded and decoded not in ("/dev/null", "."):
                    current_paths.append(_canon(decoded))
        if current_lines:
            sections.append((current_paths, current_lines))

    kept_parts: list[str] = []
    removed_count = 0
    newly_excluded: list[str] = []

    for cand_paths, sec_lines in sections:
        unique_paths = list(dict.fromkeys(cand_paths))
        # Conservative handling: drop unparseable section when exclusions are active
        if not unique_paths and norm_excluded and sec_lines and sec_lines[0].startswith("diff --git "):
            removed_count += 1
            newly_excluded.append("<unparseable_diff_header>")
            continue
        matched_excluded = [p for p in unique_paths if p in norm_excluded or _is_unsupported_path(p)]
        if matched_excluded:
            removed_count += 1
            for mp in matched_excluded:
                if mp not in norm_excluded and mp not in newly_excluded:
                    newly_excluded.append(mp)
            continue
        kept_parts.append("".join(sec_lines))

    return "".join(kept_parts), removed_count, newly_excluded


def apply_input_guardrails(
    diff_content: str,
    changed_files: list[str],
    workspace_path: str | None = None,
    max_input_chars: int = DEFAULT_MAX_INPUT_CHARS,
    max_input_tokens: int = DEFAULT_MAX_INPUT_TOKENS,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> tuple[str, list[str], dict[str, Any]]:
    """Apply input guardrails to PR diff and changed files before LLM analysis.

    - Filters unsupported binary/lock/oversized files AND strips their sections from diff_content.
    - Detects prompt-injection indicator strings (warnings only, never mutates logic).
    - Redacts sensitive credentials/tokens/private keys.
    - Enforces maximum input character and token limits with explicit truncation metadata.
    """
    supported_files, skipped_files = filter_supported_files(
        changed_files=changed_files,
        workspace_path=workspace_path,
        max_file_bytes=max_file_bytes,
    )

    excluded_set = {item["file_path"] for item in skipped_files}
    filtered_diff, removed_sections, extra_excluded = strip_excluded_diff_sections(
        diff_content=diff_content,
        excluded_files=excluded_set,
    )
    for extra_path in extra_excluded:
        skipped_files.append({"file_path": extra_path, "reason": "unsupported_or_lockfile"})

    warnings: list[str] = []
    if skipped_files:
        warnings.append(
            f"Skipped {len(skipped_files)} unsupported or oversized file(s) "
            f"(removed {removed_sections} diff section(s))."
        )

    injection_signals = detect_prompt_injection_signals(filtered_diff)
    if injection_signals:
        warnings.append(
            f"Untrusted content contains prompt-override pattern(s): {', '.join(injection_signals)}. "
            "Wrapped with strict data delimiters."
        )

    redacted_diff, redactions = redact_sensitive_data(filtered_diff)
    total_redactions = sum(redactions.values())
    if total_redactions > 0:
        warnings.append(f"Redacted {total_redactions} potential secret(s) before external LLM submission.")

    truncated = False
    original_tokens = estimate_tokens(redacted_diff)
    effective_char_limit = min(max_input_chars, max_input_tokens * 4)
    if len(redacted_diff) > effective_char_limit:
        truncated = True
        redacted_diff = (
            redacted_diff[:effective_char_limit]
            + "\n\n# [AUDITOR GUARDRAIL: diff truncated to stay within configured input token/size limit]\n"
        )
        warnings.append(
            f"Input diff truncated from ~{original_tokens} tokens to ~{estimate_tokens(redacted_diff)} tokens."
        )

    report: dict[str, Any] = {
        "redactions": redactions,
        "redactions_total": total_redactions,
        "injection_signals": injection_signals,
        "skipped_files": skipped_files,
        "excluded_sections_removed": removed_sections,
        "input_truncated": truncated,
        "estimated_input_tokens_before": original_tokens,
        "estimated_input_tokens_after": estimate_tokens(redacted_diff),
        "warnings": warnings,
    }
    return redacted_diff, supported_files, report


def wrap_untrusted_content(label: str, content: str) -> str:
    """Wrap untrusted repository data with explicit boundary markers."""
    safe_label = re.sub(r"[^A-Za-z0-9 _\-]", "", label).strip() or "UNTRUSTED DATA"
    return (
        f"<<<BEGIN_{safe_label.upper().replace(' ', '_')}>>>\n"
        f"{content}\n"
        f"<<<END_{safe_label.upper().replace(' ', '_')}>>>"
    )


def deduplicate_and_report(findings: list[PredictedFinding]) -> tuple[list[PredictedFinding], int]:
    """Consolidate duplicate findings on (file_path, start_line, end_line, primary_cwe)."""
    seen: dict[tuple[str, int | None, int | None, str], int] = {}
    deduped: list[PredictedFinding] = []
    removed = 0

    for f in findings:
        norm_path = normalize_repo_path(f.file_path)
        key = (norm_path, f.start_line, f.end_line, f.primary_cwe.upper())
        if key not in seen:
            seen[key] = len(deduped)
            deduped.append(f)
        else:
            removed += 1
            # Keep the higher-severity / higher-confidence entry when merging
            idx = seen[key]
            existing = deduped[idx]
            rank = {"low": 1, "medium": 2, "high": 3, "critical": 4}
            if rank.get(str(f.severity).lower(), 0) > rank.get(str(existing.severity).lower(), 0):
                deduped[idx] = f
    return deduped, removed


def resolve_reviewed_file_path(
    raw_path: str | None,
    expected_file_path: str,
    file_line_bounds: dict[str, int] | None = None,
) -> tuple[str | None, str | None]:
    """Validate an LLM-emitted file_path strictly against reviewed files.

    Returns (resolved_path, rejection_reason).
    Never silently reassigns an unrecognized path to expected_file_path.
    """
    expected_norm = normalize_repo_path(expected_file_path) if expected_file_path else ""
    allowed_map: dict[str, str] = {}
    if file_line_bounds:
        for k in file_line_bounds:
            nk = normalize_repo_path(k)
            if nk and nk != ".":
                allowed_map[nk] = nk
    elif expected_norm and expected_norm != ".":
        allowed_map[expected_norm] = expected_norm

    cleaned_raw = str(raw_path).strip() if raw_path is not None else ""
    norm = normalize_repo_path(cleaned_raw) if cleaned_raw else ""

    # Missing/empty path: only permit fallback in unambiguous single-file context
    if not norm or norm == ".":
        if len(allowed_map) == 1:
            return next(iter(allowed_map.values())), None
        return None, "missing_file_path"

    # 1. Exact match
    if norm in allowed_map:
        return allowed_map[norm], None

    # 2. Unambiguous basename or suffix match (e.g., 'handler.py' matching 'src/handler.py')
    basename = Path(norm).name
    matches = [
        canonical
        for canonical in allowed_map.values()
        if Path(canonical).name == basename and ("/" not in norm or canonical.endswith(f"/{norm}"))
    ]
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, f"ambiguous_file_path:{norm}"

    return None, f"unrecognized_file_path:{norm}"


# ---------------------------------------------------------------------------
# Thread-safe shared budget enforcement across concurrent batch jobs
# ---------------------------------------------------------------------------


class BudgetExceededError(RuntimeError):
    """Raised when an LLM request would exceed per-audit or shared batch budget limit."""

    def __init__(self, message: str, scope: str = "batch"):
        super().__init__(message)
        self.scope = scope


@dataclass
class BudgetTicket:
    ticket_id: str
    audit_id: str
    reserved_usd: float
    estimated_prompt_tokens: int
    estimated_completion_tokens: int
    reconciled: bool = False


@dataclass
class SharedBudgetTracker:
    """Thread-safe budget enforcer shared across concurrent audits in a batch.

    Uses atomic reserve/reconcile/release so concurrent workers cannot race past
    the configured batch spending ceiling.
    """

    batch_limit_usd: float | None = None
    per_audit_limit_usd: float | None = None
    on_reserve: Any | None = field(default=None, repr=False)
    on_reconcile: Any | None = field(default=None, repr=False)
    on_unknown: Any | None = field(default=None, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)
    _committed_usd: float = field(default=0.0, init=False)
    _reserved_usd: float = field(default=0.0, init=False)
    _unknown_cost_usd: float = field(default=0.0, init=False)
    _unknown_cost_count: int = field(default=0, init=False)
    _estimated_total_usd: float = field(default=0.0, init=False)
    _per_audit_committed: dict[str, float] = field(default_factory=dict, init=False)
    _per_audit_reserved: dict[str, float] = field(default_factory=dict, init=False)
    _per_audit_unknown: dict[str, float] = field(default_factory=dict, init=False)
    _total_prompt_tokens: int = field(default=0, init=False)
    _total_completion_tokens: int = field(default=0, init=False)
    _counter: int = field(default=0, init=False)

    def restore_state(
        self,
        committed_usd: float = 0.0,
        per_audit_committed: dict[str, float] | None = None,
        reserved_usd: float = 0.0,
        per_audit_reserved: dict[str, float] | None = None,
        unknown_cost_usd: float = 0.0,
        unknown_cost_count: int = 0,
        per_audit_unknown: dict[str, float] | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ) -> None:
        """Restore persisted spending including outstanding reservations (e.g., before retry or restart)."""
        with self._lock:
            self._committed_usd = max(0.0, float(committed_usd))
            self._reserved_usd = max(0.0, float(reserved_usd))
            self._unknown_cost_usd = max(0.0, float(unknown_cost_usd))
            self._unknown_cost_count = max(0, int(unknown_cost_count))
            self._per_audit_committed = {k: max(0.0, float(v)) for k, v in (per_audit_committed or {}).items()}
            self._per_audit_reserved = {k: max(0.0, float(v)) for k, v in (per_audit_reserved or {}).items()}
            self._per_audit_unknown = {k: max(0.0, float(v)) for k, v in (per_audit_unknown or {}).items()}
            self._total_prompt_tokens = max(0, int(prompt_tokens))
            self._total_completion_tokens = max(0, int(completion_tokens))

    def reserve(
        self,
        audit_id: str,
        estimated_prompt_tokens: int,
        estimated_completion_tokens: int,
        cost_per_input_million: float = 3.00,
        cost_per_output_million: float = 15.00,
    ) -> BudgetTicket:
        """Atomically reserve a conservative upper bound for an impending LLM request."""
        est_usd = estimate_cost_usd(
            estimated_prompt_tokens,
            estimated_completion_tokens,
            cost_per_input_million=cost_per_input_million,
            cost_per_output_million=cost_per_output_million,
        )
        with self._lock:
            audit_used = (
                self._per_audit_committed.get(audit_id, 0.0)
                + self._per_audit_reserved.get(audit_id, 0.0)
                + self._per_audit_unknown.get(audit_id, 0.0)
            )
            if self.per_audit_limit_usd is not None and (audit_used + est_usd) > self.per_audit_limit_usd + 1e-9:
                raise BudgetExceededError(
                    f"Per-audit budget limit exceeded (${audit_used + est_usd:.4f} > ${self.per_audit_limit_usd:.2f}).",
                    scope="audit",
                )

            batch_used = self._committed_usd + self._reserved_usd + self._unknown_cost_usd
            if self.batch_limit_usd is not None and (batch_used + est_usd) > self.batch_limit_usd + 1e-9:
                raise BudgetExceededError(
                    f"Shared batch budget limit exceeded (${batch_used + est_usd:.4f} > ${self.batch_limit_usd:.2f}).",
                    scope="batch",
                )

            self._counter += 1
            self._reserved_usd += est_usd
            self._estimated_total_usd += est_usd
            self._per_audit_reserved[audit_id] = self._per_audit_reserved.get(audit_id, 0.0) + est_usd
            ticket = BudgetTicket(
                ticket_id=f"tkt-{self._counter}",
                audit_id=audit_id,
                reserved_usd=est_usd,
                estimated_prompt_tokens=estimated_prompt_tokens,
                estimated_completion_tokens=estimated_completion_tokens,
            )
            cb = self.on_reserve
            total_audit_res = self._per_audit_reserved[audit_id]
            total_batch_res = self._reserved_usd

        # Persist reservation durably BEFORE returning ticket to external dispatcher
        if cb is not None:
            try:
                cb(audit_id, total_audit_res, total_batch_res, ticket.ticket_id)
            except Exception:
                # Roll back in-memory reservation if durable persistence failed
                self.release(ticket)
                raise
        return ticket

    def reconcile(
        self,
        ticket: BudgetTicket,
        actual_prompt_tokens: int,
        actual_completion_tokens: int,
        actual_cost_usd: float | None = None,
        cost_per_input_million: float = 3.00,
        cost_per_output_million: float = 15.00,
    ) -> float:
        """Replace a reservation with actual token consumption and cost."""
        cost = (
            actual_cost_usd
            if actual_cost_usd is not None
            else estimate_cost_usd(
                actual_prompt_tokens,
                actual_completion_tokens,
                cost_per_input_million=cost_per_input_million,
                cost_per_output_million=cost_per_output_million,
            )
        )
        with self._lock:
            if ticket.reconciled:
                return cost
            ticket.reconciled = True
            self._reserved_usd = max(0.0, self._reserved_usd - ticket.reserved_usd)
            self._per_audit_reserved[ticket.audit_id] = max(
                0.0, self._per_audit_reserved.get(ticket.audit_id, 0.0) - ticket.reserved_usd
            )
            self._committed_usd += cost
            self._per_audit_committed[ticket.audit_id] = self._per_audit_committed.get(ticket.audit_id, 0.0) + cost
            self._total_prompt_tokens += max(0, actual_prompt_tokens)
            self._total_completion_tokens += max(0, actual_completion_tokens)
            cb = self.on_reconcile
            audit_comm = self._per_audit_committed[ticket.audit_id]
            batch_comm = self._committed_usd
            audit_res = self._per_audit_reserved[ticket.audit_id]
            batch_res = self._reserved_usd

        if cb is not None:
            cb(
                ticket.audit_id,
                audit_comm,
                batch_comm,
                audit_res,
                batch_res,
                max(0, actual_prompt_tokens),
                max(0, actual_completion_tokens),
                ticket.ticket_id,
            )
        return cost

    def mark_unknown(self, ticket: BudgetTicket, reason: str = "") -> None:
        """Convert an in-flight reservation to unknown consumption after a post-dispatch failure.

        Keeps the conservative upper bound charged against remaining budget instead of
        silently releasing it as $0 when the upstream provider may have billed the request.
        """
        with self._lock:
            if ticket.reconciled:
                return
            ticket.reconciled = True
            self._reserved_usd = max(0.0, self._reserved_usd - ticket.reserved_usd)
            self._per_audit_reserved[ticket.audit_id] = max(
                0.0, self._per_audit_reserved.get(ticket.audit_id, 0.0) - ticket.reserved_usd
            )
            self._unknown_cost_usd += ticket.reserved_usd
            self._unknown_cost_count += 1
            self._per_audit_unknown[ticket.audit_id] = (
                self._per_audit_unknown.get(ticket.audit_id, 0.0) + ticket.reserved_usd
            )
            cb = self.on_unknown
            audit_unk = self._per_audit_unknown[ticket.audit_id]
            batch_unk = self._unknown_cost_usd
            batch_unk_cnt = self._unknown_cost_count
            audit_res = self._per_audit_reserved[ticket.audit_id]
            batch_res = self._reserved_usd
            if reason:
                logger.warning(
                    "Marked reserved $%.4f for audit %s as unknown consumption: %s",
                    ticket.reserved_usd,
                    ticket.audit_id,
                    reason,
                )

        if cb is not None:
            cb(ticket.audit_id, audit_unk, batch_unk, batch_unk_cnt, audit_res, batch_res, ticket.ticket_id)

    def release(self, ticket: BudgetTicket) -> None:
        """Release a reservation when a request failed before completing."""
        with self._lock:
            if ticket.reconciled:
                return
            ticket.reconciled = True
            self._reserved_usd = max(0.0, self._reserved_usd - ticket.reserved_usd)
            self._per_audit_reserved[ticket.audit_id] = max(
                0.0, self._per_audit_reserved.get(ticket.audit_id, 0.0) - ticket.reserved_usd
            )

    def snapshot(self) -> dict[str, Any]:
        """Return a thread-safe snapshot of accumulated usage, unknowns, and remaining limits."""
        with self._lock:
            total_accounted = self._committed_usd + self._reserved_usd + self._unknown_cost_usd
            remaining = (
                round(max(0.0, self.batch_limit_usd - total_accounted), 6)
                if self.batch_limit_usd is not None
                else None
            )
            return {
                "batch_limit_usd": self.batch_limit_usd,
                "per_audit_limit_usd": self.per_audit_limit_usd,
                "estimated_cost_usd": round(self._estimated_total_usd, 6),
                "actual_cost_usd": round(self._committed_usd, 6),
                "reserved_cost_usd": round(self._reserved_usd, 6),
                "unknown_cost_usd": round(self._unknown_cost_usd, 6),
                "unknown_cost_count": self._unknown_cost_count,
                "remaining_budget_usd": remaining,
                "prompt_tokens": self._total_prompt_tokens,
                "completion_tokens": self._total_completion_tokens,
                "total_tokens": self._total_prompt_tokens + self._total_completion_tokens,
            }

    def audit_usage(self, audit_id: str) -> dict[str, float]:
        with self._lock:
            return {
                "actual_cost_usd": round(self._per_audit_committed.get(audit_id, 0.0), 6),
                "reserved_cost_usd": round(self._per_audit_reserved.get(audit_id, 0.0), 6),
                "unknown_cost_usd": round(self._per_audit_unknown.get(audit_id, 0.0), 6),
            }
