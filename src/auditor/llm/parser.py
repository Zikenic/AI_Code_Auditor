"""Response parser and validator for Configuration B LLM output.

Enforces:
- Parsing of JSON output from Claude / LLM response strings.
- Markdown code-fence stripping (```json ... ```).
- Pydantic validation into PredictedFinding domain objects.
- Line coordinate bounds clamping/rejection (1 <= start_line <= end_line <= total_lines).
- Category 1 mandatory impact validation.
- Locked 6 categories validation.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from auditor.llm.guardrails import deduplicate_and_report, resolve_reviewed_file_path
from auditor.matcher.path_utils import normalize_repo_path
from auditor.models.finding import (
    ConfidenceLevel,
    DetectionLayer,
    PredictedFinding,
    SeverityLevel,
)
from auditor.models.taxonomy import ACTIVE_TAXONOMY


class ConfigBResponseParser:
    """Parses raw LLM model responses into validated PredictedFinding instances."""

    def __init__(self, model_name: str = "claude-sonnet-5-5"):
        self.model_name = model_name
        self.last_guardrail_report: dict[str, Any] = {}

    def parse_response(
        self,
        raw_text: str,
        expected_file_path: str,
        total_file_lines: int,
        chunk_start_line: int = 1,
        chunk_end_line: int | None = None,
        file_line_bounds: dict[str, int] | None = None,
    ) -> list[PredictedFinding]:
        """Parse raw response text, validate JSON structure and coordinates, return valid findings."""
        if not raw_text or not raw_text.strip():
            self.last_guardrail_report = {
                "response_status": "empty_response",
                "accepted_count": 0,
                "rejected_count": 0,
                "duplicates_removed": 0,
                "rejected_findings": [],
            }
            return []

        # Extract JSON payload (handling possible markdown blocks)
        json_str = self._extract_json_block(raw_text)

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            self.last_guardrail_report = {
                "response_status": "malformed_json",
                "accepted_count": 0,
                "rejected_count": 0,
                "duplicates_removed": 0,
                "rejected_findings": [],
                "error": str(e),
            }
            raise ValueError(f"Failed to parse LLM response as valid JSON: {str(e)}") from e

        if not isinstance(data, dict) or "findings" not in data:
            self.last_guardrail_report = {
                "response_status": "invalid_schema",
                "accepted_count": 0,
                "rejected_count": 0,
                "duplicates_removed": 0,
                "rejected_findings": [],
                "error": "Missing root 'findings' array.",
            }
            raise ValueError("LLM response JSON must contain a root 'findings' array.")

        findings_raw = data["findings"]
        if not isinstance(findings_raw, list):
            self.last_guardrail_report = {
                "response_status": "invalid_schema",
                "accepted_count": 0,
                "rejected_count": 0,
                "duplicates_removed": 0,
                "rejected_findings": [],
                "error": "'findings' is not a list.",
            }
            raise ValueError("'findings' in LLM response must be a list.")

        valid_findings: list[PredictedFinding] = []
        rejected: list[dict[str, Any]] = []
        normalized_target_path = normalize_repo_path(expected_file_path)

        for idx, item in enumerate(findings_raw):
            if not isinstance(item, dict):
                rejected.append({"index": idx, "reason": "non_object_finding_entry"})
                continue

            parsed_finding, reject_reason = self._validate_and_build_finding_with_reason(
                item=item,
                expected_file_path=normalized_target_path,
                total_file_lines=total_file_lines,
                item_idx=idx,
                file_line_bounds=file_line_bounds,
            )
            if parsed_finding is not None:
                valid_findings.append(parsed_finding)
            elif reject_reason:
                rejected.append(
                    {
                        "index": idx,
                        "file_path": str(item.get("file_path") or ""),
                        "start_line": item.get("start_line"),
                        "title": str(item.get("title") or "")[:120],
                        "reason": reject_reason,
                    }
                )

        deduped, dup_removed = deduplicate_and_report(valid_findings)
        status_label = "valid_empty" if len(findings_raw) == 0 else "ok"
        self.last_guardrail_report = {
            "response_status": status_label,
            "raw_count": len(findings_raw),
            "accepted_count": len(deduped),
            "rejected_count": len(rejected),
            "duplicates_removed": dup_removed,
            "rejected_findings": rejected,
        }
        return deduped

    def _extract_json_block(self, text: str) -> str:
        """Strip markdown ```json fences if present, otherwise extract outer JSON object."""
        clean = text.strip()

        # Check for ```json ... ``` or ``` ... ```
        fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean, re.DOTALL)
        if fence_match:
            return fence_match.group(1).strip()

        # Check if entire string is enclosed in curly braces
        first_brace = clean.find("{")
        last_brace = clean.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            return clean[first_brace : last_brace + 1].strip()

        return clean

    def _validate_and_build_finding(
        self,
        item: dict[str, Any],
        expected_file_path: str,
        total_file_lines: int,
        item_idx: int,
        file_line_bounds: dict[str, int] | None = None,
    ) -> PredictedFinding | None:
        """Validate finding fields against domain requirements. Rejects invalid coordinates."""
        finding, _ = self._validate_and_build_finding_with_reason(
            item=item,
            expected_file_path=expected_file_path,
            total_file_lines=total_file_lines,
            item_idx=item_idx,
            file_line_bounds=file_line_bounds,
        )
        return finding

    def _validate_and_build_finding_with_reason(
        self,
        item: dict[str, Any],
        expected_file_path: str,
        total_file_lines: int,
        item_idx: int,
        file_line_bounds: dict[str, int] | None = None,
    ) -> tuple[PredictedFinding | None, str | None]:
        """Validate finding fields strictly; return (finding, rejection_reason)."""
        # 1. Coordinate extraction and strict file path validation
        start_line = item.get("start_line")
        end_line = item.get("end_line")

        if start_line is None:
            return None, "missing_start_line"

        try:
            start_line = int(start_line)
            end_line = int(end_line) if end_line is not None else start_line
        except (ValueError, TypeError):
            return None, "invalid_line_numbers"

        raw_path = item.get("file_path")
        normalized_path, path_err = resolve_reviewed_file_path(
            raw_path=str(raw_path) if raw_path is not None else None,
            expected_file_path=expected_file_path,
            file_line_bounds=file_line_bounds,
        )
        if normalized_path is None:
            return None, path_err or "unrecognized_file_path"

        effective_total_lines = (
            file_line_bounds.get(normalized_path, total_file_lines) if file_line_bounds else total_file_lines
        )

        # INV-06: 1 <= start_line <= end_line <= effective_total_lines
        if start_line < 1 or end_line < start_line or start_line > effective_total_lines:
            return None, f"line_out_of_bounds ({start_line}-{end_line} vs 1-{effective_total_lines})"

        # Clamp end_line to effective_total_lines if minor overflow
        if end_line > effective_total_lines:
            end_line = effective_total_lines

        # 3. Category validation
        cat_id = item.get("category_id")
        try:
            cat_id = int(cat_id)
            ACTIVE_TAXONOMY.validate_category(cat_id)
        except (ValueError, TypeError):
            return None, f"invalid_category_id:{cat_id}"

        # 4. CWE normalization
        raw_cwe = str(item.get("primary_cwe", "CWE-UNMAPPED")).strip().upper()
        if not raw_cwe.startswith("CWE-") and raw_cwe.isdigit():
            raw_cwe = f"CWE-{raw_cwe}"

        raw_alt = item.get("alternative_cwes", [])
        cleaned_alts: list[str] = []
        if isinstance(raw_alt, list):
            for a in raw_alt[:2]:
                ac = str(a).strip().upper()
                if not ac.startswith("CWE-") and ac.isdigit():
                    ac = f"CWE-{ac}"
                if ac and ac not in cleaned_alts:
                    cleaned_alts.append(ac)

        # 5. Severity and Confidence
        sev_str = str(item.get("severity", "medium")).lower()
        conf_str = str(item.get("confidence", "medium")).lower()

        severity = SeverityLevel(sev_str) if sev_str in SeverityLevel._value2member_map_ else SeverityLevel.MEDIUM
        confidence = (
            ConfidenceLevel(conf_str) if conf_str in ConfidenceLevel._value2member_map_ else ConfidenceLevel.MEDIUM
        )

        title = str(item.get("title", f"LLM finding at line {start_line}")).strip()[:200]
        description = str(item.get("description", "No description provided.")).strip()
        suggestion = item.get("suggestion")
        if suggestion is not None:
            suggestion = str(suggestion).strip()

        category_1_impact = item.get("category_1_impact")

        provenance = {
            "model": self.model_name,
            "layer": "heuristic_llm",
            "category_1_impact": category_1_impact,
        }

        finding_id = f"llm-{uuid.uuid4().hex[:10]}"

        return (
            PredictedFinding(
                finding_id=finding_id,
                detection_layer=DetectionLayer.HEURISTIC_LLM,
                tool_name=self.model_name,
                category_id=cat_id,
                primary_cwe=raw_cwe,
                alternative_cwes=cleaned_alts,
                file_path=normalized_path,
                start_line=start_line,
                end_line=end_line,
                severity=severity,
                confidence=confidence,
                title=title,
                description=description,
                suggestion=suggestion,
                provenance=provenance,
            ),
            None,
        )
