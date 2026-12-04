# Third-Party Notices

This repository contains upstream source-file snapshots under `data/fixtures/upstream_snapshots/` (and referenced inside the `snapshot_20261114_official` archive) used strictly as offline Python security/defect benchmark fixtures.

> **Copyleft Notice (`paramiko/paramiko` — `CAND-0026`):** `CAND-0026` (`paramiko/transport.py`, pinned commit `aefd28a7f00c4250d113d375e96abf5da3eb89f9`) is licensed under the **GNU Lesser General Public License v2.1 (LGPL-2.1)**, which is weak copyleft rather than permissive MIT/BSD/Apache. See [data/fixtures/upstream_snapshots/CAND-0026/LICENSE](data/fixtures/upstream_snapshots/CAND-0026/LICENSE).

> **Dual-License Notice (`lepture/authlib` — `CAND-0027`):** `CAND-0027` (`authlib/jose/__init__.py`, pinned commit `bb7a315befbad333faf9a23ef574d6e3134a6774`) is distributed under **BSD-3-Clause** for open-source use (commercial dual-license option available upstream). See [data/fixtures/upstream_snapshots/CAND-0027/LICENSE](data/fixtures/upstream_snapshots/CAND-0027/LICENSE).

> **Repository License & Semgrep Rules License v1.0 Restriction:**
> - **No Root License:** This repository currently has **no root `LICENSE` file**; any redistribution of project code itself defaults to "all rights reserved" unless a project license is explicitly added.
> - **Semgrep Rules Redistribution:** Tracked file [src/auditor/static_analysis/rules/semgrep/python_security.yaml](src/auditor/static_analysis/rules/semgrep/python_security.yaml) (`19,451` lines) embeds full Semgrep Registry YAML rule definitions (`id`, `message`, `metadata`, `pattern`/`patterns`), which constitutes **redistribution** of rules licensed under **Semgrep Rules License v1.0** (`https://semgrep.dev/legal/rules-license`; non-permissive / prohibits competing commercial SAST use).
> - **Checkpoints & Rule Manifest:** Committed benchmark artifacts (`checkpoint_config_{a,c}.json`) and [src/auditor/static_analysis/ruleset_manifest.json](src/auditor/static_analysis/ruleset_manifest.json) embed rule IDs, finding titles/messages, and `"Semgrep Rules License v1.0"` attribution strings, **not** rule `pattern` expressions.

## Upstream Fixture Snapshots (Verified at Pinned Commits)

| Repository | Case ID(s) | Pinned Commit(s) | Verified License | Classification | Local License File |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Kludex/python-multipart` | CAND-0008 | `d3d16dae4b` | **Apache-2.0** | Permissive | [CAND-0008](data/fixtures/upstream_snapshots/CAND-0008/LICENSE.txt) |
| `aio-libs/aiohttp` | CAND-0019 | `33ccdfb0a1` | **Apache-2.0** | Permissive | [CAND-0019](data/fixtures/upstream_snapshots/CAND-0019/LICENSE.txt) |
| `django/django` | CAND-0014, CAND-0015 | `425718726b`, `6b178a3e93` | **BSD-3-Clause** | Permissive | [CAND-0014](data/fixtures/upstream_snapshots/CAND-0014/LICENSE), [CAND-0015](data/fixtures/upstream_snapshots/CAND-0015/LICENSE) |
| `encode/starlette` | CAND-0021 | `24c1fac62a` | **BSD-3-Clause** | Permissive | [CAND-0021](data/fixtures/upstream_snapshots/CAND-0021/LICENSE.md) |
| `jpadilla/pyjwt` | CAND-0025 | `24b29adfeb` | **MIT** | Permissive | [CAND-0025](data/fixtures/upstream_snapshots/CAND-0025/LICENSE) |
| `jupyterhub/jupyterhub` | CAND-0031 | `b405361674` | **BSD-3-Clause** | Permissive | [CAND-0031](data/fixtures/upstream_snapshots/CAND-0031/COPYING.md) |
| `lepture/authlib` | CAND-0027 | `bb7a315bef` | **BSD-3-Clause (commercial dual-license option)** | Permissive under BSD-3-Clause | [CAND-0027](data/fixtures/upstream_snapshots/CAND-0027/LICENSE) |
| `pallets/jinja` | CAND-0009 | `a7863ba9d3` | **BSD-3-Clause** | Permissive | [CAND-0009](data/fixtures/upstream_snapshots/CAND-0009/LICENSE.txt) |
| `pallets/werkzeug` | CAND-0020 | `50cfeebcb0` | **BSD-3-Clause** | Permissive | [CAND-0020](data/fixtures/upstream_snapshots/CAND-0020/LICENSE.txt) |
| `paramiko/paramiko` | CAND-0026 | `aefd28a7f0` | **LGPL-2.1** | Non-permissive (weak copyleft) | [CAND-0026](data/fixtures/upstream_snapshots/CAND-0026/LICENSE) |
| `scrapy/scrapy` | CAND-0006 | `f02c3d1dcf` | **BSD-3-Clause** | Permissive | [CAND-0006](data/fixtures/upstream_snapshots/CAND-0006/LICENSE) |
| `tiangolo/fastapi` | CAND-0002, CAND-0007 | `210af1fd3d`, `90120dd6e8` | **MIT** | Permissive | [CAND-0002](data/fixtures/upstream_snapshots/CAND-0002/LICENSE), [CAND-0007](data/fixtures/upstream_snapshots/CAND-0007/LICENSE) |
| `tornadoweb/tornado` | CAND-0001 | `2ca8821d00` | **Apache-2.0** | Permissive | [CAND-0001](data/fixtures/upstream_snapshots/CAND-0001/LICENSE) |
| `tortoise/tortoise-orm` | CAND-0017 | `816ff00e98` | **Apache-2.0** | Permissive | [CAND-0017](data/fixtures/upstream_snapshots/CAND-0017/LICENSE.txt) |
| `zulip/zulip` | CAND-0032, CAND-0033 | `ea0b8cc011`, `b1007916b0` | **Apache-2.0** | Permissive | [CAND-0032](data/fixtures/upstream_snapshots/CAND-0032/LICENSE), [CAND-0033](data/fixtures/upstream_snapshots/CAND-0033/LICENSE) |
