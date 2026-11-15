"""Generate updated, publication-grade PlantUML diagrams optimized for A4 print readability."""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

diag_dir = Path("Project Documents/DA1_Final_Report/diagrams")
diag_dir.mkdir(parents=True, exist_ok=True)

# =========================================================================
# Figure 1: Overall System Architecture (Balanced Top-to-Bottom Layout)
# =========================================================================
fig1 = """@startuml fig1_system_architecture
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam roundcorner 6
skinparam shadowing false
skinparam packageTitleAlignment left

skinparam node {
    BackgroundColor #F8F9FA
    BorderColor #1E293B
}
skinparam component {
    BackgroundColor #F1F5F9
    BorderColor #334155
}
skinparam database {
    BackgroundColor #EFF6FF
    BorderColor #1D4ED8
}
skinparam queue {
    BackgroundColor #ECFDF5
    BorderColor #047857
}

title Hình 3.1: Kiến trúc tổng thể hệ thống AI Code Auditor

actor "Developer\\n(CI/CD Workflow)" as dev
actor "Security Lead\\n(Audit Governance)" as sec

package "1. GitHub Platform (Cloud Ecosystem)" {
    [Pull Request Event\\n(Webhook JSON Payload)] as pr_event
    [Git Repository Server\\n(Fetch refs/pull/{id}/head)] as gh_git
    [GitHub REST API\\n(PR Comment & Review Service)] as gh_api
}

package "2. AI Code Auditor Core System" {
    package "Tầng Tiếp Nhận (FastAPI Webhook Intake Layer)" {
        [Webhook Intake Controller\\n(POST /api/v1/webhooks/github)] as wh_ctrl
        [HMAC-SHA256 Security Guard\\n(Constant-Time Digest Validation)] as hmac_guard
        [Idempotency Filter\\n(Delivery Deduplication)] as idemp_filter
    }

    package "Tầng Lưu Trữ & Hàng Đợi (Durable State Layer - SQLite WAL)" {
        queue "Durable SQLite WAL Queue" as sq_queue {
            [Atomic Claim Engine\\n(BEGIN IMMEDIATE Transaction)] as claim_eng
            [Worker Lease & Heartbeat Manager] as lease_mgr
        }
        database "SQLite WAL Database (auditor_dev.db)" as db {
            [repositories table] as tbl_repo
            [audits table] as tbl_audit
            [findings table] as tbl_finding
        }
    }

    package "Tầng Thực Thi & Điều Phối (Worker Node)" {
        [Audit Queue Worker Loop] as worker_loop
        [Git Workspace Provider\\n(Isolated Temporary Sandbox)] as ws_prov
        [PR Feedback Reporter\\n(Markdown & Idempotent Update)] as fb_reporter
    }

    package "Tầng Động Cơ Phân Tích (Analysis Engines)" {
        [Static Analysis Engine\\n(Ruff / Bandit / AST Visitor)] as static_eng
        [Context Extractor\\n(Unified Diff & Scope Filter)] as ctx_ext
        [Token & Budget Ledger Guard\\n(Append-only ACID Store)] as budget_guard
        [LLM Hybrid Engine\\n(Contextual Security Auditor)] as llm_eng
    }
}

cloud "3. External Upstream Gateway\\n(cx/gpt-6-luna @ localhost:20128)" as llm_gw

' Control and Data Flow
dev --> pr_event : 1. Tạo / Cập nhật PR
pr_event --> wh_ctrl : 2. POST Webhook Delivery
wh_ctrl --> hmac_guard : 3. Xác thực HMAC digest
hmac_guard --> idemp_filter : 4. Lọc trùng lặp delivery_id
idemp_filter --> tbl_audit : 5. Ghi nhận tác vụ (status='queued')
wh_ctrl ..> pr_event : 6. HTTP 202 Accepted (<50ms)

worker_loop --> sq_queue : 7. Tranh chấp job nguyên tử
claim_eng --> tbl_audit : 8. Khóa lease & sinh claim_token
worker_loop --> ws_prov : 9. Yêu cầu nạp mã nguồn
ws_prov --> gh_git : 10. Git fetch qua HTTPS Token
ws_prov --> static_eng : 11. Mã nguồn & Unified Diff

static_eng --> ctx_ext : 12. Phát hiện tĩnh thô
ctx_ext --> llm_eng : 13. Ghép bối cảnh mã nguồn
llm_eng <--> budget_guard : 14. Kiểm soát ngân sách & Unit Store
llm_eng <--> llm_gw : 15. Suy luận bảo mật nâng cao

llm_eng --> tbl_finding : 16. Lưu vết phát hiện (Atomic Fencing)
worker_loop --> tbl_audit : 17. Chuyển trạng thái 'completed'
worker_loop --> fb_reporter : 18. Kích hoạt báo cáo PR
fb_reporter --> gh_api : 19. Đăng/Cập nhật nhận xét PR
gh_api ..> dev : 20. Báo cáo trực quan trên Pull Request
sec ..> db : Tra cứu audit log và báo cáo
@enduml
"""

# =========================================================================
# Figure 2: Benchmark Evaluation Architecture (2x2 Compact Grid Layout)
# =========================================================================
fig2 = """@startuml fig2_benchmark_architecture
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam roundcorner 6
skinparam shadowing false
skinparam packageTitleAlignment left

skinparam node {
    BackgroundColor #F8F9FA
    BorderColor #1E293B
}
skinparam component {
    BackgroundColor #F1F5F9
    BorderColor #334155
}
skinparam database {
    BackgroundColor #EFF6FF
    BorderColor #1D4ED8
}
skinparam file {
    BackgroundColor #FEF3C7
    BorderColor #B45309
}

title Hình 3.2: Kiến trúc bộ đánh giá đối chuẩn Benchmark đa cấu hình (A, B, C, D)

package "1. Dữ Liệu Kiểm Chuẩn Đầu Vào (Input Manifest)" {
    file "Canonical Benchmark Manifest (100 ca)\\n50 ca lỗi + 50 ca đối chứng sạch" as manifest
    file "Ground Truth Annotations\\n55 lỗi an ninh chuẩn hóa (Vị trí dòng & mã CWE)" as gt
}

node "2. Bộ Điều Phối Đánh Giá Đối Chuẩn (evaluate_configs.py)" as harness {
    [Manifest Loader & Validator] as loader
    [Configuration Scheduler & Dispatcher] as sched
    [Bipartite Matching Engine (Dung sai ±10 dòng & Họ CWE)] as matcher
    [Metrics Calculator (Precision, Recall, F1, Clean FPR)] as metrics_calc
}

package "3. Bốn Cấu Hình Đánh Giá Đối Sánh (2x2 Matrix)" {
    node "Cấu hình A: Static Baseline\\n- Phân tích cú pháp AST (Ruff/Bandit)\\n- Chi phí: $0.00 | Thời gian: 0.55s" as cfg_a
    node "Cấu hình B: Direct LLM\\n- Phân đoạn mã nguồn (106 units)\\n- Suy luận trực tiếp không bối cảnh" as cfg_b
    node "Cấu hình C: Static + Triage\\n- Thẩm định cảnh báo tĩnh (100 units)\\n- Max Completion Tokens = 32,768" as cfg_c
    node "Cấu hình D: Contextual Hybrid\\n- Kết hợp bối cảnh tĩnh & kho mã (106 units)\\n- Kiến trúc lai tối ưu độ chính xác" as cfg_d
}

cfg_a -[hidden]right-> cfg_b
cfg_a -[hidden]down-> cfg_c
cfg_b -[hidden]down-> cfg_d
cfg_c -[hidden]right-> cfg_d

package "4. Quản Trị Ngân Sách & Bền Vững (Budget & Persistence Governance)" as gov {
    database "Global Budget Ledger\\n(.benchmark_budget_ledger.json)" as ledger
    folder "Inference Unit Store\\n(312 JSON Units nguyên tử)" as unit_store
    [Benchmark Budget Guard\\n(Trần an toàn $100.00 USD)] as guard
}

package "5. Tập Sản Phẩm Đánh Giá Kiểm Chứng (Verified Benchmark Artifacts)" as artifacts {
    file "checkpoint_config_a.json" as cp_a
    file "checkpoint_config_b.json" as cp_b
    file "checkpoint_config_c.json" as cp_c
    file "checkpoint_config_d.json" as cp_d
    file "evaluation_summary.json (Toàn vẹn 400 ca)" as summary
}

manifest --> loader : Nạp 100 ca
loader --> sched : Phân phối ca kiểm thử

sched --> cfg_a : 100 ca A
sched --> cfg_b : 100 ca B
sched --> cfg_c : 100 ca C
sched --> cfg_d : 100 ca D

cfg_b ..> guard : Kiểm tra & Tạm ứng
cfg_c ..> guard : Kiểm tra & Tạm ứng
cfg_d ..> guard : Kiểm tra & Tạm ứng
guard <--> ledger : Sổ cái bất biến (ACID)
guard <--> unit_store : Tái sử dụng đơn vị suy luận

cfg_a --> matcher : 151 dự đoán
cfg_b --> matcher : 66 dự đoán
cfg_c --> matcher : 185 dự đoán
cfg_d --> matcher : 65 dự đoán
gt --> matcher : 55 nhãn chân lý

matcher --> metrics_calc : Ghép cặp cực đại hai phía
metrics_calc --> cp_a : Checkpoint A
metrics_calc --> cp_b : Checkpoint B
metrics_calc --> cp_c : Checkpoint C
metrics_calc --> cp_d : Checkpoint D
metrics_calc --> summary : Báo cáo đối sánh 4 cấu hình
@enduml
"""

# =========================================================================
# Figure 3: Split into 3.3a (Intake) and 3.3b (Processing & Feedback)
# Also provide unified fig3_webhook_sequence for single-diagram reference
# =========================================================================
fig3a = """@startuml fig3a_webhook_intake
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam sequenceMessageAlign center
skinparam roundcorner 6
skinparam shadowing false

title Hình 3.3a: Sơ đồ tuần tự tiếp nhận Webhook, xác thực chữ ký và kiểm tra tính lũy đọng

actor "GitHub Webhook" as gh
participant "Webhook Intake\\n(FastAPI / Uvicorn)" as wh
participant "HMAC Security Guard\\n(Constant-Time Digest)" as sec
participant "Audit Repository\\n(SQLite WAL Database)" as db
participant "Queue Worker Daemon\\n(Background Process)" as wrk

== Giai đoạn 1: Tiếp nhận và Xác thực Chữ ký Mật mã (Đồng bộ, <50ms) ==
gh -> wh : POST /api/v1/webhooks/github\\n(Header: X-Hub-Signature-256, X-GitHub-Delivery)
activate wh

wh -> sec : verify_github_signature(raw_body, signature_header)
activate sec
alt Chữ ký sai hoặc không hợp lệ
    sec --> wh : WebhookSecurityError(401)
    wh --> gh : HTTP 401 Unauthorized ("Invalid HMAC signature")
else Chữ ký hợp lệ (HMAC-SHA256 khớp)
    sec --> wh : True (Constant-time matched via hmac.compare_digest)
    deactivate sec
end

== Giai đoạn 2: Lọc Trùng Lặp và Ghi Nhận Hàng Đợi Bền Vững ==
wh -> db : get_audit_by_delivery_id(delivery_id)
activate db
alt Sự kiện đã tiếp nhận trước đó (Duplicate Delivery)
    db --> wh : Bản ghi audit hiện hữu
    wh --> gh : HTTP 202 Accepted ("Duplicate delivery acknowledged")
else Sự kiện mới hoàn toàn
    db --> wh : None
    wh -> db : create_audit(repo, PR, head_sha, status='queued')
    db --> wh : audit_id (ví dụ: 'aud-7a8b9c1d')
    deactivate db

    wh -> wrk : notify_worker_new_task()
    wh --> gh : HTTP 202 Accepted (status='queued', audit_id)
    deactivate wh
end
@enduml
"""

fig3b = """@startuml fig3b_worker_execution
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam sequenceMessageAlign center
skinparam roundcorner 6
skinparam shadowing false

title Hình 3.3b: Sơ đồ tuần tự điều phối hàng đợi, kiểm toán an ninh và phản hồi PR

participant "Queue Worker\\n(Node Worker 1)" as wrk
participant "SQLite WAL Queue\\n(audits / findings)" as db
participant "Git Workspace Provider\\n(Isolated Sandbox)" as git
participant "Analysis Engine\\n(Contextual Hybrid)" as eng
participant "Feedback Reporter\\n(Markdown Builder)" as rep
participant "GitHub REST API\\n(PR Comments)" as gh_api

== Giai đoạn 1: Tranh chấp Tác vụ và Khóa Phân tán (Lease Fencing) ==
activate wrk
wrk -> db : claim_next_job(worker_id, lease_duration=300s)
activate db
note over db : BEGIN IMMEDIATE\\nChuyển status: 'queued' -> 'processing'\\nSinh claim_token bảo vệ duy nhất (UUID)
db --> wrk : audit_record (audit_id, claim_token=T1)
deactivate db

loop Định kỳ 30 giây trong suốt quá trình xử lý
    wrk -> db : heartbeat(audit_id, claim_token=T1)
end

== Giai đoạn 2: Nạp Mã Nguồn Cô Lập và Phân Tích An Ninh ==
wrk -> git : materialize_workspace(repo, PR, head_sha)
activate git
git -> git : git clone / fetch refs/pull/{id}/head qua HTTPS Token
git -> git : git checkout --detach head_sha
git -> git : Trích xuất Unified Diff & các dòng thay đổi
git --> wrk : MaterializedWorkspace (Đường dẫn tạm thời)
deactivate git

wrk -> eng : audit_codebase(workspace, diff, config=D)
activate eng
eng -> eng : Quét cú pháp tĩnh AST (StaticEngine)
eng -> eng : Kiểm soát ngân sách suy luận (BudgetGuard)
eng -> eng : Suy luận ngữ cảnh nâng cao (LLMAuditor)
eng --> wrk : AuditRunResult (Danh sách findings, status=SUCCESS)
deactivate eng

== Giai đoạn 3: Lưu Vết Nguyên Tử và Đăng Báo Cáo Pull Request ==
wrk -> db : persist_findings(audit_id, findings, claim_token=T1)
activate db
alt claim_token không khớp (Worker bị mất quyền do quá hạn)
    db --> wrk : FencingRejectedError (Từ chối ghi dữ liệu rác)
    note right: Giao dịch bị rollback an toàn
else claim_token hợp lệ
    db --> wrk : True (Ghi nhận thành công)
    wrk -> db : update_status(audit_id, status='completed', claim_token=T1)
    deactivate db
end

wrk -> rep : publish_pr_feedback(audit_id, findings)
activate rep
rep -> gh_api : GET /issues/{pr}/comments
gh_api --> rep : Danh sách nhận xét hiện hữu
rep -> rep : Tìm kiếm mã định danh ẩn <!-- AI_CODE_AUDITOR_REPORT:{audit_id} -->
alt Nhận xét đã tồn tại
    rep -> gh_api : PATCH /issues/comments/{comment_id}
else Nhận xét chưa tồn tại
    rep -> gh_api : POST /issues/{pr}/comments
    gh_api --> rep : HTTP 201 Created
end
deactivate rep

wrk -> git : cleanup_workspace() (Xóa sạch thư mục tạm thời)
deactivate wrk
@enduml
"""

fig3_unified = """@startuml fig3_webhook_sequence
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam sequenceMessageAlign center
skinparam roundcorner 6
skinparam shadowing false

title Hình 3.3: Sơ đồ tuần tự tiếp nhận Webhook, xử lý bất đồng bộ và phản hồi PR

actor "GitHub Webhook" as gh
participant "FastAPI Intake" as wh
participant "HMAC Guard" as sec
participant "SQLite WAL DB" as db
participant "Queue Worker" as wrk
participant "Git Workspace" as git
participant "Analysis Engine" as eng
participant "Feedback Reporter" as rep
participant "GitHub REST API" as gh_api

== Pha 1: Tiếp nhận & Xác thực Webhook (Đồng bộ <50ms) ==
gh -> wh : POST /webhook/github (Header HMAC, payload)
activate wh
wh -> sec : verify_github_signature(body, header)
activate sec
sec --> wh : Valid HMAC-SHA256 (Constant-time)
deactivate sec

wh -> db : get_audit_by_delivery(delivery_id)
activate db
db --> wh : None (Sự kiện mới)
wh -> db : create_audit(PR, commit_sha, status='queued')
db --> wh : audit_id
deactivate db
wh --> gh : HTTP 202 Accepted
deactivate wh

== Pha 2: Tranh chấp Hàng đợi & Khóa Phân tán ==
activate wrk
wrk -> db : claim_next_job(worker_id) [BEGIN IMMEDIATE]
activate db
db --> wrk : audit_record (claim_token=T1)
deactivate db

== Pha 3: Nạp Mã Cô lập & Kiểm toán Lai ==
wrk -> git : materialize(repo, PR, commit_sha)
activate git
git --> wrk : temp_workspace & unified_diff
deactivate git

wrk -> eng : audit(workspace, diff, config=D)
activate eng
eng --> wrk : findings (status=SUCCESS)
deactivate eng

== Pha 4: Lưu Vết & Xuất bản Phản hồi PR ==
wrk -> db : persist_findings(audit_id, findings, token=T1)
activate db
db --> wrk : Success (Status='completed')
deactivate db

wrk -> rep : publish(audit_id, findings)
activate rep
rep -> gh_api : POST /issues/{pr}/comments (Markdown report)
gh_api --> rep : HTTP 201 Created
deactivate rep
wrk -> git : cleanup()
deactivate wrk
@enduml
"""

# =========================================================================
# Figure 4: Durable Queue State Diagram
# =========================================================================
fig4 = """@startuml fig4_queue_state_machine
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam roundcorner 6
skinparam shadowing false

title Hình 3.4: Sơ đồ máy trạng thái vòng đời tác vụ kiểm toán (Durable Queue State Machine)

[*] --> PENDING : Webhook tiếp nhận thành công\\n(Ghi nhận bản ghi Audit với delivery_id)

state PENDING {
    PENDING : worker_id = NULL
    PENDING : claim_token = NULL
    PENDING : retry_count = 0
}

PENDING --> RUNNING : Worker tranh chấp thành công (claim_next_job)\\n[SQLite BEGIN IMMEDIATE Transaction]\\nworker_id = current_pid\\nclaim_token = new_uuid4()\\nlease_expires_at = now + 300s\\nretry_count++

state RUNNING {
    RUNNING : Đang tải mã nguồn vào thư mục tạm thời
    RUNNING : Đang quét cú pháp tĩnh AST & gọi LLM
    RUNNING : Heartbeat cập nhật lease_expires_at định kỳ
}

RUNNING --> RUNNING : Heartbeat gia hạn lease\\n(lease_expires_at = now + 300s)

RUNNING --> COMPLETED : Xử lý thành công hoàn toàn (status='completed')\\nLưu vết findings với claim_token hợp lệ\\ncompleted_at = now

RUNNING --> FAILED : Lỗi thực thi nghiêm trọng không thể khắc phục\\n(Lỗi cú pháp mã, crash hệ thống)

state EXPIRED_LEASE <<choice>>

RUNNING --> EXPIRED_LEASE : Worker bị sập nguồn (Crash / OOM)\\nhoặc Phân mảnh mạng (now > lease_expires_at)

EXPIRED_LEASE --> PENDING : retry_count < max_retries (3)\\n[Recovery Sweeper thu hồi tác vụ an toàn]
EXPIRED_LEASE --> FAILED : retry_count >= max_retries\\n[Đánh dấu thất bại vĩnh viễn]

COMPLETED --> [*] : Xuất bản phản hồi GitHub PR
FAILED --> [*] : Lưu vết error_message vào CSDL
@enduml
"""

# =========================================================================
# Figure 5: Benchmark Workflow (Adjusted for Portrait A4 Page)
# =========================================================================
fig5 = """@startuml fig5_benchmark_workflow
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam roundcorner 6
skinparam shadowing false

title Hình 3.5: Quy trình thực nghiệm và kiểm chuẩn Benchmark 100 ca

start

:Chuẩn bị Bộ dữ liệu Benchmark Manifest (100 ca);
note right
  - 50 ca lỗi (55 ground-truth defects)
  - 50 ca sạch đối chứng (Clean Controls)
  - Xác thực SHA-256 mã nguồn đóng băng
end note

:Khởi tạo Preflight & Kiểm tra Sổ cái Ngân sách;
if (Kiểm tra Ngân sách và Hạn mức?) then (Hợp lệ (< $95 USD))
    :Thiết lập môi trường đánh giá (evaluate_configs.py);
else (Vượt ngưỡng an toàn)
    :Dừng khẩn cấp (Budget Guard Triggered);
    stop
endif

partition "Thực thi tuần tự 4 Cấu hình (400 lượt đánh giá)" {
    :Cấu hình A (Static Baseline);
    note right: 100 ca AST (Ruff/Bandit), Chi phí $0.00, 0.55s

    :Cấu hình B (Direct LLM);
    note right: 100 ca rà soát trực tiếp LLM (106 units), Chi phí $1.0932

    :Cấu hình C (Static + Triage);
    note right: 100 ca lọc cảnh báo tĩnh (100 units, max=32k), Chi phí $1.3507

    :Cấu hình D (Contextual Hybrid);
    note right: 100 ca rà soát kết hợp ngữ cảnh (106 units), Chi phí $1.3351
}

partition "Đối soát & Tính toán Chỉ số bằng Ghép Cặp Cực Đại" {
    :Chuẩn hóa đường dẫn tương đối (Path Normalization);
    :Kiểm tra ranh giới dung sai dòng mã (tol=±10 lines);
    :So khớp nhãn CWE (Primary & Alternative CWE Sets);
    :Áp dụng thuật toán Maximum Bipartite Matching;

    :Tính toán TP, Confirmed FP, Unadjudicated Predictions, FN;
    :Tính toán Recall, Naive Precision, Naive F1;
    :Tính toán Tỷ lệ báo động giả trên mã sạch (Clean Control FPR);
    :Tính toán Chỉ số hiệu chỉnh (Adjusted Precision & F1);
}

:Sinh Artifacts và Báo cáo Tổng kết;
note right
  - Checkpoint files: A, B, C, D (.json)
  - evaluation_summary.json / csv
  - source_snapshot.zip (SHA-256 Verified)
end note

:Xác thực Integrity Gate (is_complete_benchmark=True);

stop
@enduml
"""

# =========================================================================
# Figure 6: Component Deployment (Clean 3-Tier Vertical Flow)
# =========================================================================
fig6 = """@startuml fig6_component_deployment
!theme plain
skinparam backgroundColor #FFFFFF
skinparam defaultFontName Times New Roman
skinparam defaultFontSize 11
skinparam roundcorner 6
skinparam shadowing false
skinparam packageTitleAlignment left

skinparam node {
    BackgroundColor #F8F9FA
    BorderColor #1E293B
}
skinparam component {
    BackgroundColor #F1F5F9
    BorderColor #334155
}
skinparam database {
    BackgroundColor #EFF6FF
    BorderColor #1D4ED8
}

title Hình 3.6: Sơ đồ triển khai và kiến trúc thành phần hệ thống AI Code Auditor

package "1. Môi Trường GitHub Cloud (External Services)" as pkg_gh {
    component [GitHub Repository Service\\n(Kho lưu trữ mã nguồn Git)] as gh_repo
    component [GitHub Webhook Dispatcher\\n(Bộ phát sự kiện HTTP POST)] as gh_wh
    component [GitHub PR REST API\\n(Dịch vụ nhận xét & đánh giá PR)] as gh_rest
}

package "2. Máy Chủ Kiểm Toán AI Code Auditor (Host / Docker Container)" as pkg_host {
    component [FastAPI Web Service (Uvicorn / Port 8000)] as api_srv
    component [Audit Queue Worker Daemon (Multi-process capable)] as worker_daemon

    database "SQLite WAL Embedded DB (auditor_dev.db)" as db_store {
        [WAL Journal File]
        [Shared Memory (.shm)]
    }

    folder "Thư Mục Mã Nguồn Tạm Thời (/tmp/auditor_ws_*)" as tmp_ws
    folder "Kho Lưu Vết Suy Luận (data/results/*/units/)" as unit_fs
}

package "3. Cổng Dịch Vụ Mô Hình Ngôn Ngữ Lớn (LLM Gateway)" as pkg_llm {
    component [Local Proxy Router (http://localhost:20128)] as proxy_router
    component [Upstream LLM Provider (cx/gpt-6-luna API)] as upstream_llm
}

' Force vertical layering
pkg_gh -[hidden]down-> pkg_host
pkg_host -[hidden]down-> pkg_llm

gh_wh --> api_srv : 1. Webhook Delivery (POST /webhook/github)
api_srv --> db_store : 2. Ghi nhận hàng đợi SQLite WAL
worker_daemon <--> db_store : 3. Atomic Claiming & Heartbeat
worker_daemon --> gh_repo : 4. Fetch PR head_sha qua HTTPS Token
worker_daemon --> tmp_ws : 5. Checkout mã vào thư mục cô lập
worker_daemon --> unit_fs : 6. Lưu vết kết quả suy luận nguyên tử
worker_daemon --> proxy_router : 7. Gửi yêu cầu rà soát bảo mật
proxy_router --> upstream_llm : 8. Định tuyến suy luận an toàn
worker_daemon --> gh_rest : 9. Xuất bản nhận xét an ninh tự động
@enduml
"""

files = {
    "fig1_system_architecture.puml": fig1,
    "fig2_benchmark_architecture.puml": fig2,
    "fig3a_webhook_intake.puml": fig3a,
    "fig3b_worker_execution.puml": fig3b,
    "fig3_webhook_sequence.puml": fig3_unified,
    "fig4_queue_state_machine.puml": fig4,
    "fig5_benchmark_workflow.puml": fig5,
    "fig6_component_deployment.puml": fig6,
}

for name, content in files.items():
    p = diag_dir / name
    p.write_text(content.strip(), encoding="utf-8")

jar_path = Path("tools/plantuml.jar")
print("Rendering PlantUML diagrams...")
res = subprocess.run(
    ["java", "-jar", str(jar_path), "-tpng", str(diag_dir / "*.puml")],
    capture_output=True,
    text=True,
)
print("PlantUML returncode:", res.returncode)
if res.stderr:
    print("PlantUML stderr:", res.stderr[:400])

print("\n=== RENDERED DIAGRAM RESOLUTIONS & ASPECT RATIOS ===")
for png in sorted(diag_dir.glob("*.png")):
    im = Image.open(png)
    aspect = im.size[0] / im.size[1]
    print(f"{png.name}: {im.size[0]}x{im.size[1]} px (Aspect Ratio: {aspect:.2f})")
