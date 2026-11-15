"""Durable background queue worker for asynchronous audit execution."""

from __future__ import annotations

import asyncio
import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from auditor.api.processor import DispatcherAuditProcessor, IAuditProcessor
from auditor.db.repository import AuditRepository
from auditor.db.session import get_db

logger = logging.getLogger(__name__)


class AuditQueueWorker:
    """Lightweight, recoverable SQLite-backed asynchronous queue worker.

    Continuously polls for 'pending' or abandoned 'running' audit jobs,
    claims them atomically with lease ownership, runs periodic heartbeats
    during execution, processes audits via IAuditProcessor, and handles
    bounded retries and graceful shutdown.
    """

    def __init__(
        self,
        session_factory: Callable[[], Any] | None = None,
        processor: IAuditProcessor | None = None,
        worker_id: str | None = None,
        poll_interval_seconds: float = 0.5,
        lease_seconds: int = 120,
        heartbeat_interval_seconds: float = 5.0,
    ):
        self.session_factory = session_factory or get_db
        self.processor = processor or DispatcherAuditProcessor()
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self.poll_interval = poll_interval_seconds
        self.lease_seconds = lease_seconds
        self.heartbeat_interval = heartbeat_interval_seconds

        self._task: asyncio.Task | None = None
        self._notify_event: asyncio.Event | None = None
        self._running = False
        self._stopping = False
        self._current_job_id: str | None = None

    def start(self) -> None:
        """Start worker background loop in the current running asyncio event loop."""
        if self._running:
            return
        self._running = True
        self._stopping = False
        self._notify_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop(), name=f"audit-worker-{self.worker_id}")
        logger.info(
            "AuditQueueWorker %s started (poll_interval=%.2fs, lease=%ds)",
            self.worker_id,
            self.poll_interval,
            self.lease_seconds,
        )

    async def stop(self, timeout: float = 10.0) -> None:
        """Gracefully stop worker loop, allowing in-flight job to finish or timeout."""
        if not self._running:
            return
        self._stopping = True
        if self._notify_event:
            self._notify_event.set()
        logger.info("Stopping AuditQueueWorker %s...", self.worker_id)
        if self._task and not self._task.done():
            try:
                # Wait gracefully for in-flight job execution to complete
                await asyncio.wait_for(asyncio.shield(self._task), timeout=timeout)
            except TimeoutError:
                logger.warning(
                    "Worker %s stop timed out after %.1fs with job %s in flight; cancelling loop task.",
                    self.worker_id,
                    timeout,
                    self._current_job_id,
                )
                self._task.cancel()
                try:
                    await self._task
                except (asyncio.CancelledError, TimeoutError):
                    pass
            except asyncio.CancelledError:
                pass
        self._running = False
        logger.info("AuditQueueWorker %s stopped.", self.worker_id)

    def notify(self) -> None:
        """Wake up the worker immediately when a new job is enqueued."""
        if not self._notify_event:
            return
        try:
            loop = self._task.get_loop() if self._task else None
            if loop and loop.is_running():
                loop.call_soon_threadsafe(self._notify_event.set)
            else:
                self._notify_event.set()
        except Exception:
            try:
                self._notify_event.set()
            except Exception:
                pass

    def process_one_job(self) -> bool:
        """Synchronously claim and process a single eligible job from the database.

        Returns True if a job was claimed and executed, False if no job was available.
        """
        # 1. Claim job in a dedicated short transaction session
        session_gen = self.session_factory()
        session: Session = next(session_gen)
        claimed_id: str | None = None
        claim_token: str | None = None
        try:
            repo = AuditRepository(session)
            claimed = repo.claim_next_job(
                worker_id=self.worker_id,
                lease_seconds=self.lease_seconds,
            )
            if claimed:
                claimed_id = claimed.id
                claim_token = claimed.claim_token
                session.commit()
            else:
                session.rollback()
                return False
        except Exception as e:
            session.rollback()
            logger.debug("Worker %s encountered exception while claiming: %s", self.worker_id, e)
            return False
        finally:
            try:
                next(session_gen, None)
            except StopIteration:
                pass

        if not claimed_id:
            return False

        # 2. Execute claimed job with heartbeats in an isolated execution session
        self._current_job_id = claimed_id
        logger.info("Worker %s executing claimed audit %s (token=%s)", self.worker_id, claimed_id, claim_token)

        # Heartbeat stop event
        stop_heartbeat = threading.Event()

        def heartbeat_thread_fn():
            while not stop_heartbeat.wait(timeout=self.heartbeat_interval):
                hb_gen = self.session_factory()
                hb_session: Session = next(hb_gen)
                try:
                    hb_repo = AuditRepository(hb_session)
                    hb_repo.heartbeat_audit(claimed_id, self.worker_id, claim_token=claim_token)
                    hb_session.commit()
                except Exception as hb_err:
                    hb_session.rollback()
                    logger.debug("Heartbeat failed for audit %s: %s", claimed_id, hb_err)
                finally:
                    try:
                        next(hb_gen, None)
                    except StopIteration:
                        pass

        hb_thread = threading.Thread(target=heartbeat_thread_fn, daemon=True)
        hb_thread.start()

        exec_gen = self.session_factory()
        exec_session: Session = next(exec_gen)
        try:
            try:
                self.processor.process_audit(
                    claimed_id,
                    exec_session,
                    claim_token=claim_token,
                    worker_id=self.worker_id,
                )
            except TypeError:
                self.processor.process_audit(claimed_id, exec_session)
        except Exception as proc_err:
            logger.exception("Error processing audit %s: %s", claimed_id, proc_err)
            try:
                err_repo = AuditRepository(exec_session)
                err_audit = err_repo.get_audit(claimed_id)
                if err_audit and err_audit.status not in ("completed", "partial", "failed"):
                    if err_audit.retry_count >= err_audit.max_retries:
                        err_repo.update_audit_status(
                            claimed_id,
                            status="failed",
                            error_message=f"Terminated after {err_audit.retry_count} attempts: {str(proc_err)}",
                            claim_token=claim_token,
                            worker_id=self.worker_id,
                        )
                    else:
                        err_repo.release_job(
                            claimed_id,
                            worker_id=self.worker_id,
                            claim_token=claim_token,
                            final_status="pending",
                        )
                    exec_session.commit()
            except Exception:
                exec_session.rollback()
        finally:
            stop_heartbeat.set()
            hb_thread.join(timeout=2.0)
            self._current_job_id = None
            try:
                rel_repo = AuditRepository(exec_session)
                rel_audit = rel_repo.get_audit(claimed_id)
                if (
                    rel_audit
                    and rel_audit.claim_token == claim_token
                    and rel_audit.locked_by == self.worker_id
                    and rel_audit.status not in ("completed", "partial", "failed")
                ):
                    rel_repo.release_job(
                        claimed_id,
                        self.worker_id,
                        claim_token=claim_token,
                        final_status="pending",
                    )
                    exec_session.commit()
            except Exception:
                exec_session.rollback()
            finally:
                try:
                    next(exec_gen, None)
                except StopIteration:
                    pass

        return True

    async def _run_loop(self) -> None:
        """Main asynchronous polling and execution loop."""
        while not self._stopping:
            try:
                claimed = await asyncio.to_thread(self.process_one_job)
                if not claimed and not self._stopping:
                    try:
                        if self._notify_event:
                            await asyncio.wait_for(self._notify_event.wait(), timeout=self.poll_interval)
                            self._notify_event.clear()
                        else:
                            await asyncio.sleep(self.poll_interval)
                    except TimeoutError:
                        pass
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Unexpected error in worker %s loop: %s", self.worker_id, e)
                await asyncio.sleep(self.poll_interval)


# Global singleton worker instance
_global_worker: AuditQueueWorker | None = None


def get_queue_worker() -> AuditQueueWorker:
    """Retrieve or initialize default global AuditQueueWorker."""
    global _global_worker
    if _global_worker is None:
        _global_worker = AuditQueueWorker()
    return _global_worker


def set_queue_worker(worker: AuditQueueWorker | None) -> None:
    """Override default global worker (used in testing)."""
    global _global_worker
    _global_worker = worker
