"""Generate PlantUML diagrams and render them to PNG for the Đồ án 1 report."""

from __future__ import annotations

import subprocess
from pathlib import Path

diag_dir = Path("Project Documents/DA1_Final_Report/diagrams")
diag_dir.mkdir(parents=True, exist_ok=True)

# Figure 1: Overall System Architecture
fig1 = """@startuml fig1_system_architecture
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam roundcorner 8
skinparam shadowing false

skinparam node {
    BackgroundColor #F8F9FA
    BorderColor #2B2D42
}
skinparam component {
    BackgroundColor #E9ECEF
    BorderColor #495057
}
skinparam database {
    BackgroundColor #EDF2F4
    BorderColor #2B2D42
}
skinparam queue {
    BackgroundColor #D8F3DC
    BorderColor #1B4332
}

title Hinh 3.1: Kien truc tong the he thong AI Code Auditor

actor "Developer / CI" as dev
actor "Security Lead" as sec

package "GitHub Platform" {
    [Pull Request Event] as pr_event
    [GitHub REST API] as gh_api
    [Git Repository Server] as gh_git
}

package "AI Code Auditor Core System" {
    node "FastAPI Backend Service" {
        [Webhook Intake Controller] as wh_ctrl
        [HMAC-SHA256 Security Guard] as hmac_guard
        [Idempotency Filter] as idemp_filter
    }

    queue "Durable SQLite WAL Queue" as sq_queue {
        [Atomic Claim Engine] as claim_eng
        [Worker Lease and Heartbeat Manager] as lease_mgr
    }

    database "SQLite WAL Database" as db {
        [repositories table] as tbl_repo
        [audits table] as tbl_audit
        [findings table] as tbl_finding
    }

    node "Audit Queue Worker Node" {
        [Worker Execution Loop] as worker_loop
        [Git Workspace Provider] as ws_prov
        [Configuration Dispatcher] as dispatcher
        [PR Feedback Reporter] as fb_reporter
    }

    node "Analysis and Auditing Engines" {
        [Static Analysis Engine (Ruff / Bandit / AST)] as static_eng
        [LLM Hybrid Engine (Anthropic / OpenAI API)] as llm_eng
        [Context Extractor] as ctx_ext
        [Token and Budget Ledger Guard] as budget_guard
    }
}

cloud "Upstream LLM Gateway (cx/gpt-6-luna)" as llm_gw

dev -> pr_event : Tao / Cap nhat PR
pr_event -> wh_ctrl : POST /api/v1/webhooks/github
wh_ctrl -> hmac_guard : 1. Xac thuc HMAC digest
hmac_guard -> idemp_filter : 2. Chong lap (delivery_id)
idemp_filter -> db : 3. Ghi nhan Audit (status='pending')
wh_ctrl --> pr_event : 4. HTTP 202 Accepted

worker_loop -> sq_queue : 5. Tranh chap job (BEGIN IMMEDIATE)
sq_queue -> tbl_audit : 6. Khoa lease va sinh claim_token
worker_loop -> ws_prov : 7. Thu thap ma nguon
ws_prov -> gh_git : 8. Fetch refs/pull/{id}/head (Git HTTPS)
ws_prov -> dispatcher : 9. Materialized Workspace & Diff

dispatcher -> static_eng : 10. Ra soat AST luat tinh
dispatcher -> ctx_ext : 11. Trich xuat ngu canh kho ma
dispatcher -> llm_eng : 12. Suy luan chuyen sau
llm_eng -> budget_guard : 13. Kiem soat ngan sach va Unit Store
llm_eng -> llm_gw : 14. Goi API suy luan bao mat

dispatcher -> tbl_finding : 15. Luu vet phat hien (Atomic Fencing)
worker_loop -> tbl_audit : 16. Chuyen trang thai 'completed'
worker_loop -> fb_reporter : 17. Kich hoat xuat ban nhan xet
fb_reporter -> gh_api : 18. POST/PATCH PR Comment
gh_api -> dev : 19. Bao cao truc quan tren Pull Request
sec ..> db : 20. Tra cuu audit log va bao cao
@enduml
"""

# Figure 2: Benchmark Evaluation Architecture
fig2 = """@startuml fig2_benchmark_architecture
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam roundcorner 8
skinparam shadowing false

title Hinh 3.2: Kien truc bo danh gia doi chuan Benchmark da cau hinh (A, B, C, D)

file "Canonical Benchmark Manifest\\n(100 Cases: 50 Defective + 50 Clean)" as manifest
file "Ground Truth Annotations\\n(55 Vulnerabilities, Exact Loci and CWE)" as gt

node "Evaluation Runner Harness (evaluate_configs.py)" {
    [Manifest Loader & Validator] as loader
    [Configuration Scheduler] as sched
    [Offline Bipartite Matcher (tol=10 lines)] as matcher
    [Metrics Calculator Engine] as metrics_calc
}

package "Evaluation Configurations" {
    node "Config A: Static Baseline" as cfg_a {
        [Ruff / Bandit AST Rules] as rule_a
        [Zero Dollar Cost] as cost_a
    }
    node "Config B: Direct LLM Review" as cfg_b {
        [Source Chunker (16k Token Budget)] as chunk_b
        [Zero-Context Security Prompt] as prompt_b
    }
    node "Config C: Static + LLM Triage" as cfg_c {
        [Config A Findings Feed] as feed_c
        [Triage & Augmentation Prompt] as prompt_c
        [Max Tokens 32k Guard] as max_c
    }
    node "Config D: Contextual Hybrid" as cfg_d {
        [Static Feed + Repo Context (4k Budget)] as feed_d
        [Multi-File Dependency Analysis] as ctx_d
    }
}

package "Budget and Persistence Governance" {
    database "Global Budget Ledger\\n(.benchmark_budget_ledger.json)" as ledger
    folder "Atomic Inference Unit Store\\n(312 JSON units)" as unit_store
    [Benchmark Budget Guard\\n($100 Ceiling / $95 Stop)] as guard
}

folder "Verified Benchmark Artifacts" as artifacts {
    file "checkpoint_config_a.json" as cp_a
    file "checkpoint_config_b.json" as cp_b
    file "checkpoint_config_c.json" as cp_c
    file "checkpoint_config_d.json" as cp_d
    file "evaluation_summary.json" as summary
    file "source_snapshot.zip (SHA-256 Verified)" as snapshot
}

manifest --> loader : Nap 100 ca
loader --> sched : Phan phoi ca kiem thu

sched --> cfg_a : Thuc thi 100 ca A
sched --> cfg_b : Thuc thi 100 ca B
sched --> cfg_c : Thuc thi 100 ca C
sched --> cfg_d : Thuc thi 100 ca D

cfg_b ..> guard : Dat cho nguyen tu
cfg_c ..> guard : Dat cho nguyen tu
cfg_d ..> guard : Dat cho nguyen tu
guard <--> ledger : Ghi nhan spend va reservation
guard <--> unit_store : Luu tru va Phuc hoi unit

cfg_a --> matcher : 151 du doan
cfg_b --> matcher : 66 du doan
cfg_c --> matcher : 185 du doan
cfg_d --> matcher : 65 du doan
gt --> matcher : 55 ground truth defects

matcher --> metrics_calc : Ket qua doi sanh bipartite
metrics_calc --> cp_a : Tao checkpoint A
metrics_calc --> cp_b : Tao checkpoint B
metrics_calc --> cp_c : Tao checkpoint C
metrics_calc --> cp_d : Tao checkpoint D
metrics_calc --> summary : Bao cao doi sanh 4 cau hinh
@enduml
"""

# Figure 3: Webhook Processing Sequence
fig3 = """@startuml fig3_webhook_sequence
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam sequenceMessageAlign center
skinparam roundcorner 6
skinparam shadowing false

title Hinh 3.3: So do tuan tu tiep nhan Webhook, xu ly bat dong bo va phan hoi PR

actor "GitHub Event" as gh
participant "Webhook Intake\\n(FastAPI)" as wh
participant "HMAC Guard\\n(Constant-Time)" as sec
participant "Audit Repository\\n(SQLite WAL)" as repo
participant "Queue Worker\\n(Node 1)" as wrk
participant "Git Workspace\\nProvider" as git
participant "Analysis Engine\\n(Config A/B/C/D)" as eng
participant "Feedback Reporter" as rep
participant "GitHub API\\n(PR Comments)" as gh_api

== Giai doan 1: Tiep nhan va Xac thuc Webhook (Dong bo, <50ms) ==
gh -> wh : POST /api/v1/webhooks/github (X-Hub-Signature-256, payload)
activate wh
wh -> sec : verify_github_signature(raw_body, header)
activate sec
alt Chu ky khong hop le / Thieu
    sec --> wh : WebhookSecurityError(401)
    wh --> gh : HTTP 401 Unauthorized
else Chu ky hop le
    sec --> wh : True (Constant-time matched)
    deactivate sec
end

wh -> repo : get_audit_by_delivery_id(X-GitHub-Delivery)
activate repo
alt Goi tin trung lap (Duplicate Delivery)
    repo --> wh : audit_record hien huu
    wh --> gh : HTTP 202 Accepted ("Duplicate delivery acknowledged")
else Goi tin moi
    repo --> wh : None
    wh -> repo : create_audit(repo, PR, head_sha, status='pending')
    repo --> wh : audit_id (audit-xxxx)
    deactivate repo
    wh -> wrk : notify()
    wh --> gh : HTTP 202 Accepted (status='pending', audit_id)
    deactivate wh
end

== Giai doan 2: Tranh chap tac vu va Khoa phan tan (Bat dong bo) ==
activate wrk
wrk -> repo : claim_next_job(worker_id, lease_seconds=120)
activate repo
note over repo : BEGIN IMMEDIATE (SQLite WAL)\\nAtomic transition: pending -> running\\nSinh claim_token doc nhat
repo --> wrk : audit_record (claim_token=T1)
deactivate repo

loop Dinh ky 5 giay trong luc xu ly
    wrk -> repo : heartbeat_audit(audit_id, claim_token=T1)
end

== Giai doan 3: Thu thap ma nguon va Phan tich an toan ==
wrk -> git : materialize(repo, head_sha, base_sha, PR)
activate git
git -> git : git init, remote add origin
git -> git : git fetch refs/pull/{id}/head (Token Basic Auth)
git -> git : git checkout --detach head_sha
git -> git : compute unified diff & changed files
git --> wrk : MaterializedWorkspace (temp path)
deactivate git

wrk -> eng : dispatch(AuditRequest)
activate eng
eng -> eng : Ra soat tinh / Suy luan LLM ngu canh
eng --> wrk : AuditRunResult (findings, status=SUCCESS)
deactivate eng

== Giai doan 4: Luu vet nguyen tu va Dang nhan xet Pull Request ==
wrk -> repo : persist_findings(audit_id, findings, claim_token=T1)
activate repo
alt claim_token khong khop (Fencing Rejection - Bi cuop lease)
    repo --> wrk : False (Tu choi ghi du lieu rac)
    note right: Giao dich bi rollback an toan
else claim_token hop le
    repo --> wrk : True (Ghi nhan thanh cong)
    wrk -> repo : update_audit_status('completed', claim_token=T1)
    deactivate repo
end

wrk -> rep : publish_audit_feedback(audit_id)
activate rep
rep -> gh_api : GET /issues/{pr}/comments
gh_api --> rep : list comments
rep -> rep : Tim kiem <!-- AI_CODE_AUDITOR_REPORT:{audit_id} -->
alt Nhan xet da ton tai
    rep -> gh_api : PATCH /issues/comments/{comment_id}
else Nhan xet chua ton tai
    rep -> gh_api : POST /issues/{pr}/comments
    gh_api --> rep : HTTP 201 Created
end
deactivate rep
git -> git : Xoa thu muc tam thoi an toan
deactivate wrk
@enduml
"""

# Figure 4: Durable Queue State Diagram
fig4 = """@startuml fig4_queue_state_machine
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam roundcorner 8
skinparam shadowing false

title Hinh 3.4: So do may trang thai vong doi tac vu kiem toan (Durable Queue State Machine)

[*] --> PENDING : Webhook tiep nhan thanh cong\\n(Tao ban ghi Audit voi delivery_id)

state PENDING {
    PENDING : locked_by = NULL
    PENDING : claim_token = NULL
    PENDING : retry_count = 0
}

PENDING --> RUNNING : Worker tranh chap thanh cong (claim_next_job)\\n[SQLite BEGIN IMMEDIATE]\\nlocked_by = worker_id\\nlocked_at = now\\nclaim_token = new_uuid\\nretry_count++

state RUNNING {
    RUNNING : Dang materialize ma nguon Git
    RUNNING : Dang phan tich tinh & suy luan LLM
    RUNNING : Heartbeat cap nhat last_heartbeat_at dinh ky
}

RUNNING --> RUNNING : Heartbeat renew lease\\n(last_heartbeat_at = now)

RUNNING --> COMPLETED : Xu ly thanh cong hoan toan (Status=SUCCESS)\\nPersist findings voi claim_token hop le\\ncompleted_at = now

RUNNING --> PARTIAL : Xu ly mot phan (Giu cac chunk thanh cong)

RUNNING --> FAILED : Loi thuc thi nghiem trong (Git fetch error, crash)\\nlocked_by = NULL

state EXPIRED_LEASE <<choice>>

RUNNING --> EXPIRED_LEASE : Worker bi sap (Crash / SIGKILL)\\nhoac Phan manh mang\\n(now - last_heartbeat_at > 120s)

EXPIRED_LEASE --> PENDING : retry_count < max_retries\\n(Lease recovery engine tai phan phoi)
EXPIRED_LEASE --> FAILED : retry_count >= max_retries\\n(Danh dau abandoned do qua so lan thu)

COMPLETED --> [*] : Xuat ban phan hoi GitHub PR
FAILED --> [*] : Luu vet error_message
PARTIAL --> [*] : Canh bao ket qua tung phan
@enduml
"""

# Figure 5: Benchmark Experimental Workflow
fig5 = """@startuml fig5_benchmark_workflow
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam roundcorner 8
skinparam shadowing false

title Hinh 3.5: Quy trinh thuc nghiem va kiem chuan Benchmark 100 ca

start

:Chuan bi Bo du lieu Benchmark Manifest (100 ca);
note right
  - 50 ca loi (55 ground-truth defects)
  - 50 ca sach doi chung (Clean Controls)
  - Xac thuc SHA-256: 3025b933ff0fe33575d6ab70cfe96f2b21fa0d94fab2934702d21bccbb0b21cf
end note

:Khoi tao Preflight & Kiem tra So cai Ngan sach;
if (Kiem tra Ngan sach va Han muc?) then (Hop le (< $95 USD))
    :Thiet lap moi truong danh gia (evaluate_configs.py);
else (Vuot nguong)
    :Dung khan cap (Budget Guard Triggered);
    stop
endif

partition "Thuc thi tuan tu 4 Cau hinh (400 luot)" {
    :Thuc thi Cau hinh A (Static Baseline);
    note right: 100 ca phan tich cu phap AST tinh (Ruff/Bandit), chi phi $0

    :Thuc thi Cau hinh B (Direct LLM Code Review);
    note right: 100 ca ra soat truc tiep LLM (106 unit chunks), chi phi $1.0932

    :Thuc thi Cau hinh C (Static + LLM Triage);
    note right: 100 ca loc va mo rong phat hien tinh (100 triage units), chi phi $1.3507

    :Thuc thi Cau hinh D (Contextual Hybrid);
    note right: 100 ca ra soat ket hop ngu canh kho ma (106 unit chunks), chi phi $1.3351
}

partition "Doi sanh va Tinh toan Chi so" {
    :Chuan hoa duong dan tuong doi (Path Normalization);
    :Kiem tra ranh gioi dung sai dong (tol=10 Lines Matching);
    :So khop nhan CWE (Primary & Alternative CWE Sets);
    :Ap dung thuat toan Bipartite Matching cuc dai;

    :Tinh toan TP, Confirmed FP, Unadjudicated FP, FN;
    :Tinh toan Recall, Naive Precision, Naive F1;
    :Tinh toan Ty le bao dong gia tren ma sach (Clean FPR tren 50 ca);
    :Tinh toan Supplementary Metrics (Adjusted Precision & Adjusted F1);
}

:Sinh Artifacts va Bao cao Tong ket;
note right
  - checkpoint_config_a/b/c/d.json
  - evaluation_summary.json / csv
  - source_snapshot.zip (SHA-256)
  - run_provenance.json
end note

:Xac thuc Integrity Gate (is_complete_benchmark=True);

stop
@enduml
"""

# Figure 6: Component Deployment Diagram
fig6 = """@startuml fig6_component_deployment
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 12
skinparam roundcorner 8
skinparam shadowing false

title Hinh 3.6: So do trien khai va kien truc thanh phan he thong AI Code Auditor

node "GitHub Cloud Environment" {
    component [GitHub Repository Service] as gh_repo
    component [GitHub Webhook Dispatcher] as gh_wh
    component [GitHub Issues/PR REST API] as gh_rest
}

node "AI Code Auditor Host System (Local / Server)" {
    package "Application Boundary" {
        component [FastAPI Web Service (Port 8000 / Uvicorn)] as api_srv
        component [Audit Queue Worker Daemon (Multi-process capable)] as worker_daemon

        database "SQLite Embedded Database (auditor_dev.db - WAL Mode)" as db_store {
            [WAL Journal File]
            [Shared Memory (.shm)]
        }

        folder "Isolated Workspace Storage (/tmp/auditor_ws_*)" as tmp_ws
        folder "Inference Unit Store (data/results/*/units/)" as unit_fs
    }
}

cloud "External LLM Gateway Service" {
    component [Local Proxy Router (http://localhost:20128)] as proxy_router
    component [Upstream Inference Provider (cx/gpt-6-luna)] as upstream_llm
}

gh_wh --> api_srv : HTTPS Webhook Delivery (POST /api/v1/webhooks/github)
api_srv --> db_store : Ghi nhan hang doi ben vung
worker_daemon <--> db_store : Atomic Claiming & Lease Heartbeats
worker_daemon --> gh_repo : Clone / Fetch Head ref qua Git HTTPS
worker_daemon --> tmp_ws : Checkout ma nguon vao khong gian co lap
worker_daemon --> unit_fs : Luu vet ket qua suy luan nguyen tu
worker_daemon --> proxy_router : Gui yeu cau phan tich ma nguon
proxy_router --> upstream_llm : Dinh tuyen suy luan bao mat
worker_daemon --> gh_rest : Dang binh luan tong ket ket qua ra soat
@enduml
"""

files = {
    "fig1_system_architecture.puml": fig1,
    "fig2_benchmark_architecture.puml": fig2,
    "fig3_webhook_sequence.puml": fig3,
    "fig4_queue_state_machine.puml": fig4,
    "fig5_benchmark_workflow.puml": fig5,
    "fig6_component_deployment.puml": fig6,
}

for name, content in files.items():
    p = diag_dir / name
    p.write_text(content.strip(), encoding="utf-8")
    print(f"Wrote {p}")

# Render with plantuml.jar
jar_path = Path("tools/plantuml.jar")
print("Rendering PlantUML diagrams...")
res = subprocess.run(
    ["java", "-jar", str(jar_path), "-tpng", str(diag_dir / "*.puml")],
    capture_output=True,
    text=True,
)
print("PlantUML returncode:", res.returncode)
if res.stderr:
    print("PlantUML stderr:", res.stderr[:500])

for png in sorted(diag_dir.glob("*.png")):
    print(f"Rendered: {png.name} (size: {png.stat().st_size} bytes)")
