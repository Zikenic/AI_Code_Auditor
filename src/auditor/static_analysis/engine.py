"""Deterministic static-analysis engine implementing IStaticAnalysisEngine.

Executes pinned Ruff and Semgrep Community Edition runners against controlled
source copies with repository-controlled suppression isolation.
"""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

from auditor.models.finding import PredictedFinding
from auditor.orchestration.interfaces import IStaticAnalysisEngine
from auditor.static_analysis import (
    RULESET_MANIFEST_PATH,
    SEMGREP_RULES_PATH,
)
from auditor.static_analysis.mapper import FindingMapper
from auditor.static_analysis.suppression import ControlledSourceWorkspace

logger = logging.getLogger(__name__)


def deduplicate_static_findings(findings: list[PredictedFinding]) -> list[PredictedFinding]:
    """Deduplicate static findings on identical file, overlapping locus, and matching CWE."""
    if len(findings) <= 1:
        return findings

    deduped: list[PredictedFinding] = []
    for f in findings:
        matched = False
        for existing in deduped:
            if (
                existing.file_path == f.file_path
                and existing.category_id == f.category_id
                and existing.primary_cwe == f.primary_cwe
            ):
                # Check line overlap or proximity within +-2 lines
                if (
                    existing.start_line is not None
                    and existing.end_line is not None
                    and f.start_line is not None
                    and f.end_line is not None
                ):
                    overlap = max(0, min(existing.end_line, f.end_line) - max(existing.start_line, f.start_line) + 1)
                    proximity = abs(existing.start_line - f.start_line) <= 2
                    if overlap > 0 or proximity:
                        # Merge provenance
                        existing_tools = existing.provenance.get("tools", [existing.tool_name])
                        if f.tool_name not in existing_tools:
                            existing_tools.append(f.tool_name)
                        existing.provenance["tools"] = existing_tools
                        matched = True
                        break
        if not matched:
            deduped.append(f)

    return deduped


class StaticAnalysisEngine(IStaticAnalysisEngine):
    """Executes deterministic static analysis (Ruff and Semgrep CE) under frozen ruleset and suppression isolation."""

    def __init__(
        self,
        manifest_path: Path | str | None = None,
        semgrep_rules_path: Path | str | None = None,
        timeout_seconds: int = 60,
    ):
        self.manifest_path = Path(manifest_path) if manifest_path else RULESET_MANIFEST_PATH
        self.semgrep_rules_path = Path(semgrep_rules_path) if semgrep_rules_path else SEMGREP_RULES_PATH
        self.timeout_seconds = timeout_seconds
        self.mapper = FindingMapper(self.manifest_path)
        self.last_run_report: dict[str, Any] = {}

    def run_static_analysis(
        self,
        workspace_path: str | None,
        changed_files: list[str],
    ) -> list[PredictedFinding]:
        """Run deterministic static checks and emit normalized findings.

        Populates ``self.last_run_report`` so callers can distinguish valid zero-finding
        runs from tool-unavailable, timeout, invalid-output, or partial-failure outcomes.
        """
        # 1. Filter changed files to Python source files only
        py_files = [f for f in changed_files if f.endswith(".py")]
        if not py_files:
            self.last_run_report = {
                "overall_status": "ok",
                "tools": {
                    "ruff": {"status": "skipped", "reason": "no_python_files"},
                    "semgrep": {"status": "skipped", "reason": "no_python_files"},
                },
                "errors": [],
            }
            return []

        base_path = Path(workspace_path) if workspace_path else Path.cwd()
        raw_findings: list[PredictedFinding] = []

        # 2. Execute under ControlledSourceWorkspace (suppression isolation)
        with ControlledSourceWorkspace(base_path, py_files) as controlled_ws:
            if not controlled_ws.copied_files:
                self.last_run_report = {
                    "overall_status": "ok",
                    "tools": {
                        "ruff": {"status": "skipped", "reason": "no_matching_files_on_disk"},
                        "semgrep": {"status": "skipped", "reason": "no_matching_files_on_disk"},
                    },
                    "errors": [],
                }
                return []

            # Map from isolated absolute path to original relative repository path
            path_mapping: dict[str, str] = {}
            for copied in controlled_ws.copied_files:
                rel_path = str(copied.relative_to(controlled_ws.isolated_root)).replace("\\", "/")
                path_mapping[str(copied.resolve())] = rel_path
                path_mapping[str(copied).lower()] = rel_path
                path_mapping[str(copied).replace("\\", "/").lower()] = rel_path

            # 3. Execute Ruff Runner
            ruff_findings, ruff_status = self._run_ruff_with_status(controlled_ws.copied_files, path_mapping)
            raw_findings.extend(ruff_findings)

            # 4. Execute Semgrep Runner
            semgrep_findings, semgrep_status = self._run_semgrep_with_status(controlled_ws.copied_files, path_mapping)
            raw_findings.extend(semgrep_findings)

        statuses = [ruff_status["status"], semgrep_status["status"]]
        ok_count = sum(1 for s in statuses if s == "ok")
        fail_count = sum(1 for s in statuses if s in ("unavailable", "timeout", "invalid_output", "failed"))
        errors = [
            f"{tool}: {info['error']}"
            for tool, info in (("ruff", ruff_status), ("semgrep", semgrep_status))
            if info.get("error")
        ]
        if fail_count == 0:
            overall = "ok"
        elif ok_count > 0:
            overall = "partial"
        else:
            overall = "failed"

        self.last_run_report = {
            "overall_status": overall,
            "tools": {"ruff": ruff_status, "semgrep": semgrep_status},
            "errors": errors,
        }

        # 5. Deduplicate and return
        return deduplicate_static_findings(raw_findings)

    def _run_ruff(
        self,
        target_files: list[Path],
        path_mapping: dict[str, str],
    ) -> list[PredictedFinding]:
        findings, _ = self._run_ruff_with_status(target_files, path_mapping)
        return findings

    def _run_ruff_with_status(
        self,
        target_files: list[Path],
        path_mapping: dict[str, str],
    ) -> tuple[list[PredictedFinding], dict[str, Any]]:
        """Execute pinned Ruff CLI in isolated mode and report structured status."""
        cmd = [
            "uv",
            "run",
            "ruff",
            "check",
            "--isolated",
            "--ignore-noqa",
            "--no-respect-gitignore",
            "--no-cache",
            "--select",
            "S,B,F601,F602,F631,F632,F634",
            "--output-format",
            "json",
        ] + [str(p) for p in target_files]

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            msg = f"Ruff static analysis timed out after {self.timeout_seconds}s"
            logger.warning(msg)
            return [], {"status": "timeout", "error": msg, "findings_count": 0}
        except FileNotFoundError as e:
            msg = f"Ruff tool unavailable: {e}"
            logger.error(msg)
            return [], {"status": "unavailable", "error": msg, "findings_count": 0}
        except Exception as e:
            msg = f"Ruff execution error: {e}"
            logger.error(msg)
            return [], {"status": "failed", "error": msg, "findings_count": 0}

        # Ruff exits with 0 (clean) or 1 (violations). Exit >= 2 indicates execution error.
        if not res.stdout.strip():
            if res.returncode not in (0, 1):
                err = (res.stderr or "").strip()[:240] or f"exit code {res.returncode}"
                logger.error("Ruff failed (%s)", err)
                return [], {"status": "unavailable", "error": err, "findings_count": 0}
            return [], {"status": "ok", "findings_count": 0}

        try:
            items = json.loads(res.stdout)
        except json.JSONDecodeError:
            msg = f"Failed to parse Ruff JSON output: {res.stdout[:200]}"
            logger.error(msg)
            return [], {"status": "invalid_output", "error": msg, "findings_count": 0}

        if not isinstance(items, list):
            return [], {"status": "invalid_output", "error": "Ruff JSON output is not a list.", "findings_count": 0}

        findings: list[PredictedFinding] = []
        for item in items:
            raw_filename = str(item.get("filename") or "")
            rel_file = self._resolve_relative_path(raw_filename, path_mapping)
            try:
                finding = self.mapper.map_ruff_finding(item, rel_file)
                findings.append(finding)
            except Exception as e:
                logger.warning("Error mapping Ruff finding: %s", e)

        return findings, {"status": "ok", "findings_count": len(findings)}

    def _run_semgrep(
        self,
        target_files: list[Path],
        path_mapping: dict[str, str],
    ) -> list[PredictedFinding]:
        findings, _ = self._run_semgrep_with_status(target_files, path_mapping)
        return findings

    def _run_semgrep_with_status(
        self,
        target_files: list[Path],
        path_mapping: dict[str, str],
    ) -> tuple[list[PredictedFinding], dict[str, Any]]:
        """Execute pinned Semgrep CE CLI in isolated mode and report structured status."""
        if not self.semgrep_rules_path.exists():
            msg = f"Semgrep rules file not found: {self.semgrep_rules_path}"
            logger.error(msg)
            return [], {"status": "unavailable", "error": msg, "findings_count": 0}

        cmd = [
            "uv",
            "run",
            "semgrep",
            "scan",
            "--config",
            str(self.semgrep_rules_path),
            "--disable-version-check",
            "--metrics=off",
            "--no-git-ignore",
            "--json",
        ] + [str(p) for p in target_files]

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            msg = f"Semgrep static analysis timed out after {self.timeout_seconds}s"
            logger.warning(msg)
            return [], {"status": "timeout", "error": msg, "findings_count": 0}
        except FileNotFoundError as e:
            msg = f"Semgrep tool unavailable: {e}"
            logger.error(msg)
            return [], {"status": "unavailable", "error": msg, "findings_count": 0}
        except Exception as e:
            msg = f"Semgrep execution error: {e}"
            logger.error(msg)
            return [], {"status": "failed", "error": msg, "findings_count": 0}

        if not res.stdout.strip():
            if res.returncode != 0:
                err = (res.stderr or "").strip()[:240] or f"exit code {res.returncode}"
                logger.error("Semgrep failed (%s)", err)
                return [], {"status": "unavailable", "error": err, "findings_count": 0}
            return [], {"status": "ok", "findings_count": 0}

        try:
            data = json.loads(res.stdout)
        except json.JSONDecodeError:
            msg = f"Failed to parse Semgrep JSON output: {res.stdout[:200]}"
            logger.error(msg)
            return [], {"status": "invalid_output", "error": msg, "findings_count": 0}

        if not isinstance(data, dict):
            return [], {"status": "invalid_output", "error": "Semgrep JSON output is not an object.", "findings_count": 0}

        results = data.get("results", [])
        findings: list[PredictedFinding] = []
        for item in results:
            raw_path = str(item.get("path") or "")
            rel_file = self._resolve_relative_path(raw_path, path_mapping)
            try:
                finding = self.mapper.map_semgrep_finding(item, rel_file)
                findings.append(finding)
            except Exception as e:
                logger.warning("Error mapping Semgrep finding: %s", e)

        return findings, {"status": "ok", "findings_count": len(findings)}

    def _resolve_relative_path(self, raw_path: str, path_mapping: dict[str, str]) -> str:
        """Resolve raw file path from tool output back to original repository-relative path."""
        # 1. Exact match in path mapping
        if raw_path in path_mapping:
            return path_mapping[raw_path]

        resolved_str = str(Path(raw_path).resolve())
        if resolved_str in path_mapping:
            return path_mapping[resolved_str]

        lower_key = raw_path.lower()
        if lower_key in path_mapping:
            return path_mapping[lower_key]

        normalized_forward = raw_path.replace("\\", "/").lower()
        for k, v in path_mapping.items():
            if k in normalized_forward or normalized_forward.endswith(v.lower()):
                return v

        # Fallback: clean path basename or relative
        return Path(raw_path).name
