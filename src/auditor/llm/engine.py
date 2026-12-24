"""Configuration B Audit Engine executing LLM-only code reviews.

Adheres strictly to:
- Project Documents/dataset/configuration_input_protocol.md
- Hierarchical chunking (Tier 1/2/3) under 16,000 source token budget
- Ground-truth blindness (INV-02, INV-09)
- FR-09 Partial-run scoring policy: if any chunk fails, case findings are discarded (0 emitted)
- Deterministic deduplication (INV-07)
- $20 budget ceiling guard
"""

from __future__ import annotations

import datetime
import time
from typing import Any, Protocol

from auditor.llm.chunker import SourceChunk, SourceChunker
from auditor.llm.config import DEFAULT_CONFIG_B_PARAMS, ConfigBExecutionConfig
from auditor.llm.cost_tracker import CostTracker
from auditor.llm.deduplication import deduplicate_findings
from auditor.llm.parser import ConfigBResponseParser
from auditor.llm.prompt_builder import (
    assert_zero_answer_leakage,
    build_config_c_user_prompt,
    build_user_prompt,
    get_system_prompt,
)
from auditor.llm.static_formatter import format_static_findings_section
from auditor.models.finding import PredictedFinding
from auditor.models.result import AuditStatus


class ILlmApiClient(Protocol):
    """Protocol for LLM client communication (Anthropic, mock, or synthetic fixture)."""

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        model_id: str,
        thinking_type: str = "adaptive",
        thinking_effort: str = "medium",
    ) -> tuple[str, int, int]:
        """Return (completion_text, prompt_tokens, completion_tokens)."""
        ...


class ConfigBAuditEngine:
    """Configuration B Auditor: Zero-context semantic LLM code auditor."""

    def __init__(
        self,
        api_client: ILlmApiClient | None = None,
        config: ConfigBExecutionConfig = DEFAULT_CONFIG_B_PARAMS,
        chunker: SourceChunker | None = None,
        cost_tracker: CostTracker | None = None,
        token_counter: Any | None = None,
        unit_store: Any | None = None,
        budget_guard: Any | None = None,
        manifest_sha256: str | None = None,
        run_id: str | None = None,
        allow_retry_uncertain: bool = False,
        allow_retry_lost_response: bool = False,
    ):
        self.api_client = api_client
        self.config = config
        self.token_counter = token_counter
        self.unit_store = unit_store
        self.budget_guard = budget_guard
        self.manifest_sha256 = manifest_sha256
        self.run_id = run_id
        self.allow_retry_uncertain = allow_retry_uncertain
        self.allow_retry_lost_response = allow_retry_lost_response
        self.chunker = chunker or SourceChunker(
            token_budget=config.source_token_budget,
            token_counter=token_counter.count_source_tokens if token_counter else None,
        )
        self.cost_tracker = cost_tracker or CostTracker(
            cost_per_input_million=config.cost_per_input_million,
            cost_per_output_million=config.cost_per_output_million,
            budget_ceiling_usd=config.budget_ceiling_usd,
        )
        self.parser = ConfigBResponseParser(model_name=config.model_id)

    def audit_source(
        self,
        raw_source: str,
        file_path: str,
        case_id: str = "CASE-AUDIT",
        forbidden_leakage_terms: list[str] | None = None,
        static_findings: list[dict[str, Any]] | None = None,
        config_name: str = "B",
        total_file_lines_override: int | None = None,
        file_line_bounds: dict[str, int] | None = None,
        add_line_numbers: bool = True,
    ) -> tuple[AuditStatus, list[PredictedFinding], dict[str, Any]]:
        """Audit target file source code through Configuration B or C pipeline.

        Returns (status, findings, metadata).
        Enforces partial-run failure policy: if any chunk fails or raises an error,
        all findings are discarded and status is set to FAILED/PARTIAL with 0 findings.
        """
        start_time = time.time()

        # Step 1: Chunk source code according to hierarchical policy
        chunks: list[SourceChunk] = self.chunker.chunk_source(
            raw_source,
            file_path,
            add_line_numbers=add_line_numbers,
        )
        if not chunks:
            return AuditStatus.SUCCESS, [], {"total_chunks": 0, "duration": 0.0}

        system_prompt = get_system_prompt(config=config_name)
        case_findings: list[PredictedFinding] = []
        chunk_telemetry: list[dict[str, Any]] = []

        # If no API client is connected, this is an offline preflight check
        if self.api_client is None:
            return (
                AuditStatus.SUCCESS,
                [],
                {
                    "preflight_only": True,
                    "total_chunks": len(chunks),
                    "tier_used": chunks[0].tier,
                    "token_estimates": [c.token_estimate for c in chunks],
                },
            )

        # Step 2: Iterate through chunks
        for chunk in chunks:
            chunk_start = time.time()
            retained_static_count = 0
            omitted_static_count = 0
            static_section = ""

            if config_name.upper() == "C":
                static_section, retained_static_count, omitted_static_count = format_static_findings_section(
                    findings=static_findings or [],
                    chunk=chunk,
                    token_budget=getattr(self.config, "static_token_budget", 2000),
                    token_counter=self.chunker.count_tokens,
                )
                user_prompt = build_config_c_user_prompt(chunk, static_section=static_section)
            else:
                user_prompt = build_user_prompt(chunk)

            # Safeguard: Assert zero answer leakage
            assert_zero_answer_leakage(user_prompt, forbidden_leakage_terms)

            from auditor.evaluation.unit_store import InferenceUnitRecord, compute_prompt_hash, compute_unit_id

            # Check inference unit store for cached completed chunk
            prompt_hash = compute_prompt_hash(system_prompt, user_prompt)
            unit_id = compute_unit_id(config_name, case_id, chunk.chunk_index)
            cached_unit = None
            if self.unit_store:
                cached_unit = self.unit_store.get(
                    unit_id=unit_id,
                    model_id=self.config.gateway_model_id,
                    prompt_hash=prompt_hash,
                    manifest_sha256=self.manifest_sha256,
                )

            is_reused = False
            if cached_unit is not None:
                response_text = cached_unit.raw_response
                p_tokens = cached_unit.prompt_tokens
                c_tokens = cached_unit.completion_tokens
                is_reused = True
                chunk_duration = cached_unit.duration_seconds
                cost_usd = cached_unit.cost_usd
                rendered_prompt_tokens = p_tokens
                if self.budget_guard:
                    self.budget_guard.sync_persisted_unit_if_unreconciled(cached_unit)
                    self.budget_guard.record_reused(
                        unit_id=unit_id,
                        configuration=config_name,
                        case_id=case_id,
                        chunk_index=chunk.chunk_index,
                        run_id=self.run_id or "resume",
                    )
            else:
                # Budget guard check: Submit complete rendered prompt for exact counting & reserve completion budget
                if self.token_counter is not None and hasattr(self.token_counter, "count_tokens"):
                    rendered_prompt_tokens = self.token_counter.count_tokens(
                        user_content=user_prompt,
                        system_prompt=system_prompt,
                        thinking_type=self.config.thinking_type,
                        thinking_effort=self.config.thinking_effort,
                    )
                else:
                    rendered_prompt_tokens = chunk.token_estimate + 1000

                if self.cost_tracker.would_exceed_ceiling(
                    reserved_prompt_tokens=rendered_prompt_tokens,
                    reserved_completion_tokens=self.config.max_completion_tokens,
                ):
                    return (
                        AuditStatus.FAILED,
                        [],
                        {
                            "error": "Budget ceiling exceeded before chunk dispatch",
                            "failure_stage": "pre_dispatch",
                            "chunks_completed": len(chunk_telemetry),
                            "chunk_telemetry": chunk_telemetry,
                        },
                    )

                ticket = None
                if self.budget_guard:
                    ticket = self.budget_guard.reserve(
                        reserved_prompt_tokens=rendered_prompt_tokens,
                        max_completion_tokens=self.config.max_completion_tokens,
                        unit_id=unit_id,
                        configuration=config_name,
                        case_id=case_id,
                        chunk_index=chunk.chunk_index,
                        run_id=self.run_id or "run",
                        allow_retry_uncertain=self.allow_retry_uncertain,
                        unit_store=self.unit_store,
                        allow_retry_lost_response=self.allow_retry_lost_response,
                    )
                    self.budget_guard.mark_dispatch_started(ticket)

                # Dispatch API call
                try:
                    response_text, p_tokens, c_tokens = self.api_client.generate(
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        max_tokens=self.config.max_completion_tokens,
                        model_id=self.config.gateway_model_id,
                        thinking_type=self.config.thinking_type,
                        thinking_effort=self.config.thinking_effort,
                    )
                except Exception as e:
                    if self.budget_guard and ticket:
                        p_err = getattr(e, "p_tokens", 0)
                        c_err = getattr(e, "c_tokens", 0)
                        if p_err or c_err:
                            self.budget_guard.reconcile_truncated(
                                ticket=ticket,
                                prompt_tokens=p_err,
                                completion_tokens=c_err,
                            )
                        else:
                            # Ambiguous post-dispatch failure (timeout, network drop)
                            self.budget_guard.record_outcome_unknown(
                                ticket=ticket,
                                error_message=str(e),
                            )
                    return (
                        AuditStatus.FAILED,
                        [],
                        {
                            "error": f"API call failed on chunk {chunk.chunk_index}: {str(e)}",
                            "failure_stage": "post_dispatch",
                            "failed_chunk": chunk.chunk_index,
                            "total_chunks": len(chunks),
                            "chunks_completed": len(chunk_telemetry),
                            "chunk_telemetry": chunk_telemetry,
                        },
                    )

                chunk_duration = time.time() - chunk_start
                unit_cost = (p_tokens / 1e6) * self.config.cost_per_input_million + (c_tokens / 1e6) * self.config.cost_per_output_million
                cost_usd = round(unit_cost, 6)

                # Safe persistence ordering: save unit to unit store FIRST before ledger reconciliation
                if self.unit_store:
                    self.unit_store.save(
                        InferenceUnitRecord(
                            unit_id=unit_id,
                            run_id=self.run_id or "run",
                            configuration=config_name,
                            case_id=case_id,
                            chunk_index=chunk.chunk_index,
                            model_id=self.config.gateway_model_id,
                            manifest_sha256=self.manifest_sha256 or "",
                            prompt_hash=prompt_hash,
                            status="success",
                            is_complete=True,
                            raw_response=response_text,
                            prompt_tokens=p_tokens,
                            completion_tokens=c_tokens,
                            cost_usd=cost_usd,
                            duration_seconds=round(chunk_duration, 3),
                            completed_at=datetime.datetime.now(datetime.UTC).isoformat(),
                        )
                    )

                if self.budget_guard and ticket:
                    self.budget_guard.reconcile_success(
                        ticket=ticket,
                        actual_prompt_tokens=p_tokens,
                        actual_completion_tokens=c_tokens,
                    )

            # Track cost in local tracker
            cost_rec = self.cost_tracker.record_usage(
                case_id=case_id,
                chunk_index=chunk.chunk_index,
                prompt_tokens=p_tokens,
                completion_tokens=c_tokens,
                duration_seconds=chunk_duration,
                model_id=self.config.model_id,
            )

            chunk_telemetry.append(
                {
                    "chunk_index": chunk.chunk_index,
                    "tokens": {"prompt": p_tokens, "completion": c_tokens},
                    "rendered_prompt_tokens": rendered_prompt_tokens,
                    "token_count_method": getattr(
                        self.token_counter, "method", "api_gateway" if self.token_counter else "heuristic_fallback"
                    ),
                    "is_heuristic": getattr(self.token_counter, "is_heuristic", self.token_counter is None),
                    "cost_usd": cost_usd if is_reused else cost_rec.cost_usd,
                    "duration_seconds": round(chunk_duration, 3),
                    "raw_response": response_text,
                    "static_findings_retained": retained_static_count,
                    "static_findings_omitted": omitted_static_count,
                    "is_reused": is_reused,
                }
            )

            # Parse and validate response
            try:
                effective_total_lines = (
                    max(chunk.total_lines, total_file_lines_override)
                    if total_file_lines_override is not None
                    else chunk.total_lines
                )
                chunk_findings = self.parser.parse_response(
                    raw_text=response_text,
                    expected_file_path=file_path,
                    total_file_lines=effective_total_lines,
                    chunk_start_line=chunk.start_line,
                    chunk_end_line=chunk.end_line,
                    file_line_bounds=file_line_bounds,
                )
                case_findings.extend(chunk_findings)
            except Exception as e:
                # Parsing failed on this chunk: enforce partial-run discard
                return (
                    AuditStatus.FAILED,
                    [],
                    {
                        "error": f"Output parsing failed on chunk {chunk.chunk_index}: {str(e)}",
                        "failure_stage": "post_dispatch",
                        "failed_chunk": chunk.chunk_index,
                        "chunks_completed": len(chunk_telemetry),
                        "chunk_telemetry": chunk_telemetry,
                    },
                )

        # Step 3: Deterministic deduplication across chunks (INV-07)
        final_findings = deduplicate_findings(case_findings)
        total_duration = time.time() - start_time

        telemetry = {
            "total_chunks": len(chunks),
            "tier_used": chunks[0].tier,
            "raw_findings_count": len(case_findings),
            "deduplicated_findings_count": len(final_findings),
            "total_duration_seconds": round(total_duration, 3),
            "chunk_telemetry": chunk_telemetry,
        }

        return AuditStatus.SUCCESS, final_findings, telemetry
