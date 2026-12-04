"""CI/CD command-line runner for executing AI Code Auditor on a workspace or Pull Request."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from auditor.models.config import AuditConfiguration
from auditor.models.finding import PredictedFinding
from auditor.models.request import AuditRequest
from auditor.models.result import AuditRunResult, AuditStatus
from auditor.orchestration.dispatcher import ConfigurationDispatcher
from auditor.orchestration.git_provider import PrecomputedDiffProvider
from auditor.orchestration.interfaces import IRepoContextRetriever


class _AstWorkspaceContextRetriever(IRepoContextRetriever):
    """Adapts RepositoryIndex + RepositoryContextRetriever to ConfigurationDispatcher."""

    def __init__(self, commit_hash: str):
        self.commit_hash = commit_hash

    def retrieve_context(
        self,
        workspace_path: str | None,
        changed_files: list[str],
        diff_content: str,
    ) -> str:
        if not workspace_path:
            return ""
        from auditor.llm.config import DEFAULT_CONFIG_D_PARAMS
        from auditor.llm.context_retriever import RepositoryContextRetriever, RepositoryIndex

        ws = Path(workspace_path)
        index = RepositoryIndex(ws, self.commit_hash)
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


def _collect_diff_and_files(
    workspace: Path,
    head_commit: str,
    base_commit: str | None,
) -> tuple[str, list[str]]:
    """Compute unified diff and changed Python files via git, or scan workspace Python files."""
    if base_commit and (workspace / ".git").exists():
        diff_range = f"{base_commit}..{head_commit}"
        names_proc = subprocess.run(
            ["git", "-C", str(workspace), "diff", "--name-only", diff_range],
            capture_output=True,
            text=True,
            check=False,
        )
        patch_proc = subprocess.run(
            ["git", "-C", str(workspace), "diff", diff_range],
            capture_output=True,
            text=True,
            check=False,
        )
        if names_proc.returncode == 0:
            files = [line.strip().replace("\\", "/") for line in names_proc.stdout.splitlines() if line.strip()]
            return patch_proc.stdout, files

    py_files = [
        str(p.relative_to(workspace)).replace("\\", "/")
        for p in sorted(workspace.rglob("*.py"))
        if ".venv" not in p.parts and ".git" not in p.parts
    ]
    diff_parts: list[str] = []
    for rel in py_files[:20]:
        content = (workspace / rel).read_text(encoding="utf-8", errors="replace")
        diff_parts.append(f"--- /dev/null\n+++ b/{rel}\n{content}")
    return "\n".join(diff_parts), py_files


def _build_dispatcher(config: AuditConfiguration, workspace: Path, head_commit: str, diff_content: str, changed_files: list[str]) -> ConfigurationDispatcher:
    diff_provider = PrecomputedDiffProvider(diff_content=diff_content, changed_files=changed_files)
    if config == AuditConfiguration.A:
        return ConfigurationDispatcher(diff_provider=diff_provider)

    api_key = (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    base_url = (
        os.environ.get("AUDITOR_LLM_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.anthropic.com"
    ).strip()
    model_id = (
        os.environ.get("AUDITOR_LLM_MODEL")
        or os.environ.get("OPEN_AI_MODEL")
        or "claude-sonnet-4-6"
    ).strip()

    if not api_key:
        return ConfigurationDispatcher(diff_provider=diff_provider)

    from auditor.llm.adapter import (
        ConfigBLlmReviewEngineAdapter,
        ConfigCLlmReviewEngineAdapter,
        ConfigDLlmReviewEngineAdapter,
    )
    from auditor.llm.anthropic_client import AnthropicApiClient
    from auditor.llm.credentials import GatewayCredentials
    from auditor.llm.engine import ConfigBAuditEngine

    creds = GatewayCredentials(api_key=api_key, base_url=base_url.rstrip("/"), model_id=model_id)
    client = AnthropicApiClient(credentials=creds)

    if config == AuditConfiguration.B:
        llm_engine = ConfigBLlmReviewEngineAdapter(
            engine=ConfigBAuditEngine(api_client=client),
            target_file_path=changed_files[0] if changed_files else "target.py",
        )
        return ConfigurationDispatcher(diff_provider=diff_provider, llm_engine=llm_engine)

    if config == AuditConfiguration.D:
        return ConfigurationDispatcher(
            diff_provider=diff_provider,
            llm_engine=ConfigDLlmReviewEngineAdapter(
                api_client=client,
                target_file_path=changed_files[0] if changed_files else "pr_diff.py",
                model_id=model_id,
            ),
            context_retriever=_AstWorkspaceContextRetriever(head_commit),
        )

    return ConfigurationDispatcher(
        diff_provider=diff_provider,
        llm_engine=ConfigCLlmReviewEngineAdapter(api_client=client),
    )


def _format_markdown(result: AuditRunResult, repo: str, head_commit: str, pr_number: int | None) -> str:
    lines: list[str] = [
        "## AI Code Auditor — CI Scan Report",
        "",
        f"- **Repository:** `{repo}`",
        f"- **PR:** `{f'#{pr_number}' if pr_number else 'N/A'}`",
        f"- **Commit:** `{head_commit[:12]}`",
        f"- **Configuration:** `Config {result.configuration.value}`",
        f"- **Status:** `{result.status.value}`",
        f"- **Findings:** `{len(result.findings)}`",
        "",
    ]
    if result.error_message:
        lines.append(f"> **Note:** {result.error_message}")
        lines.append("")

    if not result.findings:
        lines.append("No security or logic issues detected within the audited scope.")
        return "\n".join(lines) + "\n"

    lines.extend([
        "| File:Line | Severity | CWE | Title | Suggestion |",
        "| :--- | :---: | :---: | :--- | :--- |",
    ])
    for f in result.findings:
        loc = f"`{f.file_path}:{f.start_line or 1}`"
        sev = str(f.severity.value if hasattr(f.severity, "value") else f.severity).upper()
        title = f.title.replace("|", "\\|").replace("\n", " ")
        suggestion = (f.suggestion or "-").replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {loc} | {sev} | `{f.primary_cwe}` | {title} | {suggestion} |")

    return "\n".join(lines) + "\n"


def _serialize_finding(f: PredictedFinding) -> dict[str, Any]:
    return {
        "finding_id": f.finding_id,
        "detection_layer": str(f.detection_layer.value if hasattr(f.detection_layer, "value") else f.detection_layer),
        "tool_name": f.tool_name,
        "category_id": f.category_id,
        "primary_cwe": f.primary_cwe,
        "file_path": f.file_path,
        "start_line": f.start_line,
        "end_line": f.end_line,
        "severity": str(f.severity.value if hasattr(f.severity, "value") else f.severity),
        "confidence": str(f.confidence.value if hasattr(f.confidence, "value") else f.confidence),
        "title": f.title,
        "description": f.description,
        "suggestion": f.suggestion,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run AI Code Auditor in CI/CD.")
    parser.add_argument("--workspace", default=".", help="Path to repository workspace.")
    parser.add_argument("--repo", default="local/repo", help="Repository full_name (owner/repo).")
    parser.add_argument("--head-commit", default="HEAD", help="PR head commit SHA.")
    parser.add_argument("--base-commit", default=None, help="PR base commit SHA.")
    parser.add_argument("--pr-number", type=int, default=None, help="Pull Request number.")
    parser.add_argument("--config", default="A", choices=["A", "B", "C", "D"], help="Audit configuration.")
    parser.add_argument("--output-json", default="audit-report.json", help="Output JSON report path.")
    parser.add_argument("--output-markdown", default="audit-report.md", help="Output Markdown summary path.")
    parser.add_argument("--fail-on-critical", action="store_true", help="Exit non-zero if critical findings exist.")
    args = parser.parse_args(argv)

    workspace = Path(args.workspace).resolve()
    config = AuditConfiguration(args.config)
    diff_content, changed_files = _collect_diff_and_files(workspace, args.head_commit, args.base_commit)

    dispatcher = _build_dispatcher(config, workspace, args.head_commit, diff_content, changed_files)
    request = AuditRequest(
        request_id=f"ci-{uuid.uuid4().hex[:12]}",
        repository_id=args.repo,
        pr_number=args.pr_number,
        head_commit=args.head_commit,
        base_commit=args.base_commit,
        configuration=config,
        workspace_path=str(workspace),
    )
    result = dispatcher.dispatch(request)

    report_payload = {
        "run_id": result.run_id,
        "request_id": result.request_id,
        "repository": args.repo,
        "pr_number": args.pr_number,
        "head_commit": args.head_commit,
        "base_commit": args.base_commit,
        "configuration": result.configuration.value,
        "status": result.status.value,
        "error_message": result.error_message,
        "changed_files": changed_files,
        "finding_count": len(result.findings),
        "findings": [_serialize_finding(f) for f in result.findings],
        "provenance": result.provenance,
    }

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

    out_md = Path(args.output_markdown)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(_format_markdown(result, args.repo, args.head_commit, args.pr_number), encoding="utf-8")

    if result.status == AuditStatus.FAILED:
        return 1
    if args.fail_on_critical and any(
        str(getattr(f.severity, "value", f.severity)).lower() == "critical" for f in result.findings
    ):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
