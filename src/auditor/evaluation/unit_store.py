"""Fine-grained inference-unit persistence and resume store for benchmark evaluations."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class InferenceUnitRecord:
    """Persistent representation of a single executed inference unit (case or chunk)."""

    unit_id: str
    run_id: str
    configuration: str
    case_id: str
    chunk_index: int | None
    model_id: str
    manifest_sha256: str
    prompt_hash: str
    status: str  # "success", "partial", "failed", "truncated"
    is_complete: bool
    raw_response: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    duration_seconds: float
    completed_at: str
    failure_reason: str | None = None
    stop_reason: str | None = None
    telemetry: dict[str, Any] = field(default_factory=dict)


def compute_prompt_hash(system_prompt: str, user_prompt: str) -> str:
    """Compute deterministic SHA-256 hash for system + user prompt pair."""
    content = f"{system_prompt}\n---PROMPT_SEPARATOR---\n{user_prompt}".encode()
    return hashlib.sha256(content).hexdigest()


def compute_unit_id(configuration: str, case_id: str, chunk_index: int | None = None) -> str:
    """Generate canonical deterministic unit identifier."""
    cfg = configuration.upper()
    cid = case_id.upper()
    if chunk_index is not None:
        return f"{cfg}_{cid}_chunk_{chunk_index}"
    return f"{cfg}_{cid}_single"


class InferenceUnitStore:
    """Crash-safe atomic store for individual inference units."""

    def __init__(self, store_dir: Path, manifest_sha256: str | None = None):
        self.store_dir = Path(store_dir)
        self.manifest_sha256 = manifest_sha256
        self.store_dir.mkdir(parents=True, exist_ok=True)

    def save(self, record: InferenceUnitRecord) -> Path:
        """Atomically persist an inference unit record to disk."""
        target_path = self.store_dir / f"{record.unit_id}.json"
        tmp_path = self.store_dir / f"{record.unit_id}.tmp.{uuid.uuid4().hex[:8]}"

        payload = asdict(record)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        tmp_path.replace(target_path)
        logger.debug("Persisted inference unit: %s", target_path)
        return target_path

    def get(
        self,
        unit_id: str,
        model_id: str,
        prompt_hash: str,
        manifest_sha256: str | None = None,
    ) -> InferenceUnitRecord | None:
        """Retrieve a verified complete inference unit record.

        Returns None if record does not exist, is corrupted, or fails validation checks
        (e.g. model mismatch, prompt hash mismatch, manifest hash mismatch, or incomplete/truncated status).
        """
        target_path = self.store_dir / f"{unit_id}.json"
        if not target_path.exists():
            return None

        try:
            with open(target_path, encoding="utf-8") as f:
                data = json.load(f)
            record = InferenceUnitRecord(**data)
        except Exception as e:
            logger.warning("Corrupt or invalid inference unit record at %s: %s", target_path, e)
            return None

        # 1. Validation: Must be complete and successfully finished
        if not record.is_complete or record.status != "success":
            logger.info("Inference unit %s rejected: is_complete=%s, status=%s", unit_id, record.is_complete, record.status)
            return None

        # 2. Validation: Model ID must match
        if record.model_id != model_id:
            logger.warning(
                "Inference unit %s rejected: model mismatch (expected=%s, cached=%s)",
                unit_id,
                model_id,
                record.model_id,
            )
            return None

        # 3. Validation: Prompt hash must match
        if record.prompt_hash != prompt_hash:
            logger.warning(
                "Inference unit %s rejected: prompt hash mismatch (expected=%s, cached=%s)",
                unit_id,
                prompt_hash,
                record.prompt_hash,
            )
            return None

        # 4. Validation: Manifest hash must match if provided
        expected_manifest = manifest_sha256 or self.manifest_sha256
        if expected_manifest and record.manifest_sha256 != expected_manifest:
            logger.warning(
                "Inference unit %s rejected: manifest hash mismatch (expected=%s, cached=%s)",
                unit_id,
                expected_manifest,
                record.manifest_sha256,
            )
            return None

        return record

    def has_completed_unit(self, unit_id: str) -> bool:
        """Check whether a valid completed unit record exists on disk."""
        target_path = self.store_dir / f"{unit_id}.json"
        if not target_path.exists():
            return False
        try:
            with open(target_path, encoding="utf-8") as f:
                data = json.load(f)
            return bool(data.get("is_complete") and data.get("status") == "success")
        except Exception:
            return False

    def list_units(self, configuration: str | None = None) -> list[InferenceUnitRecord]:
        """List all valid records in the store, optionally filtered by configuration."""
        records: list[InferenceUnitRecord] = []
        for p in self.store_dir.glob("*.json"):
            try:
                with open(p, encoding="utf-8") as f:
                    data = json.load(f)
                rec = InferenceUnitRecord(**data)
                if configuration is None or rec.configuration.upper() == configuration.upper():
                    records.append(rec)
            except Exception:
                continue
        return records
