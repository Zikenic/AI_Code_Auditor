"""Audit processor abstraction bridging webhook intake with dispatcher execution."""

from __future__ import annotations

import logging
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import replace
from pathlib import Path

from sqlalchemy.orm import Session

import auditor.llm.credentials as credentials_mod
from auditor.db.repository import AuditRepository
from auditor.feedback.reporter import GitHubPRFeedbackReporter, IFeedbackReporter
from auditor.llm.adapter import (
    AstWorkspaceContextRetriever,
    ConfigBLlmReviewEngineAdapter,
    ConfigCLlmReviewEngineAdapter,
    ConfigDLlmReviewEngineAdapter,
)
from auditor.llm.anthropic_client import AnthropicApiClient
from auditor.llm.config import DEFAULT_CONFIG_B_PARAMS, DEFAULT_CONFIG_C_PARAMS
from auditor.llm.engine import ConfigBAuditEngine
from auditor.llm.guardrails import (
    DEFAULT_PER_AUDIT_BUDGET_USD,
    SharedBudgetTracker,
    apply_input_guardrails,
)
from auditor.models.config import AuditConfiguration
from auditor.models.request import AuditRequest
from auditor.models.result import AuditRunResult, AuditStatus
from auditor.orchestration.dispatcher import ConfigurationDispatcher
from auditor.orchestration.git_provider import (
    GitWorkspaceProvider,
    PrecomputedDiffProvider,
    _sanitize_error_text,
)
from auditor.orchestration.interfaces import IDiffProvider, UnimplementedDiffProvider
from auditor.static_analysis.engine import StaticAnalysisEngine

logger = logging.getLogger(__name__)


class LlmConfigurationError(RuntimeError):
    """Raised when Config B/C/D is requested without valid LLM gateway credentials."""


def _collect_workspace_diff_and_files(
    workspace: Path,
    head_commit: str,
    base_commit: str | None,
) -> tuple[str, list[str]]:
    """Compute unified diff and changed files via git, or fall back to workspace Python files."""
    if base_commit and (workspace / ".git").exists():
        # Prefer three-dot merge-base diff for PRs; fall back to two-dot on shallow clones.
        for diff_range in (f"{base_commit}...{head_commit}", f"{base_commit}..{head_commit}"):
            names_proc = subprocess.run(
                ["git", "-C", str(workspace), "-c", "core.quotepath=false", "diff", "--name-only", diff_range],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            patch_proc = subprocess.run(
                ["git", "-C", str(workspace), "diff", diff_range],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if names_proc.returncode == 0:
                files = [line.strip().replace("\\", "/") for line in names_proc.stdout.splitlines() if line.strip()]
                return patch_proc.stdout, files

    py_files = [
        str(p.relative_to(workspace)).replace("\\", "/")
        for p in sorted(workspace.rglob("*.py"))
        if not any(part in p.parts for part in (".venv", "venv", ".git", "__pycache__"))
    ]
    diff_parts: list[str] = []
    for rel in py_files[:20]:
        content = (workspace / rel).read_text(encoding="utf-8", errors="replace")
        diff_parts.append(f"--- /dev/null\n+++ b/{rel}\n{content}")
    return "\n".join(diff_parts), py_files


def build_production_dispatcher(
    config: AuditConfiguration,
    diff_provider: IDiffProvider,
    head_commit: str,
    changed_files: list[str],
    env_path: Path | None = None,
    budget_tracker: SharedBudgetTracker | None = None,
    audit_id: str = "unknown",
) -> ConfigurationDispatcher:
    """Compose a real ConfigurationDispatcher for Config A/B/C/D without side effects at import/init time."""
    static_engine = StaticAnalysisEngine()
    if config == AuditConfiguration.A:
        return ConfigurationDispatcher(diff_provider=diff_provider, static_engine=static_engine)

    try:
        creds = credentials_mod.load_gateway_credentials(env_path=env_path)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise LlmConfigurationError(
            f"LLM configuration error for Config {config.value}: {exc}. "
            "Configure OPENAI_API_KEY and OPENAI_BASE_URL (or ANTHROPIC_API_KEY and AUDITOR_LLM_BASE_URL)."
        ) from exc

    client = AnthropicApiClient(credentials=creds)
    primary_file = next((f for f in changed_files if f.endswith(".py")), changed_files[0] if changed_files else "target.py")
    effective_budget = budget_tracker or SharedBudgetTracker(per_audit_limit_usd=DEFAULT_PER_AUDIT_BUDGET_USD)

    if config == AuditConfiguration.B:
        cfg_b = replace(DEFAULT_CONFIG_B_PARAMS, model_id=creds.model_id, gateway_model_id=creds.model_id)
        llm_engine = ConfigBLlmReviewEngineAdapter(
            engine=ConfigBAuditEngine(api_client=client, config=cfg_b),
            target_file_path=primary_file,
            budget_tracker=effective_budget,
            audit_id=audit_id,
        )
        return ConfigurationDispatcher(
            diff_provider=diff_provider,
            static_engine=static_engine,
            llm_engine=llm_engine,
        )

    if config == AuditConfiguration.C:
        cfg_c = replace(DEFAULT_CONFIG_C_PARAMS, model_id=creds.model_id, gateway_model_id=creds.model_id)
        llm_engine = ConfigCLlmReviewEngineAdapter(
            api_client=client,
            config=cfg_c,
            budget_tracker=effective_budget,
            audit_id=audit_id,
        )
        return ConfigurationDispatcher(
            diff_provider=diff_provider,
            static_engine=static_engine,
            llm_engine=llm_engine,
        )

    if config == AuditConfiguration.D:
        llm_engine = ConfigDLlmReviewEngineAdapter(
            api_client=client,
            target_file_path=primary_file,
            model_id=creds.model_id,
            budget_tracker=effective_budget,
            audit_id=audit_id,
        )
        context_retriever = AstWorkspaceContextRetriever(commit_hash=head_commit)
        return ConfigurationDispatcher(
            diff_provider=diff_provider,
            static_engine=static_engine,
            llm_engine=llm_engine,
            context_retriever=context_retriever,
        )

    raise ValueError(f"Unsupported audit configuration: {config}")


class IAuditProcessor(ABC):
    """Abstract processing interface for executing enqueued audits."""

    @abstractmethod
    def process_audit(
        self,
        audit_id: str,
        session: Session,
        claim_token: str | None = None,
        worker_id: str | None = None,
    ) -> None:
        """Execute audit processing for the designated audit record."""
        pass


class DispatcherAuditProcessor(IAuditProcessor):
    """Processes enqueued audits using Git workspace materialization and ConfigurationDispatcher.

    Acquires PR source and diff via GitWorkspaceProvider, dispatches analysis to
    ConfigurationDispatcher, and persists findings and final audit status.
    Guarantees isolation and resource cleanup on success and failure.

    Superseding & failure policy:
    - Checks ``is_audit_superseded`` both before dispatching analysis and before publishing
      PR feedback. Superseded audits abort early with status ``superseded`` and never post
      stale comments.
    - If a newer commit audit supersedes an older one and subsequently fails, stale results
      from the older commit are never published (their line numbers no longer match PR HEAD);
      instead, a concise failure notice is published for the newer commit.
    """

    def __init__(
        self,
        dispatcher: ConfigurationDispatcher | None = None,
        workspace_provider: GitWorkspaceProvider | None = None,
        feedback_reporter: IFeedbackReporter | None = None,
        env_path: Path | None = None,
        budget_tracker: SharedBudgetTracker | None = None,
    ):
        self._use_production_factory = dispatcher is None
        self.dispatcher = dispatcher or ConfigurationDispatcher()
        self.workspace_provider = workspace_provider or GitWorkspaceProvider()
        self.feedback_reporter = feedback_reporter or GitHubPRFeedbackReporter()
        self.env_path = env_path
        self.budget_tracker = budget_tracker

    def _dispatch_production(
        self,
        audit_req: AuditRequest,
        diff_content: str,
        changed_files: list[str],
        audit_id: str = "unknown",
        per_audit_budget_usd: float | None = None,
    ) -> AuditRunResult:
        """Build a real ConfigurationDispatcher per audit, apply input guardrails, and enforce budgets."""
        input_guardrail_report = {}
        effective_diff = diff_content
        effective_files = changed_files
        if audit_req.configuration != AuditConfiguration.A:
            effective_diff, effective_files, input_guardrail_report = apply_input_guardrails(
                diff_content=diff_content,
                changed_files=changed_files,
                workspace_path=audit_req.workspace_path,
            )

        diff_provider = PrecomputedDiffProvider(diff_content=effective_diff, changed_files=effective_files)
        budget = self.budget_tracker
        if budget is None and per_audit_budget_usd is not None:
            budget = SharedBudgetTracker(per_audit_limit_usd=per_audit_budget_usd)

        try:
            dispatcher = build_production_dispatcher(
                config=audit_req.configuration,
                diff_provider=diff_provider,
                head_commit=audit_req.head_commit,
                changed_files=effective_files,
                env_path=self.env_path,
                budget_tracker=budget,
                audit_id=audit_id,
            )
        except LlmConfigurationError as exc:
            return AuditRunResult(
                run_id=f"run-cfgerr-{audit_req.request_id[:12]}",
                request_id=audit_req.request_id,
                configuration=audit_req.configuration,
                status=AuditStatus.FAILED,
                findings=[],
                error_message=str(exc),
                provenance={"stage": "configuration_error", "error_code": "LLM_CONFIGURATION_ERROR"},
            )
        res = dispatcher.dispatch(audit_req)
        if input_guardrail_report:
            prov = dict(res.provenance or {})
            merged_gr = dict(input_guardrail_report)
            if isinstance(prov.get("guardrails"), dict):
                merged_gr.update(prov["guardrails"])
                existing_warnings = list(input_guardrail_report.get("warnings") or [])
                if merged_gr.get("rejected_count"):
                    existing_warnings.append(
                        f"Guardrails rejected {merged_gr['rejected_count']} invalid/unattributed finding(s)."
                    )
                merged_gr["warnings"] = existing_warnings
            prov["guardrails"] = merged_gr
            res = res.model_copy(update={"provenance": prov})
        return res

    def process_audit(
        self,
        audit_id: str,
        session: Session,
        claim_token: str | None = None,
        worker_id: str | None = None,
    ) -> None:
        start_time = time.monotonic()
        repo = AuditRepository(session)
        audit = repo.get_audit(audit_id)
        if not audit:
            logger.error("Audit not found for processing: %s", audit_id)
            return

        # 1. Abort early if already superseded by a newer PR commit
        if repo.is_audit_superseded(audit_id):
            logger.info("Aborting superseded audit %s before dispatch", audit_id)
            repo.update_audit_status(
                audit_id=audit_id,
                status="superseded",
                provenance={"aborted_reason": "superseded_before_dispatch"},
                claim_token=claim_token,
                worker_id=worker_id,
            )
            session.commit()
            return

        # 2. Transition status to running if not already claimed
        if audit.status != "running":
            upd = repo.update_audit_status(audit_id, status="running", claim_token=claim_token, worker_id=worker_id)
            if not upd:
                logger.warning("Fencing violation transitioning %s to running by worker %s", audit_id, worker_id)
                return
            session.commit()

        try:
            # 2. Map DB record to domain AuditRequest configuration
            try:
                cfg = AuditConfiguration(audit.configuration)
            except ValueError:
                cfg = AuditConfiguration.A

            # Check if an existing/pre-allocated workspace path was provided
            existing_ws = audit.provenance.get("workspace_path") if audit.provenance else None

            repo_max_cost = None
            if audit.repository and isinstance(audit.repository.config, dict):
                raw_max = audit.repository.config.get("max_api_cost_usd")
                if raw_max is not None:
                    try:
                        repo_max_cost = float(raw_max)
                    except (TypeError, ValueError):
                        repo_max_cost = None

            if existing_ws and Path(existing_ws).is_dir():
                audit_req = AuditRequest(
                    request_id=audit.request_id,
                    repository_id=audit.repository.full_name if audit.repository else "unknown",
                    pr_number=audit.pr_number,
                    head_commit=audit.head_commit,
                    base_commit=audit.base_commit,
                    configuration=cfg,
                    workspace_path=str(existing_ws),
                )
                if self._use_production_factory:
                    diff_content, changed_files = _collect_workspace_diff_and_files(
                        Path(existing_ws),
                        audit.head_commit,
                        audit.base_commit,
                    )
                    result = self._dispatch_production(
                        audit_req,
                        diff_content,
                        changed_files,
                        audit_id=audit_id,
                        per_audit_budget_usd=repo_max_cost,
                    )
                else:
                    result = self.dispatcher.dispatch(audit_req)
            else:
                # 3. Materialize isolated PR workspace and extract diff
                repo_target = (
                    audit.repository.html_url
                    or (audit.repository.full_name if audit.repository else None)
                )
                if not repo_target:
                    raise ValueError(f"Audit record {audit_id} has no repository coordinates.")

                with self.workspace_provider.materialize(
                    repository_id=repo_target,
                    head_commit=audit.head_commit,
                    base_commit=audit.base_commit,
                    pr_number=audit.pr_number,
                ) as ws:
                    audit_req = AuditRequest(
                        request_id=audit.request_id,
                        repository_id=audit.repository.full_name if audit.repository else "unknown",
                        pr_number=audit.pr_number,
                        head_commit=audit.head_commit,
                        base_commit=audit.base_commit,
                        configuration=cfg,
                        workspace_path=str(ws.workspace_path),
                    )

                    if self._use_production_factory:
                        result = self._dispatch_production(
                            audit_req,
                            ws.diff_content,
                            ws.changed_files,
                            audit_id=audit_id,
                            per_audit_budget_usd=repo_max_cost,
                        )
                    else:
                        # Provide precomputed diff to dispatcher if none is explicitly configured
                        original_diff_provider = self.dispatcher.diff_provider
                        if isinstance(original_diff_provider, UnimplementedDiffProvider):
                            self.dispatcher.diff_provider = PrecomputedDiffProvider(
                                ws.diff_content, ws.changed_files
                            )

                        try:
                            result = self.dispatcher.dispatch(audit_req)
                        finally:
                            self.dispatcher.diff_provider = original_diff_provider

            # 4. Map and persist result
            status_map = {
                AuditStatus.SUCCESS: "completed",
                AuditStatus.PARTIAL: "partial",
                AuditStatus.FAILED: "failed",
            }
            final_status = status_map.get(result.status, "failed")
            duration = round(time.monotonic() - start_time, 3)

            provenance = dict(audit.provenance or {})
            if result.provenance:
                provenance.update(result.provenance)
            provenance["analyzed_head_commit"] = audit.head_commit
            provenance["analyzed_base_commit"] = audit.base_commit

            # 4. Atomically persist findings and status with claim fencing
            if result.findings:
                persisted = repo.persist_findings(
                    audit_id,
                    result.findings,
                    claim_token=claim_token,
                    worker_id=worker_id,
                )
                if not persisted and result.findings:
                    logger.warning(
                        "Fencing rejection: Persist findings aborted for audit %s by worker %s (lost claim)",
                        audit_id,
                        worker_id,
                    )
                    session.rollback()
                    return

            upd = repo.update_audit_status(
                audit_id=audit_id,
                status=final_status,
                duration_seconds=duration,
                error_message=result.error_message,
                provenance=provenance,
                claim_token=claim_token,
                worker_id=worker_id,
            )
            if not upd:
                logger.warning(
                    "Fencing rejection: Status update aborted for audit %s by worker %s (lost claim)",
                    audit_id,
                    worker_id,
                )
                session.rollback()
                return

            session.commit()

            # Refresh parent batch rollup if this audit belongs to a batch
            if audit.batch_id:
                try:
                    repo.update_batch_rollup(audit.batch_id)
                    session.commit()
                except Exception as roll_err:
                    logger.warning("Failed to update batch rollup for %s: %s", audit.batch_id, roll_err)
                    session.rollback()

            # 5. Publish PR feedback summary comment if enabled and not superseded by a newer commit
            publish_allowed = bool(provenance.get("publish_github_comments", True))
            if repo.is_audit_superseded(audit_id):
                logger.info("Skipping PR feedback publication for superseded audit %s", audit_id)
                refreshed = repo.get_audit(audit_id)
                if refreshed is not None:
                    prov = dict(refreshed.provenance or {})
                    prov["feedback_suppressed_reason"] = "superseded_by_newer_commit"
                    refreshed.provenance = prov
                    session.commit()
            elif not publish_allowed:
                logger.info("Skipping automatic PR feedback publication for audit %s (disabled for batch/manual run)", audit_id)
                repo.record_feedback_result(audit_id, feedback_status="disabled")
                session.commit()
            elif self.feedback_reporter:
                try:
                    self.feedback_reporter.publish_audit_feedback(audit_id, session)
                except Exception as fb_err:
                    logger.warning("Feedback publication error for audit %s: %s", audit_id, fb_err)

        except Exception as e:
            duration = round(time.monotonic() - start_time, 3)
            logger.exception("Audit background execution failed for %s: %s", audit_id, str(e))
            sanitized_err = _sanitize_error_text(str(e))
            if "Diff acquisition failed" not in sanitized_err:
                error_message = f"Diff acquisition failed: {sanitized_err}"
            else:
                error_message = sanitized_err

            repo.update_audit_status(
                audit_id=audit_id,
                status="failed",
                duration_seconds=duration,
                error_message=error_message,
                claim_token=claim_token,
                worker_id=worker_id,
            )
            session.commit()

            if audit.batch_id:
                try:
                    repo.update_batch_rollup(audit.batch_id)
                    session.commit()
                except Exception:
                    session.rollback()

            publish_allowed = bool((audit.provenance or {}).get("publish_github_comments", True))
            if self.feedback_reporter and publish_allowed and not repo.is_audit_superseded(audit_id):
                try:
                    self.feedback_reporter.publish_audit_feedback(audit_id, session)
                except Exception as fb_err:
                    logger.warning("Failure-notice publication error for audit %s: %s", audit_id, fb_err)
