"""Adapter connecting ConfigBAuditEngine to ILlmReviewEngine interface for ConfigurationDispatcher."""

from __future__ import annotations

import re
from pathlib import Path

from auditor.llm.chunker import SourceChunker
from auditor.llm.config import DEFAULT_CONFIG_D_PARAMS
from auditor.llm.deduplication import deduplicate_findings
from auditor.llm.engine import ConfigBAuditEngine, ILlmApiClient
from auditor.llm.hybrid_engine import ConfigCHybridReviewEngine
from auditor.llm.parser import ConfigBResponseParser
from auditor.llm.prompt_builder import build_config_d_user_prompt, get_system_prompt
from auditor.llm.static_formatter import format_static_findings_section
from auditor.matcher.path_utils import normalize_repo_path
from auditor.models.finding import DetectionLayer, PredictedFinding
from auditor.models.result import AuditStatus
from auditor.orchestration.interfaces import ILlmReviewEngine, IRepoContextRetriever

_DIFF_FILE_RE = re.compile(r"^\+\+\+\s+(?:b/)?(.+)$")
_DIFF_HUNK_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s+@@")


def annotate_unified_diff_with_line_numbers(diff_content: str) -> tuple[str, bool]:
    """Annotate unified diff context/added lines with target-file 1-indexed line numbers.

    Returns (annotated_text, has_hunks). When no unified diff hunk header is present,
    returns (diff_content, False) unchanged.
    """
    if not diff_content:
        return diff_content, False

    lines = diff_content.splitlines()
    has_hunks = any(_DIFF_HUNK_RE.match(line) for line in lines)
    if not has_hunks:
        return diff_content, False

    out_lines: list[str] = []
    in_hunk = False
    current_line = 0

    for line in lines:
        if line.startswith(("diff --git ", "index ", "--- ", "+++ ")):
            in_hunk = False
            out_lines.append(line)
            continue

        hunk_match = _DIFF_HUNK_RE.match(line)
        if hunk_match:
            current_line = int(hunk_match.group(1))
            in_hunk = True
            out_lines.append(line)
            continue

        if not in_hunk:
            out_lines.append(line)
            continue

        if line.startswith("\\"):
            out_lines.append(line)
        elif line.startswith("-"):
            out_lines.append(f"    {line}")
        elif line.startswith("+"):
            out_lines.append(f"{current_line}: {line}")
            current_line += 1
        elif line.startswith(" ") or line == "":
            out_lines.append(f"{current_line}: {line}")
            current_line += 1
        else:
            in_hunk = False
            out_lines.append(line)

    trailing_nl = "\n" if diff_content.endswith("\n") else ""
    return "\n".join(out_lines) + trailing_nl, True


def resolve_diff_line_bounds(
    diff_content: str,
    workspace_path: str | None = None,
    changed_files: list[str] | None = None,
    default_file_path: str | None = None,
) -> tuple[dict[str, int], int]:
    """Compute per-file maximum valid line numbers from workspace files and diff hunk headers."""
    bounds: dict[str, int] = {}
    default_norm = normalize_repo_path(default_file_path) if default_file_path else ""
    current_file = default_norm if default_norm and default_norm != "." else ""

    for line in (diff_content or "").splitlines():
        file_match = _DIFF_FILE_RE.match(line)
        if file_match:
            raw_path = file_match.group(1).strip()
            if raw_path == "/dev/null":
                current_file = ""
            else:
                norm = normalize_repo_path(raw_path)
                current_file = norm if norm and norm != "." else current_file
            continue

        hunk_match = _DIFF_HUNK_RE.match(line)
        if hunk_match:
            start = int(hunk_match.group(1))
            count = int(hunk_match.group(2)) if hunk_match.group(2) is not None else 1
            hunk_end = max(1, start + max(count, 1) - 1)
            key = current_file or default_norm
            if key and key != ".":
                bounds[key] = max(bounds.get(key, 0), hunk_end)

    candidates: set[str] = set(bounds.keys())
    if default_norm and default_norm != ".":
        candidates.add(default_norm)
    for rel in changed_files or []:
        norm = normalize_repo_path(rel)
        if norm and norm != ".":
            candidates.add(norm)

    if workspace_path:
        ws_root = Path(workspace_path).resolve()
        if ws_root.is_dir():
            for rel in candidates:
                try:
                    target = (ws_root / rel).resolve()
                    if target.is_relative_to(ws_root) and target.is_file():
                        disk_lines = max(1, len(target.read_text(encoding="utf-8", errors="replace").splitlines()))
                        bounds[rel] = max(bounds.get(rel, 0), disk_lines)
                except OSError:
                    continue

    diff_lines = len((diff_content or "").splitlines())
    max_bound = max([diff_lines, 1, *bounds.values()])
    return bounds, max_bound


class AstWorkspaceContextRetriever(IRepoContextRetriever):
    """Adapts RepositoryIndex + RepositoryContextRetriever to ConfigurationDispatcher."""

    def __init__(self, commit_hash: str | None = None):
        self.commit_hash = commit_hash

    def retrieve_context(
        self,
        workspace_path: str | None,
        changed_files: list[str],
        diff_content: str,
    ) -> str:
        """Extract AST-based repository context for changed Python files on disk."""
        if not workspace_path:
            return ""
        ws = Path(workspace_path)
        if not ws.is_dir():
            return ""

        from auditor.llm.context_retriever import RepositoryContextRetriever, RepositoryIndex

        index = RepositoryIndex(ws, self.commit_hash or "HEAD")
        retriever = RepositoryContextRetriever(index)

        chunks: list[str] = []
        for rel_path in changed_files:
            if not rel_path.endswith(".py"):
                continue
            target = ws / rel_path
            if not target.is_file():
                continue
            src = target.read_text(encoding="utf-8", errors="replace")
            line_count = max(1, len(src.splitlines()))
            ctx_text, _, _ = retriever.retrieve_context(
                target_file=rel_path,
                chunk_start=1,
                chunk_end=line_count,
                chunk_code=src,
                max_tokens=DEFAULT_CONFIG_D_PARAMS.context_token_budget,
            )
            if ctx_text:
                chunks.append(ctx_text)
        return "\n\n".join(chunks)


class ConfigBLlmReviewEngineAdapter(ILlmReviewEngine):
    """Adapts ConfigBAuditEngine to ConfigurationDispatcher's ILlmReviewEngine interface."""

    def __init__(self, engine: ConfigBAuditEngine, target_file_path: str = "target.py"):
        self.engine = engine
        self.target_file_path = target_file_path

    def run_llm_review(
        self,
        diff_content: str,
        static_findings: list[PredictedFinding] | None = None,
        repo_context: str | None = None,
        workspace_path: str | None = None,
        changed_files: list[str] | None = None,
        **kwargs,
    ) -> list[PredictedFinding]:
        """Execute LLM review through ConfigBAuditEngine.

        Under Configuration B invariants, static_findings and repo_context are ignored / None.
        diff_content provides the source text, while line bounds reflect workspace/hunk coordinates.
        """
        file_bounds, max_bound = resolve_diff_line_bounds(
            diff_content=diff_content,
            workspace_path=workspace_path,
            changed_files=changed_files,
            default_file_path=self.target_file_path,
        )
        annotated_diff, has_hunks = annotate_unified_diff_with_line_numbers(diff_content)
        status, findings, _ = self.engine.audit_source(
            raw_source=annotated_diff,
            file_path=self.target_file_path,
            total_file_lines_override=max_bound,
            file_line_bounds=file_bounds,
            add_line_numbers=not has_hunks,
        )
        if status != AuditStatus.SUCCESS:
            raise RuntimeError(f"ConfigBAuditEngine execution failed (status: {status.value})")
        return findings


class ConfigCLlmReviewEngineAdapter(ConfigCHybridReviewEngine):
    """Adapter for Configuration C hybrid review engine adhering to ILlmReviewEngine."""

    def run_llm_review(
        self,
        diff_content: str,
        static_findings: list[PredictedFinding] | None = None,
        repo_context: str | None = None,
        workspace_path: str | None = None,
        changed_files: list[str] | None = None,
        forbidden_leakage_terms: list[str] | None = None,
        case_id: str = "config-c-review",
    ) -> list[PredictedFinding]:
        """Execute Config C on PR diff content while validating findings against workspace/hunk line bounds."""
        file_bounds, max_bound = resolve_diff_line_bounds(
            diff_content=diff_content,
            workspace_path=workspace_path,
            changed_files=changed_files,
        )
        annotated_diff, _ = annotate_unified_diff_with_line_numbers(diff_content)
        effective_workspace = None if (annotated_diff and annotated_diff.strip()) else workspace_path
        findings = super().run_llm_review(
            diff_content=annotated_diff,
            static_findings=static_findings,
            repo_context=repo_context,
            workspace_path=effective_workspace,
            changed_files=changed_files,
            forbidden_leakage_terms=forbidden_leakage_terms,
            case_id=case_id,
        )

        validated: list[PredictedFinding] = []
        for f in findings:
            if f.detection_layer != DetectionLayer.HEURISTIC_LLM:
                validated.append(f)
                continue
            bound = file_bounds.get(f.file_path, max_bound)
            if f.start_line is not None and f.start_line > bound:
                continue
            if f.end_line is not None and f.end_line > bound:
                f = f.model_copy(update={"end_line": bound})
            validated.append(f)
        return validated


class ConfigDLlmReviewEngineAdapter(ILlmReviewEngine):
    """Adapter for Configuration D hybrid review aligned with benchmark runner.py.

    Uses the exact same system prompt (get_system_prompt('D')), SourceChunker,
    format_static_findings_section, build_config_d_user_prompt, ConfigBResponseParser,
    and deduplicate_findings as src/auditor/evaluation/runner.py::_run_config_d.
    """

    def __init__(
        self,
        api_client: ILlmApiClient,
        target_file_path: str = "pr_diff.py",
        model_id: str = DEFAULT_CONFIG_D_PARAMS.model_id,
        max_tokens: int = DEFAULT_CONFIG_D_PARAMS.max_completion_tokens,
    ):
        self.api_client = api_client
        self.target_file_path = target_file_path
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.parser = ConfigBResponseParser(model_name=model_id)

    def run_llm_review(
        self,
        diff_content: str,
        static_findings: list[PredictedFinding] | None = None,
        repo_context: str | None = None,
        workspace_path: str | None = None,
        changed_files: list[str] | None = None,
        **kwargs,
    ) -> list[PredictedFinding]:
        """Execute Config D review using canonical benchmark prompt_builder and parser."""
        all_static = static_findings or []
        chunker = SourceChunker(token_budget=DEFAULT_CONFIG_D_PARAMS.source_token_budget)
        annotated_diff, has_hunks = annotate_unified_diff_with_line_numbers(diff_content)
        chunks = chunker.chunk_source(
            annotated_diff or "# empty diff\n",
            self.target_file_path,
            add_line_numbers=not has_hunks,
        )
        if not chunks:
            return []

        system_prompt = get_system_prompt(config="D")
        static_dicts = [f.model_dump() for f in all_static]
        file_bounds, total_lines = resolve_diff_line_bounds(
            diff_content=diff_content,
            workspace_path=workspace_path,
            changed_files=changed_files,
            default_file_path=self.target_file_path,
        )
        all_llm_findings: list[PredictedFinding] = []

        for chunk in chunks:
            static_section, _, _ = format_static_findings_section(
                findings=static_dicts,
                chunk=chunk,
                token_budget=DEFAULT_CONFIG_D_PARAMS.static_token_budget,
                token_counter=chunker.count_tokens,
            )
            user_prompt = build_config_d_user_prompt(
                chunk,
                static_section=static_section,
                context_section=repo_context or "",
            )
            raw_text, _, _ = self.api_client.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                max_tokens=self.max_tokens,
                model_id=self.model_id,
                thinking_type=DEFAULT_CONFIG_D_PARAMS.thinking_type,
                thinking_effort=DEFAULT_CONFIG_D_PARAMS.thinking_effort,
            )
            parsed = self.parser.parse_response(
                raw_text=raw_text,
                expected_file_path=self.target_file_path,
                total_file_lines=total_lines,
                chunk_start_line=chunk.start_line,
                chunk_end_line=chunk.end_line,
                file_line_bounds=file_bounds,
            )
            all_llm_findings.extend(parsed)

        return deduplicate_findings(all_llm_findings)
