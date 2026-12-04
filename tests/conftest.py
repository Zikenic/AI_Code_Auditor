"""Pytest spend-safety and outbound-network guardrails.

Scope and limitations:
- Covers ONLY Python code executing inside the pytest process.
- Disables ``.env`` / ``.env.*`` / ``.env.txt`` credential-file fallback for
  ``load_gateway_credentials()`` unless a test passes an explicit ``env_path``.
- Blocks outbound ``socket.socket.connect``, ``socket.socket.connect_ex``, and
  ``socket.create_connection`` calls targeting non-loopback destinations
  (only ``127.0.0.1``, ``::1``, ``::ffff:127.0.0.1``, ``localhost``, empty host,
  and Unix-domain sockets are permitted). **Important:** Because loopback is
  permitted, the socket guard does **NOT** protect against paid traffic routed
  through a local gateway/router such as ``localhost:20128``; only the
  ``.env``-fallback block above prevents accidental live client construction
  from local env files during pytest.
- Does NOT sand-box child subprocesses spawned during tests (for example
  ``semgrep``, ``ruff``, or ``git``); Semgrep telemetry is disabled separately via
  ``--metrics=off`` in ``StaticAnalysisEngine`` and ``SEMGREP_SEND_METRICS=off``
  in this fixture.
- Standalone CLI scripts under ``tools/`` run outside pytest and are NOT
  covered by this fixture.
"""

from __future__ import annotations

import ipaddress
import socket
from pathlib import Path
from typing import Any

import pytest

import auditor.evaluation.runner as runner_mod
import auditor.llm.anthropic_client as anthropic_mod
import auditor.llm.credentials as credentials_mod
import auditor.llm.token_counter as token_counter_mod

_ORIG_SOCKET_CONNECT = socket.socket.connect
_ORIG_SOCKET_CONNECT_EX = socket.socket.connect_ex
_ORIG_CREATE_CONNECTION = socket.create_connection
_ORIG_LOAD_CREDENTIALS = credentials_mod.load_gateway_credentials
_AF_UNIX = getattr(socket, "AF_UNIX", None)


def _is_loopback_address(address: Any, sock: socket.socket | None = None) -> bool:
    """Return True if *address* targets loopback or a Unix-domain socket."""
    if sock is not None and _AF_UNIX is not None and sock.family == _AF_UNIX:
        return True
    if not isinstance(address, tuple) or not address:
        return isinstance(address, (str, bytes))

    host = address[0]
    if not isinstance(host, str):
        return False

    clean_host = host.strip().split("%", 1)[0].lower()
    if clean_host in {"", "localhost"}:
        return True

    try:
        ip = ipaddress.ip_address(clean_host)
    except ValueError:
        return False

    if ip.is_loopback:
        return True
    mapped = getattr(ip, "ipv4_mapped", None)
    return bool(mapped is not None and mapped.is_loopback)


@pytest.fixture(autouse=True)
def _enforce_spend_and_network_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    """Block implicit credential-file fallback and outbound non-loopback sockets during pytest."""
    monkeypatch.setenv("SEMGREP_SEND_METRICS", "off")

    sentinel_root = Path("__pytest_blocked_env_root__")
    monkeypatch.setattr(credentials_mod, "REPO_ROOT", sentinel_root)
    monkeypatch.setattr(credentials_mod, "ENV_FILE_PATH", sentinel_root / ".env.txt")

    def _guarded_load_gateway_credentials(env_path: Path | None = None) -> credentials_mod.GatewayCredentials:
        if env_path is None:
            raise RuntimeError(
                "Blocked .env/.env.* credential-file fallback during pytest. "
                "Inject explicit GatewayCredentials or a mock client."
            )
        return _ORIG_LOAD_CREDENTIALS(env_path=env_path)

    for mod in (credentials_mod, anthropic_mod, runner_mod, token_counter_mod):
        monkeypatch.setattr(mod, "load_gateway_credentials", _guarded_load_gateway_credentials)

    def _guarded_connect(self: socket.socket, address: Any) -> Any:
        if not _is_loopback_address(address, sock=self):
            raise RuntimeError(f"Blocked outbound non-loopback network connection to {address!r} during pytest.")
        return _ORIG_SOCKET_CONNECT(self, address)

    def _guarded_connect_ex(self: socket.socket, address: Any) -> int:
        if not _is_loopback_address(address, sock=self):
            raise RuntimeError(f"Blocked outbound non-loopback network connection to {address!r} during pytest.")
        return _ORIG_SOCKET_CONNECT_EX(self, address)

    def _guarded_create_connection(
        address: tuple[str, int],
        timeout: Any = socket._GLOBAL_DEFAULT_TIMEOUT,  # type: ignore[attr-defined]
        source_address: Any = None,
        *,
        all_errors: bool = False,
    ) -> socket.socket:
        if not _is_loopback_address(address):
            raise RuntimeError(f"Blocked outbound non-loopback network connection to {address!r} during pytest.")
        return _ORIG_CREATE_CONNECTION(
            address,
            timeout=timeout,
            source_address=source_address,
            all_errors=all_errors,
        )

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", _guarded_create_connection)
