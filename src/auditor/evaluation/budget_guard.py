"""Project-wide budget guard, request lifecycle accounting, and persistent expenditure ledger.

Strictly enforces:
- Project-level ledger location across all benchmark runs and output directories.
- Request lifecycle: RESERVED -> DISPATCH_STARTED -> RECONCILED / OUTCOME_UNKNOWN / FAILED_BEFORE_DISPATCH.
- Retention of uncertain expenditure for ambiguous post-dispatch failures (timeouts, network drops).
- Cross-process file locking for concurrency safety.
- Conservative historical baseline balance ($5.75 USD) initialized idempotently.
- Hard safety threshold ($95.00 USD) and user budget ceiling ($100.00 USD).
"""

from __future__ import annotations

import datetime
import json
import logging
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROJECT_LEDGER_PATH = REPO_ROOT / "data" / "results" / ".benchmark_budget_ledger.json"


class BudgetCeilingExceededError(RuntimeError):
    """Raised when an impending inference would exceed the budget safety threshold."""

    pass


class BudgetLedgerCorruptionError(RuntimeError):
    """Raised when an existing ledger file is corrupted, malformed, or has invalid schema."""

    pass


class UnresolvedAmbiguousInferenceError(RuntimeError):
    """Raised when an inference unit with an unresolved ambiguous outcome (OUTCOME_UNKNOWN) is dispatched without authorization."""

    pass


class ResponseLostAfterReconciliationError(RuntimeError):
    """Raised when an inference unit was previously reconciled in the budget ledger but its response was lost before unit store persistence."""

    pass


class RequestState(StrEnum):
    RESERVED = "RESERVED"
    DISPATCH_STARTED = "DISPATCH_STARTED"
    RECONCILED = "RECONCILED"
    FAILED_BEFORE_DISPATCH = "FAILED_BEFORE_DISPATCH"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    RESPONSE_LOST_AFTER_RECONCILIATION = "RESPONSE_LOST_AFTER_RECONCILIATION"


@dataclass
class ReservationTicket:
    """Opaque ticket representing an active budget reservation for an inference unit."""

    ticket_id: str
    unit_id: str
    run_id: str
    configuration: str
    case_id: str
    chunk_index: int | None
    reserved_amount_usd: float
    reserved_prompt_tokens: int
    reserved_completion_tokens: int
    state: RequestState = RequestState.RESERVED
    attempt_index: int = 1


@dataclass
class BudgetLedgerRecord:
    timestamp: str
    run_id: str
    unit_id: str
    ticket_id: str | None
    configuration: str
    case_id: str
    chunk_index: int | None
    state: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    reserved_cost_usd: float
    uncertain_cost_usd: float
    cumulative_reconciled_usd: float
    cumulative_effective_usd: float
    is_reused: bool
    error_message: str | None = None
    attempt_index: int = 1
    resolution_note: str | None = None


class FileLock:
    """Cross-platform advisory file lock using standard library msvcrt / fcntl."""

    def __init__(self, lock_path: Path, timeout: float = 10.0):
        self.lock_path = Path(lock_path)
        self.timeout = timeout
        self.fd: Any = None

    def __enter__(self) -> FileLock:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        start = time.time()
        while True:
            try:
                self.fd = open(self.lock_path, "a+b")
                if sys.platform == "win32":
                    import msvcrt

                    msvcrt.locking(self.fd.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except (OSError, BlockingIOError) as err:
                if self.fd:
                    try:
                        self.fd.close()
                    except Exception:
                        pass
                    self.fd = None
                if time.time() - start >= self.timeout:
                    raise TimeoutError(f"Could not acquire lock on {self.lock_path} within {self.timeout}s") from err
                time.sleep(0.05)

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self.fd:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    self.fd.seek(0)
                    msvcrt.locking(self.fd.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self.fd, fcntl.LOCK_UN)
            except Exception:
                pass
            finally:
                try:
                    self.fd.close()
                except Exception:
                    pass
                self.fd = None


class BenchmarkBudgetGuard:
    """Rigorous project-wide budget ceiling guard and persistent expenditure ledger.

    DISCLAIMER: This guard tracks estimated token-based expenditure calculated from
    observed request/response token usage and configured token pricing. It is an
    application-level protective mechanism and does NOT represent real-time billing
    from the upstream API provider or payment gateway.
    """

    def __init__(
        self,
        authorized_ceiling_usd: float = 100.00,
        hard_stop_threshold_usd: float = 95.00,
        baseline_historical_spend_usd: float = 5.75,
        prior_historical_spend_usd: float | None = None,
        cost_per_input_million: float = 3.00,
        cost_per_output_million: float = 15.00,
        ledger_path: Path | None = None,
    ):
        self.authorized_ceiling_usd = float(authorized_ceiling_usd)
        self.hard_stop_threshold_usd = float(hard_stop_threshold_usd)
        if prior_historical_spend_usd is not None:
            self.baseline_historical_spend_usd = float(prior_historical_spend_usd)
        else:
            self.baseline_historical_spend_usd = float(baseline_historical_spend_usd)
        self.prior_historical_spend_usd = self.baseline_historical_spend_usd
        self.cost_per_input_million = float(cost_per_input_million)
        self.cost_per_output_million = float(cost_per_output_million)

        self.ledger_path = Path(ledger_path) if ledger_path else DEFAULT_PROJECT_LEDGER_PATH
        self.lock_path = self.ledger_path.parent / f"{self.ledger_path.name}.lock"

        self.active_tickets: dict[str, ReservationTicket] = {}
        self.records: list[BudgetLedgerRecord] = []

        self.total_reconciled_usd: float = 0.0
        self.total_uncertain_usd: float = 0.0
        self.active_reservations_usd: float = 0.0
        self.current_run_actual_spend_usd: float = 0.0

        self._initialize_or_load_ledger()

    def calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """Calculate USD cost for given prompt and completion tokens."""
        in_cost = (prompt_tokens / 1_000_000.0) * self.cost_per_input_million
        out_cost = (completion_tokens / 1_000_000.0) * self.cost_per_output_million
        return round(in_cost + out_cost, 6)

    def cumulative_reconciled_cost(self) -> float:
        """Return total reconciled expenditure: baseline historical + recorded reconciled."""
        return round(self.baseline_historical_spend_usd + self.total_reconciled_usd, 6)

    def cumulative_effective_cost(self) -> float:
        """Return total effective expenditure: baseline + reconciled + uncertain + active reservations."""
        return round(
            self.baseline_historical_spend_usd
            + self.total_reconciled_usd
            + self.total_uncertain_usd
            + self.active_reservations_usd,
            6,
        )

    def current_cumulative_cost(self) -> float:
        """Alias for cumulative_effective_cost() for backwards compatibility."""
        return self.cumulative_effective_cost()

    def has_uncertain_expenditure(self) -> bool:
        """Check whether any ambiguous post-dispatch requests are currently outstanding."""
        return self.total_uncertain_usd > 0.0

    def _has_unresolved_uncertain_outcome_locked(self, unit_id: str) -> bool:
        """Internal helper to check unresolved uncertain outcomes while lock is held."""
        uncertain_recs = [
            r for r in self.records
            if r.unit_id == unit_id and r.state == RequestState.OUTCOME_UNKNOWN.value
        ]
        if not uncertain_recs:
            return False

        resolved_recs = [
            r for r in self.records
            if r.unit_id == unit_id and r.state in (
                RequestState.RECONCILED.value,
                "RELEASED_AFTER_INVESTIGATION",
            )
        ]
        return len(resolved_recs) < len(uncertain_recs)

    def _has_orphaned_dispatch_started_locked(self, unit_id: str) -> bool:
        """Internal helper to check for orphaned DISPATCH_STARTED records with no subsequent terminal outcome.

        Identifies inference attempts that recorded DISPATCH_STARTED but experienced an abrupt process termination
        or crash before recording a terminal outcome (RECONCILED, FAILED_BEFORE_DISPATCH, OUTCOME_UNKNOWN,
        or RELEASED_AFTER_INVESTIGATION) for that ticket/attempt.

        Safety invariant: A subsequent RECONCILED record for this unit prevents previous attempts from being
        treated as unresolved.
        """
        terminal_states = {
            RequestState.RECONCILED.value,
            RequestState.FAILED_BEFORE_DISPATCH.value,
            RequestState.OUTCOME_UNKNOWN.value,
            "RELEASED_AFTER_INVESTIGATION",
        }

        for idx, r in enumerate(self.records):
            if r.unit_id == unit_id and r.state == RequestState.DISPATCH_STARTED.value:
                # Check if this specific ticket/attempt ever reached a terminal outcome
                ticket_terminal = any(
                    other.unit_id == unit_id
                    and other.state in terminal_states
                    and (
                        (other.ticket_id and r.ticket_id and other.ticket_id == r.ticket_id)
                        or (other.attempt_index is not None and r.attempt_index is not None and other.attempt_index == r.attempt_index)
                    )
                    for other in self.records
                )
                if not ticket_terminal:
                    # Check if any subsequent record for this unit is RECONCILED (e.g. later successful attempt)
                    subsequent_reconciled = any(
                        other.unit_id == unit_id and other.state == RequestState.RECONCILED.value
                        for other in self.records[idx + 1 :]
                    )
                    if not subsequent_reconciled:
                        return True

        return False

    def _get_recovered_lost_responses_locked(
        self,
        unit_store: Any | None,
        expected_model: str | None = None,
        expected_manifest_sha256: str | None = None,
    ) -> list[str]:
        """Internal helper for get_recovered_lost_responses while lock is held."""
        lost_units = {
            r.unit_id for r in self.records
            if r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
        }
        if not lost_units or unit_store is None:
            return []

        recovered: list[str] = []
        for uid in sorted(lost_units):
            # 1. Check ledger for subsequent RECONCILED record
            recs_for_unit = [r for r in self.records if r.unit_id == uid]
            lost_indices = [
                i for i, r in enumerate(recs_for_unit)
                if r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
            ]
            last_lost_idx = lost_indices[-1]
            has_subsequent_reconciled = any(
                r.state == RequestState.RECONCILED.value
                for r in recs_for_unit[last_lost_idx + 1 :]
            )
            if not has_subsequent_reconciled:
                continue

            # 2. Check artifact existence in unit store
            has_unit_fn = getattr(unit_store, "has_completed_unit", None)
            if callable(has_unit_fn) and not has_unit_fn(uid):
                continue

            # 3. Retrieve unit record to inspect prompt hash and model
            list_units_fn = getattr(unit_store, "list_units", None)
            if not callable(list_units_fn):
                continue
            matching_units = [u for u in list_units_fn() if getattr(u, "unit_id", None) == uid]
            if not matching_units:
                continue
            persisted_rec = matching_units[-1]

            # 4. Strict verification via unit_store.get() API
            get_fn = getattr(unit_store, "get", None)
            if not callable(get_fn):
                continue

            target_model = expected_model or getattr(persisted_rec, "model_id", "")
            verified_rec = get_fn(
                unit_id=uid,
                model_id=target_model,
                prompt_hash=getattr(persisted_rec, "prompt_hash", ""),
                manifest_sha256=expected_manifest_sha256,
            )
            if verified_rec is not None and getattr(verified_rec, "is_complete", False):
                recovered.append(uid)

        return recovered

    def get_recovered_lost_responses(
        self,
        unit_store: Any | None,
        expected_model: str | None = None,
        expected_manifest_sha256: str | None = None,
    ) -> list[str]:
        """Identify inference units with historical response-loss markers that have been verified recovered.

        A unit is classified as recovered if and only if:
        1. It has a historical RESPONSE_LOST_AFTER_RECONCILIATION record in the ledger.
        2. A subsequent attempt reached RECONCILED in the budget ledger.
        3. A valid, complete artifact exists in InferenceUnitStore.
        4. The artifact passes model_id, prompt_hash, and manifest_sha256 verification via unit_store.get().
        """
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            return self._get_recovered_lost_responses_locked(
                unit_store=unit_store,
                expected_model=expected_model,
                expected_manifest_sha256=expected_manifest_sha256,
            )

    def _get_unresolved_lost_responses_locked(
        self,
        unit_store: Any | None,
        expected_model: str | None = None,
        expected_manifest_sha256: str | None = None,
    ) -> list[str]:
        """Internal helper for get_unresolved_lost_responses while lock is held."""
        all_lost = {
            r.unit_id for r in self.records
            if r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
        }
        if not all_lost:
            return []
        recovered = set(self._get_recovered_lost_responses_locked(
            unit_store=unit_store,
            expected_model=expected_model,
            expected_manifest_sha256=expected_manifest_sha256,
        ))
        return sorted(list(all_lost - recovered))

    def get_unresolved_lost_responses(
        self,
        unit_store: Any | None,
        expected_model: str | None = None,
        expected_manifest_sha256: str | None = None,
    ) -> list[str]:
        """Return unit IDs with historical response loss that have NOT been successfully recovered."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            return self._get_unresolved_lost_responses_locked(
                unit_store=unit_store,
                expected_model=expected_model,
                expected_manifest_sha256=expected_manifest_sha256,
            )

    def administratively_resolve_stale_dispatch_started(
        self,
        ticket_id: str,
        reason: str = "Administratively transitioned orphaned DISPATCH_STARTED to OUTCOME_UNKNOWN; external billing status uncertain.",
        resolution_note: str = "Preserves financial exposure in uncertain expenditure while subsequent attempt reconciled.",
        run_id: str = "administrative_resolution",
    ) -> bool:
        """Atomically and idempotently resolve an orphaned DISPATCH_STARTED reservation into OUTCOME_UNKNOWN.

        Invariants:
        1. Preserves original RESERVED and DISPATCH_STARTED records immutably.
        2. Appends an audited OUTCOME_UNKNOWN record.
        3. Moves reserved amount from active_reservations_usd to total_uncertain_usd.
        4. Cumulative effective expenditure is strictly preserved (unchanged).
        5. Does not claim the request was billed or unbilled.
        6. Preserves any subsequent successful retry reconciliation.
        7. Returns True if resolved, or False if already settled (idempotent).
        """
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()

            ticket_recs = [r for r in self.records if r.ticket_id == ticket_id]
            if not ticket_recs:
                raise ValueError(f"Ticket '{ticket_id}' not found in budget ledger.")

            terminal_states = {
                RequestState.RECONCILED.value,
                RequestState.OUTCOME_UNKNOWN.value,
                RequestState.FAILED_BEFORE_DISPATCH.value,
                "RELEASED_AFTER_INVESTIGATION",
            }
            if any(r.state in terminal_states for r in ticket_recs):
                logger.info("Ticket %s already reached a terminal outcome; no administrative resolution required.", ticket_id)
                return False

            last_rec = ticket_recs[-1]
            if last_rec.state != RequestState.DISPATCH_STARTED.value:
                logger.warning(
                    "Ticket %s last state is %s (expected DISPATCH_STARTED); proceeding with conservative uncertain resolution.",
                    ticket_id,
                    last_rec.state,
                )

            reserved_amount = round(float(last_rec.reserved_cost_usd), 6)

            # Move from active reservations to uncertain expenditure
            self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - reserved_amount, 6))
            self.total_uncertain_usd = round(self.total_uncertain_usd + reserved_amount, 6)
            self.active_tickets.pop(ticket_id, None)

            resolution_record = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=run_id,
                unit_id=last_rec.unit_id,
                ticket_id=ticket_id,
                configuration=last_rec.configuration,
                case_id=last_rec.case_id,
                chunk_index=last_rec.chunk_index,
                state=RequestState.OUTCOME_UNKNOWN.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=reserved_amount,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                error_message=reason,
                attempt_index=last_rec.attempt_index,
                resolution_note=resolution_note,
            )
            self.records.append(resolution_record)
            self._save_ledger_locked()
            logger.info(
                "Administratively resolved orphaned ticket %s (%s): moved $%.6f USD from active reservations to uncertain expenditure.",
                ticket_id,
                last_rec.unit_id,
                reserved_amount,
            )
            return True

    def find_orphaned_dispatch_started_tickets(self) -> list[BudgetLedgerRecord]:
        """Find all tickets in DISPATCH_STARTED state with no subsequent terminal outcome for that ticket."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            terminal_states = {
                RequestState.RECONCILED.value,
                RequestState.OUTCOME_UNKNOWN.value,
                RequestState.FAILED_BEFORE_DISPATCH.value,
                "RELEASED_AFTER_INVESTIGATION",
            }
            settled_tickets = {
                r.ticket_id for r in self.records
                if r.ticket_id and r.state in terminal_states
            }
            orphaned = []
            seen_tickets = set()
            for r in self.records:
                if (
                    r.ticket_id
                    and r.state == RequestState.DISPATCH_STARTED.value
                    and r.ticket_id not in settled_tickets
                    and r.ticket_id not in seen_tickets
                ):
                    seen_tickets.add(r.ticket_id)
                    orphaned.append(r)
            return orphaned

    def _is_response_lost_after_reconciliation_locked(self, unit_id: str, unit_store: Any | None) -> bool:
        """Internal helper checking if a reconciled unit is missing from unit store."""
        if unit_store is None:
            return False
        reconciled_recs = [
            r for r in self.records
            if r.unit_id == unit_id and r.state == RequestState.RECONCILED.value
        ]
        if not reconciled_recs:
            return False
        has_unit = getattr(unit_store, "has_completed_unit", None)
        if callable(has_unit):
            return not has_unit(unit_id)
        return False

    def is_response_lost_after_reconciliation(self, unit_id: str, unit_store: Any | None) -> bool:
        """Check whether unit_id was reconciled in a previous attempt but is missing from unit store."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            return self._is_response_lost_after_reconciliation_locked(unit_id, unit_store)

    def has_unresolved_uncertain_outcome(self, unit_id: str) -> bool:
        """Check whether unit_id has an outstanding ambiguous outcome awaiting reconciliation."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            return self._has_unresolved_uncertain_outcome_locked(unit_id)

    def has_orphaned_dispatch_started(self, unit_id: str) -> bool:
        """Check whether unit_id has an outstanding DISPATCH_STARTED record without terminal outcome."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            return self._has_orphaned_dispatch_started_locked(unit_id)

    def reserve(
        self,
        reserved_prompt_tokens: int,
        max_completion_tokens: int,
        unit_id: str,
        configuration: str,
        case_id: str,
        chunk_index: int | None,
        run_id: str,
        allow_retry_uncertain: bool = False,
        attempt_index: int | None = None,
        unit_store: Any | None = None,
        allow_retry_lost_response: bool = False,
    ) -> ReservationTicket:
        """Reserve budget before starting dispatch workflow.

        Acquires cross-process lock, verifies safety threshold, updates active reservations,
        persists reservation record to the authoritative project ledger, and returns a ticket.
        """
        projected_unit_cost = self.calculate_cost(reserved_prompt_tokens, max_completion_tokens)

        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()

            # Prevent blind automatic re-dispatch of an unresolved ambiguous outcome
            if not allow_retry_uncertain:
                if self._has_unresolved_uncertain_outcome_locked(unit_id):
                    msg = (
                        f"Inference unit '{unit_id}' has an unresolved ambiguous outcome (OUTCOME_UNKNOWN) "
                        f"recorded in the budget ledger. It cannot be automatically re-dispatched while its "
                        f"previous outcome remains unknown. Explicit reconciliation or authorized retry "
                        f"(allow_retry_uncertain=True) is required."
                    )
                    logger.error(msg)
                    raise UnresolvedAmbiguousInferenceError(msg)

                if self._has_orphaned_dispatch_started_locked(unit_id):
                    msg = (
                        f"Inference unit '{unit_id}' has an orphaned DISPATCH_STARTED record with no subsequent "
                        f"terminal outcome recorded in the budget ledger. It cannot be automatically re-dispatched "
                        f"while its previous execution status remains unresolved. Explicit reconciliation or authorized "
                        f"retry (allow_retry_uncertain=True) is required."
                    )
                    logger.error(msg)
                    raise UnresolvedAmbiguousInferenceError(msg)

            # Prevent blind automatic re-dispatch if unit was reconciled in prior attempt but missing from unit store
            if not allow_retry_lost_response and self._is_response_lost_after_reconciliation_locked(unit_id, unit_store):
                already_marked = any(
                    r.unit_id == unit_id and r.state == RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value
                    for r in self.records
                )
                if not already_marked:
                    rec = BudgetLedgerRecord(
                        timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                        run_id=run_id,
                        unit_id=unit_id,
                        ticket_id=None,
                        configuration=configuration,
                        case_id=case_id,
                        chunk_index=chunk_index,
                        state=RequestState.RESPONSE_LOST_AFTER_RECONCILIATION.value,
                        prompt_tokens=0,
                        completion_tokens=0,
                        cost_usd=0.0,
                        reserved_cost_usd=0.0,
                        uncertain_cost_usd=0.0,
                        cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                        cumulative_effective_usd=self.cumulative_effective_cost(),
                        is_reused=False,
                        error_message="Response was reconciled in prior run but missing from unit store.",
                    )
                    self.records.append(rec)
                    self._save_ledger_locked()

                msg = (
                    f"Inference unit '{unit_id}' was reconciled in a prior execution, but its completed record "
                    f"is missing from InferenceUnitStore. Automatic re-dispatch is blocked to prevent duplicate "
                    f"paid inference without authorization. Explicit authorization (allow_retry_lost_response=True) "
                    f"is required to re-execute this unit as an authorized retry attempt."
                )
                logger.error(msg)
                raise ResponseLostAfterReconciliationError(msg)

            effective_total = self.cumulative_effective_cost() + projected_unit_cost
            if effective_total > self.hard_stop_threshold_usd:
                msg = (
                    f"Inference request blocked by budget guard: projected cumulative expenditure "
                    f"${effective_total:.4f} USD would exceed safety threshold ${self.hard_stop_threshold_usd:.2f} USD "
                    f"(baseline historical: ${self.baseline_historical_spend_usd:.2f}, "
                    f"project reconciled: ${self.total_reconciled_usd:.4f}, "
                    f"uncertain: ${self.total_uncertain_usd:.4f}, "
                    f"active reservations: ${self.active_reservations_usd:.4f}, "
                    f"projected request: ${projected_unit_cost:.4f}, "
                    f"authorized ceiling: ${self.authorized_ceiling_usd:.2f})."
                )
                logger.critical(msg)
                raise BudgetCeilingExceededError(msg)

            prior_attempts = [
                r for r in self.records
                if r.unit_id == unit_id and r.state == RequestState.RESERVED.value
            ]
            current_attempt = attempt_index or (len(prior_attempts) + 1)

            ticket_id = f"tkt-{uuid.uuid4().hex[:8]}"
            ticket = ReservationTicket(
                ticket_id=ticket_id,
                unit_id=unit_id,
                run_id=run_id,
                configuration=configuration,
                case_id=case_id,
                chunk_index=chunk_index,
                reserved_amount_usd=projected_unit_cost,
                reserved_prompt_tokens=reserved_prompt_tokens,
                reserved_completion_tokens=max_completion_tokens,
                state=RequestState.RESERVED,
                attempt_index=current_attempt,
            )

            self.active_tickets[ticket_id] = ticket
            self.active_reservations_usd = round(self.active_reservations_usd + projected_unit_cost, 6)

            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=run_id,
                unit_id=unit_id,
                ticket_id=ticket_id,
                configuration=configuration,
                case_id=case_id,
                chunk_index=chunk_index,
                state=RequestState.RESERVED.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=projected_unit_cost,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                attempt_index=current_attempt,
            )
            self.records.append(rec)
            self._save_ledger_locked()
            return ticket

    def reserve_inference(self, reserved_prompt_tokens: int, max_completion_tokens: int) -> float:
        """Legacy helper for single-amount reservation."""
        ticket = self.reserve(
            reserved_prompt_tokens=reserved_prompt_tokens,
            max_completion_tokens=max_completion_tokens,
            unit_id="legacy-unit",
            configuration="UNKNOWN",
            case_id="UNKNOWN",
            chunk_index=None,
            run_id="legacy",
        )
        return ticket.reserved_amount_usd

    def mark_dispatch_started(self, ticket: ReservationTicket) -> None:
        """Transition request state to DISPATCH_STARTED immediately before wire call."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            ticket.state = RequestState.DISPATCH_STARTED
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=ticket.run_id,
                unit_id=ticket.unit_id,
                ticket_id=ticket.ticket_id,
                configuration=ticket.configuration,
                case_id=ticket.case_id,
                chunk_index=ticket.chunk_index,
                state=RequestState.DISPATCH_STARTED.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=ticket.reserved_amount_usd,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                attempt_index=ticket.attempt_index,
            )
            self.records.append(rec)
            self._save_ledger_locked()

    def reconcile_success(
        self,
        ticket: ReservationTicket,
        actual_prompt_tokens: int,
        actual_completion_tokens: int,
    ) -> float:
        """Reconcile completed request with measured token usage."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()

            if ticket.ticket_id not in self.active_tickets:
                # Already reconciled or released; ignore to prevent double reconciliation
                logger.warning("Ticket %s already settled; skipping duplicate reconciliation.", ticket.ticket_id)
                return 0.0

            actual_cost = self.calculate_cost(actual_prompt_tokens, actual_completion_tokens)
            self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - ticket.reserved_amount_usd, 6))
            self.total_reconciled_usd = round(self.total_reconciled_usd + actual_cost, 6)
            self.current_run_actual_spend_usd = round(self.current_run_actual_spend_usd + actual_cost, 6)
            self.active_tickets.pop(ticket.ticket_id, None)

            ticket.state = RequestState.RECONCILED
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=ticket.run_id,
                unit_id=ticket.unit_id,
                ticket_id=ticket.ticket_id,
                configuration=ticket.configuration,
                case_id=ticket.case_id,
                chunk_index=ticket.chunk_index,
                state=RequestState.RECONCILED.value,
                prompt_tokens=actual_prompt_tokens,
                completion_tokens=actual_completion_tokens,
                cost_usd=actual_cost,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                attempt_index=ticket.attempt_index,
            )
            self.records.append(rec)
            self._save_ledger_locked()
            return actual_cost

    def reconcile_truncated(
        self,
        ticket: ReservationTicket,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> float:
        """Reconcile a truncated request where tokens were billed before cutoff."""
        return self.reconcile_success(ticket, prompt_tokens, completion_tokens)

    def release_failed_before_dispatch(self, ticket: ReservationTicket, reason: str = "") -> None:
        """Release reservation for a request positively established never to have left application."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()

            if ticket.ticket_id not in self.active_tickets:
                return

            self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - ticket.reserved_amount_usd, 6))
            self.active_tickets.pop(ticket.ticket_id, None)

            ticket.state = RequestState.FAILED_BEFORE_DISPATCH
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=ticket.run_id,
                unit_id=ticket.unit_id,
                ticket_id=ticket.ticket_id,
                configuration=ticket.configuration,
                case_id=ticket.case_id,
                chunk_index=ticket.chunk_index,
                state=RequestState.FAILED_BEFORE_DISPATCH.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                error_message=reason,
                attempt_index=ticket.attempt_index,
            )
            self.records.append(rec)
            self._save_ledger_locked()

    def record_outcome_unknown(self, ticket: ReservationTicket, error_message: str = "") -> None:
        """Record an ambiguous post-dispatch failure (timeout, network drop).

        The reserved amount is transferred to uncertain expenditure and retained against
        the cumulative budget limit so it cannot silently become $0.
        """
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()

            if ticket.ticket_id not in self.active_tickets:
                return

            self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - ticket.reserved_amount_usd, 6))
            self.total_uncertain_usd = round(self.total_uncertain_usd + ticket.reserved_amount_usd, 6)
            self.active_tickets.pop(ticket.ticket_id, None)

            ticket.state = RequestState.OUTCOME_UNKNOWN
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=ticket.run_id,
                unit_id=ticket.unit_id,
                ticket_id=ticket.ticket_id,
                configuration=ticket.configuration,
                case_id=ticket.case_id,
                chunk_index=ticket.chunk_index,
                state=RequestState.OUTCOME_UNKNOWN.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=ticket.reserved_amount_usd,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                error_message=error_message,
                attempt_index=ticket.attempt_index,
            )
            self.records.append(rec)
            self._save_ledger_locked()

    def reconcile_uncertain_unit(
        self,
        unit_id: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        was_processed: bool = True,
        resolution_note: str = "",
        run_id: str = "reconciliation",
    ) -> float:
        """Explicitly reconcile an unresolved ambiguous inference unit based on upstream/gateway investigation."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            uncertain_recs = [
                r for r in self.records
                if r.unit_id == unit_id and r.state == RequestState.OUTCOME_UNKNOWN.value
            ]
            if not uncertain_recs:
                raise ValueError(f"No unresolved OUTCOME_UNKNOWN records found for unit '{unit_id}'.")

            target_rec = uncertain_recs[-1]
            uncertain_amount = target_rec.uncertain_cost_usd

            if was_processed:
                actual_cost = self.calculate_cost(prompt_tokens, completion_tokens)
                self.total_uncertain_usd = max(0.0, round(self.total_uncertain_usd - uncertain_amount, 6))
                self.total_reconciled_usd = round(self.total_reconciled_usd + actual_cost, 6)
                rec = BudgetLedgerRecord(
                    timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                    run_id=run_id,
                    unit_id=unit_id,
                    ticket_id=target_rec.ticket_id,
                    configuration=target_rec.configuration,
                    case_id=target_rec.case_id,
                    chunk_index=target_rec.chunk_index,
                    state=RequestState.RECONCILED.value,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=actual_cost,
                    reserved_cost_usd=0.0,
                    uncertain_cost_usd=0.0,
                    cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                    cumulative_effective_usd=self.cumulative_effective_cost(),
                    is_reused=False,
                    attempt_index=target_rec.attempt_index,
                    resolution_note=resolution_note or "Reconciled after gateway verification.",
                )
                ret_cost = actual_cost
            else:
                self.total_uncertain_usd = max(0.0, round(self.total_uncertain_usd - uncertain_amount, 6))
                rec = BudgetLedgerRecord(
                    timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                    run_id=run_id,
                    unit_id=unit_id,
                    ticket_id=target_rec.ticket_id,
                    configuration=target_rec.configuration,
                    case_id=target_rec.case_id,
                    chunk_index=target_rec.chunk_index,
                    state="RELEASED_AFTER_INVESTIGATION",
                    prompt_tokens=0,
                    completion_tokens=0,
                    cost_usd=0.0,
                    reserved_cost_usd=0.0,
                    uncertain_cost_usd=0.0,
                    cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                    cumulative_effective_usd=self.cumulative_effective_cost(),
                    is_reused=False,
                    attempt_index=target_rec.attempt_index,
                    resolution_note=resolution_note or "Released after gateway confirmed request was unbilled.",
                )
                ret_cost = 0.0

            self.records.append(rec)
            self._save_ledger_locked()
            return ret_cost

    def sync_persisted_unit_if_unreconciled(self, unit_record: Any) -> float | None:
        """Ensure a durably persisted unit record is reconciled in the budget ledger."""
        unit_id = getattr(unit_record, "unit_id", "")
        if not unit_id:
            return None
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            has_reconciled = any(
                r.unit_id == unit_id and r.state == RequestState.RECONCILED.value
                for r in self.records
            )
            if has_reconciled:
                return None

            open_tickets = [
                r for r in self.records
                if r.unit_id == unit_id and r.state == RequestState.DISPATCH_STARTED.value
            ]
            ticket_id = open_tickets[-1].ticket_id if open_tickets else f"tkt-repaired-{unit_id}"
            p_tok = getattr(unit_record, "prompt_tokens", 0)
            c_tok = getattr(unit_record, "completion_tokens", 0)
            cost = getattr(unit_record, "cost_usd", self.calculate_cost(p_tok, c_tok))

            if ticket_id and ticket_id in self.active_tickets:
                tkt = self.active_tickets.pop(ticket_id)
                self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - tkt.reserved_amount_usd, 6))

            self.total_reconciled_usd = round(self.total_reconciled_usd + cost, 6)
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=getattr(unit_record, "run_id", "repaired"),
                unit_id=unit_id,
                ticket_id=ticket_id,
                configuration=getattr(unit_record, "configuration", "UNKNOWN"),
                case_id=getattr(unit_record, "case_id", "UNKNOWN"),
                chunk_index=getattr(unit_record, "chunk_index", None),
                state=RequestState.RECONCILED.value,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                cost_usd=cost,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=False,
                resolution_note="Idempotently reconciled from durably persisted unit record on resume.",
            )
            self.records.append(rec)
            self._save_ledger_locked()
            logger.info("Repaired missing ledger reconciliation for persisted unit: %s ($%.4f USD)", unit_id, cost)
            return cost

    def record_reused(
        self,
        unit_id: str,
        configuration: str,
        case_id: str,
        chunk_index: int | None,
        run_id: str,
    ) -> None:
        """Log a reused unit from cache. Reused units incur $0 new cost."""
        with FileLock(self.lock_path):
            self._sync_ledger_from_disk()
            rec = BudgetLedgerRecord(
                timestamp=datetime.datetime.now(datetime.UTC).isoformat(),
                run_id=run_id,
                unit_id=unit_id,
                ticket_id=None,
                configuration=configuration,
                case_id=case_id,
                chunk_index=chunk_index,
                state=RequestState.RECONCILED.value,
                prompt_tokens=0,
                completion_tokens=0,
                cost_usd=0.0,
                reserved_cost_usd=0.0,
                uncertain_cost_usd=0.0,
                cumulative_reconciled_usd=self.cumulative_reconciled_cost(),
                cumulative_effective_usd=self.cumulative_effective_cost(),
                is_reused=True,
            )
            self.records.append(rec)
            self._save_ledger_locked()

    def reconcile_inference(
        self,
        reserved_amount: float,
        actual_prompt_tokens: int,
        actual_completion_tokens: int,
        unit_id: str,
        configuration: str,
        case_id: str,
        chunk_index: int | None,
        run_id: str,
        is_reused: bool = False,
    ) -> float:
        """Legacy helper for backwards compatibility."""
        if is_reused:
            self.record_reused(unit_id, configuration, case_id, chunk_index, run_id)
            return 0.0

        ticket = ReservationTicket(
            ticket_id=f"legacy-{uuid.uuid4().hex[:8]}",
            unit_id=unit_id,
            run_id=run_id,
            configuration=configuration,
            case_id=case_id,
            chunk_index=chunk_index,
            reserved_amount_usd=reserved_amount,
            reserved_prompt_tokens=0,
            reserved_completion_tokens=0,
            state=RequestState.DISPATCH_STARTED,
        )
        self.active_tickets[ticket.ticket_id] = ticket
        self.active_reservations_usd += reserved_amount
        return self.reconcile_success(ticket, actual_prompt_tokens, actual_completion_tokens)

    def release_reservation(self, reserved_amount: float) -> None:
        """Legacy helper for backwards compatibility."""
        with FileLock(self.lock_path):
            self.active_reservations_usd = max(0.0, round(self.active_reservations_usd - reserved_amount, 6))
            self._save_ledger_locked()

    def _initialize_or_load_ledger(self) -> None:
        """Initialize new ledger or validate existing one with file locking."""
        with FileLock(self.lock_path):
            if not self.ledger_path.exists():
                self._save_ledger_locked()
            else:
                self._sync_ledger_from_disk()

    def _sync_ledger_from_disk(self) -> None:
        """Read latest ledger state from disk. Rejects corrupted or malformed files."""
        if not self.ledger_path.exists():
            return
        try:
            with open(self.ledger_path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            raise BudgetLedgerCorruptionError(
                f"Ledger file at {self.ledger_path} is unreadable or malformed JSON: {e}"
            ) from e

        required_keys = {"baseline_historical_spend_usd", "total_reconciled_usd", "records"}
        if not required_keys.issubset(data.keys()):
            raise BudgetLedgerCorruptionError(
                f"Ledger file at {self.ledger_path} is missing required schema keys: {required_keys - set(data.keys())}"
            )

        self.baseline_historical_spend_usd = float(data["baseline_historical_spend_usd"])
        self.total_reconciled_usd = float(data["total_reconciled_usd"])
        self.total_uncertain_usd = float(data.get("total_uncertain_usd", 0.0))
        self.active_reservations_usd = float(data.get("active_reservations_usd", 0.0))
        self.records = [BudgetLedgerRecord(**r) for r in data.get("records", [])]

    def _save_ledger_locked(self) -> None:
        """Atomically persist ledger to disk while lock is held."""
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": "1.0",
            "disclaimer": "Token-based application expenditure estimate. Not actual upstream provider billing.",
            "authorized_ceiling_usd": self.authorized_ceiling_usd,
            "hard_stop_threshold_usd": self.hard_stop_threshold_usd,
            "baseline_historical_spend_usd": self.baseline_historical_spend_usd,
            "total_reconciled_usd": round(self.total_reconciled_usd, 6),
            "total_uncertain_usd": round(self.total_uncertain_usd, 6),
            "active_reservations_usd": round(self.active_reservations_usd, 6),
            "cumulative_reconciled_usd": round(self.cumulative_reconciled_cost(), 6),
            "cumulative_effective_usd": round(self.cumulative_effective_cost(), 6),
            "total_records": len(self.records),
            "records": [asdict(r) for r in self.records],
        }
        tmp_path = self.ledger_path.parent / f"{self.ledger_path.name}.tmp.{uuid.uuid4().hex[:8]}"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp_path.replace(self.ledger_path)
