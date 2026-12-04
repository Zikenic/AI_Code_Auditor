# AI Code Auditor

Automated Code Review and Bug Detection System (AI Code Auditor).

A PR audit pipeline combining deterministic static analysis with LLM-based semantic review, benchmarked against ground-truth Python bug/PR pairs.

## Security Model

- The React web UI has no built-in user authentication or login screen.
- When deployed via Docker Compose, Nginx injects the `X-API-Key` header (`AUDITOR_API_TOKEN`) server-side for all proxied `/api/` requests so the token is never bundled into client-side JavaScript.
- Because anyone with HTTP access to the frontend port can invoke the API through the Nginx proxy, the stack binds to `127.0.0.1` by default and is intended strictly for localhost or a trusted private network (place an authenticating reverse proxy in front of it if exposed further).

## Development & Testing

```bash
# Run test suite
python -m pytest -v

# Run lint checks
python -m ruff check src tests

# Check code formatting
python -m ruff format --check src tests
```

> **Diagram regeneration (`tools/plantuml.jar`):** `tools/plantuml.jar` is gitignored; to regenerate `.puml` architecture diagrams locally, download `plantuml.jar` from https://plantuml.com/download (or the `plantuml/plantuml` GitHub Releases) and place it at `tools/plantuml.jar`.
