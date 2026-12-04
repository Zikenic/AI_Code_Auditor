"""Chapter 1: MỞ ĐẦU (Introduction) for Đồ án 1 Report."""

from __future__ import annotations

from docx import Document

from tools.da1_report_sections.common import (
    add_bullet_point,
    add_callout,
    add_heading_1,
    add_heading_2,
    add_heading_3,
    add_paragraph_styled,
)


def build_chapter_1(doc: Document):
    # =========================================================================
    # CHƯƠNG 1. MỞ ĐẦU
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 1. MỞ ĐẦU")

    # -------------------------------------------------------------------------
    # 1.1. Bối cảnh và Tính cấp thiết của đề tài
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.1. Bối cảnh và Tính cấp thiết của đề tài")

    add_paragraph_styled(
        doc,
        "Trong kỷ nguyên số hóa và phát triển phần mềm hiện đại, tốc độ phát hành tính năng đã trở thành "
        "yếu tố sống còn quyết định năng lực cạnh tranh của mọi tổ chức công nghệ. Việc áp dụng rộng rãi các mô "
        "hình phát triển linh hoạt (Agile) và các đường ống tích hợp/triển khai liên tục (CI/CD - Continuous "
        "Integration / Continuous Deployment) đã rút ngắn đáng kể chu kỳ bàn giao sản phẩm từ vài tháng xuống còn "
        "vài ngày, thậm chí vài giờ. Tuy nhiên, tốc độ gia tăng chóng mặt này đang đặt ra một thách thức nghiêm trọng "
        "đối với công tác bảo đảm an ninh phần mềm: quy trình kiểm thử và rà soát an toàn thông tin trở thành "
        "nút thắt cổ chai (bottleneck) lớn nhất trong toàn bộ chuỗi cung ứng phần mềm.",
    )

    add_paragraph_styled(
        doc,
        "Theo các báo cáo an ninh mạng toàn cầu gần đây từ Veracode, Synopsys và GitHub Security Lab, phần lớn "
        "các cuộc tấn công mạng nhằm vào doanh nghiệp đều bắt nguồn từ những lỗ hổng bảo mật cố hữu tồn tại ngay "
        "trong mã nguồn ứng dụng (chẳng hạn như SQL Injection, Command Injection, Path Traversal, rò rỉ mã bí mật, "
        "hoặc kiểm soát quyền truy cập yếu kém). Để giải quyết vấn đề này, triết lý 'Shift-Left Security' trong mô hình "
        "DevSecOps yêu cầu việc kiểm tra an ninh phải được thực hiện càng sớm càng tốt, ngay tại thời điểm lập trình "
        "viên tạo các yêu cầu hợp nhất mã nguồn (Pull Request - PR), thay vì trì hoãn đến giai đoạn kiểm thử thâm nhập "
        "(Penetration Testing) trước khi phát hành.",
    )

    add_paragraph_styled(
        doc,
        "Mặc dù tính cấp thiết là vô cùng rõ ràng, các giải pháp rà soát an ninh mã nguồn hiện nay vẫn bộc lộ "
        "những giới hạn căn bản không thể xem nhẹ:",
    )

    add_bullet_point(
        doc,
        "Đánh giá thủ công bởi chuyên gia (Manual Code Review): ",
        "Quy trình này đòi hỏi các kỹ sư bảo mật có chuyên môn sâu phân tích từng dòng mã thay đổi. Phương pháp này "
        "có độ chính xác rất cao và khả năng nắm bắt logic nghiệp vụ phức tạp, nhưng chi phí nhân sự vô cùng đắt đỏ, "
        "tốc độ xử lý chậm và hoàn toàn không thể mở rộng quy mô khi các dự án lớn tiếp nhận hàng trăm PR mỗi ngày. "
        "Hơn nữa, con người dễ bị suy giảm sự tập trung do mệt mỏi, dẫn đến việc bỏ sót những sai sót tinh vi.",
    )

    add_bullet_point(
        doc,
        "Công cụ phân tích tĩnh truyền thống (SAST - Static Application Security Testing): ",
        "Các công cụ SAST dựa trên cây cú pháp trừu tượng (AST) và khớp mẫu (pattern matching/regex) như Bandit, Flake8, "
        "hay Semgrep có ưu điểm vượt trội về tốc độ thực thi (thường chỉ mất vài giây) và tính tất định. Tuy nhiên, "
        "do thiếu khả năng thấu hiểu ngữ nghĩa sâu (semantic understanding) và ngữ cảnh nghiệp vụ rộng lớn của ứng dụng, "
        "các công cụ SAST truyền thống tạo ra một khối lượng cảnh báo giả (False Positives) khổng lồ, thường chiếm từ "
        "40% đến 80% tổng số cảnh báo. Điều này dẫn đến hội chứng 'mệt mỏi cảnh báo' (alert fatigue), khiến các kỹ sư phần mềm "
        "thường bỏ qua hoặc tắt bỏ các cảnh báo an ninh.",
    )

    add_bullet_point(
        doc,
        "Sự bùng nổ của Mô hình Ngôn ngữ Lớn (LLM - Large Language Models): ",
        "Sự xuất hiện của các mô hình trí tuệ nhân tạo tạo sinh tiên tiến như GPT-4, Claude và Gemini đã mở ra một hướng đi "
        "đầy triển vọng. LLM sở hữu năng lực vượt trội trong việc phân tích ngữ nghĩa, hiểu sâu cấu trúc mã, suy luận luồng dữ liệu "
        "nghiệp vụ và giải thích nguyên nhân lỗ hổng một cách mạch lạc. Tuy nhiên, việc áp dụng LLM thuần túy vào rà soát an ninh "
        "mã nguồn cũng đối mặt với nhiều rào cản kỹ thuật nghiêm trọng: chi phí suy luận (inference cost) đắt đỏ, độ trễ suy luận "
        "(latency) cao hơn hàng trăm lần so với SAST, giới hạn cửa sổ ngữ cảnh (context window), hiện tượng ảo giác (hallucination), "
        "và nguy cơ mất dữ liệu do bị cắt cụt đầu ra (output truncation) khi mã nguồn quá dài.",
    )

    add_callout(
        doc,
        "Vấn đề cốt lõi đặt ra cho nghiên cứu này là: Làm thế nào để kết hợp hiệp đồng (synergy) giữa tốc độ, tính tất định "
        "và chi phí bằng không của Phân tích Tĩnh (SAST) với năng lực suy luận ngữ nghĩa tinh vi của Mô hình Ngôn ngữ Lớn (LLM), "
        "nhằm tạo ra một hệ thống rà soát an ninh mã nguồn tự động đạt được sự cân bằng tối ưu giữa độ phủ (Recall), độ chính xác "
        "(Precision), khả năng chịu lỗi vận hành và chi phí kinh tế?",
        title="BÀI TOÁN NGHIÊN CỨU CỐT LÕI",
        box_type="info",
    )

    # -------------------------------------------------------------------------
    # 1.2. Mục tiêu nghiên cứu
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.2. Mục tiêu nghiên cứu")

    add_paragraph_styled(
        doc,
        "Để giải quyết bài toán nghiên cứu nêu trên, đề tài xác định mục tiêu tổng quát là nghiên cứu, thiết kế, "
        "cài đặt và đánh giá toàn diện hệ thống kiểm tra an ninh mã nguồn tự động mang tên AI Code Auditor. Hệ thống được "
        "xây dựng trên nền tảng kiến trúc lai (hybrid architecture), tích hợp phân tích tĩnh và mô hình ngôn ngữ lớn vào quy trình "
        "Pull Request của GitHub, đồng thời xây dựng một khung đối chuẩn thực nghiệm nghiêm ngặt (Benchmark Harness) để đo lường "
        "định lượng hiệu năng thực tế.",
    )

    add_paragraph_styled(
        doc,
        "Các mục tiêu cụ thể của đề tài bao gồm:",
    )

    add_bullet_point(
        doc,
        "1. Xây dựng đường ống phân tích tĩnh chuẩn hóa (Static Analysis Pipeline): ",
        "Thiết lập bộ phân tích cú pháp tĩnh kết hợp AST và các bộ quy tắc chuẩn hóa nhằm phát hiện sớm các mẫu điểm yếu "
        "an ninh phổ biến theo danh mục CWE (Common Weakness Enumeration), hỗ trợ chia nhỏ tập tin thay đổi và trích xuất ngữ cảnh cục bộ.",
    )

    add_bullet_point(
        doc,
        "2. Thiết kế và triển khai 4 cấu hình đánh giá độc lập (Configurations A, B, C, D): ",
        "Xây dựng và đóng băng 4 cơ chế kiểm toán riêng biệt để phân tích đối sánh thực nghiệm: "
        "(A) Đường cơ sở tĩnh tất định (Deterministic Static Baseline); "
        "(B) Mô hình ngôn ngữ lớn trực tiếp (Direct LLM); "
        "(C) Phân loại sàng lọc kết hợp (Static + LLM Triage); và "
        "(D) Kiến trúc lai ngữ cảnh đầy đủ (Contextual Hybrid).",
    )

    add_bullet_point(
        doc,
        "3. Xây dựng bộ dữ liệu kiểm chuẩn chuẩn hóa 100 ca (Canonical 100-Case Benchmark): ",
        "Thiết lập bộ dữ liệu thực nghiệm tiêu chuẩn gồm 50 ca mã nguồn có lỗi bảo mật thực tế (với 55 lỗ hổng chân lý ground-truth) "
        "và 50 ca đối chứng hoàn toàn sạch (clean controls) để đánh giá chính xác tỷ lệ cảnh báo giả (Clean Control FPR) và khả năng "
        "chống ảo giác của mô hình.",
    )

    add_bullet_point(
        doc,
        "4. Cài đặt thuật toán so khớp tối ưu Maximum Bipartite Matching: ",
        "Hiện thực hóa thuật toán đối sánh đồ thị hai phía cực đại kết hợp dung sai vị trí dòng mã (±10 dòng) và kiểm tra tương thích "
        "mã CWE để tự động phân định True Positive, False Positive và False Negative một cách khách quan, loại bỏ thiên kiến thủ công.",
    )

    add_bullet_point(
        doc,
        "5. Phát triển kiến trúc kiểm soát chi phí và vận hành phân tán bền vững: ",
        "Xây dựng mô đun BenchmarkBudgetGuard và Sổ cái ngân sách (Budget Ledger) với tính nhất quán giao dịch ACID, cơ chế bảo vệ "
        "kết quả suy luận nguyên tử (Atomic Inference Store), hàng đợi xử lý bền vững SQLite WAL với kỹ thuật worker lease fencing, "
        "và máy chủ Webhook xác thực chữ ký mật mã HMAC-SHA256 tích hợp GitHub PR.",
    )

    add_bullet_point(
        doc,
        "6. Thực nghiệm và kiểm chuẩn End-to-End trên môi trường thực tế: ",
        "Thực hiện đo lường định lượng trên 400 ca đánh giá thực nghiệm (4 cấu hình x 100 ca) và tiến hành kiểm chứng luồng hoạt động "
        "hoàn chỉnh trên GitHub Pull Request thực tế, xuất bản nhận xét đánh giá an ninh tự động.",
    )

    # -------------------------------------------------------------------------
    # 1.3. Đối tượng và Phạm vi nghiên cứu
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.3. Đối tượng và Phạm vi nghiên cứu")

    add_heading_3(doc, "1.3.1. Đối tượng nghiên cứu")
    add_paragraph_styled(
        doc,
        "Đối tượng nghiên cứu của đề tài bao gồm:",
    )
    add_bullet_point(
        doc,
        "Lỗ hổng an ninh mã nguồn phần mềm: ",
        "Tập trung vào các nhóm lỗ hổng nguy hiểm phổ biến theo bảng xếp hạng OWASP Top 10 và định danh chuẩn CWE, "
        "bao gồm các lỗi tiêm mã (CWE-89: SQL Injection, CWE-78: Command Injection), duyệt đường dẫn trái phép (CWE-22: Path Traversal), "
        "lộ lọt khóa bí mật cứng (CWE-798: Hardcoded Credentials), giải tuần tự hóa mất an toàn (CWE-502: Insecure Deserialization), "
        "mã hóa yếu và thuật toán hàm băm lỗi thời (CWE-327, CWE-328), và chuyển hướng URL không an toàn (CWE-601: Open Redirect).",
    )
    add_bullet_point(
        doc,
        "Kỹ thuật phân tích cú pháp tĩnh và AST: ",
        "Cơ chế duyệt cây cú pháp trừu tượng, trích xuất phạm vi thay đổi từ Git Unified Diff, và ánh xạ quy tắc an ninh.",
    )
    add_bullet_point(
        doc,
        "Mô hình Ngôn ngữ Lớn trong phân tích mã: ",
        "Cơ chế tiền xử lý prompt, phân bổ ngân sách token (source context, static context, output context), kỹ thuật định dạng "
        "đầu ra JSON có cấu trúc nghiêm ngặt (structured output), và kiểm soát hiện tượng cắt cụt token.",
    )

    add_heading_3(doc, "1.3.2. Phạm vi nghiên cứu")
    add_paragraph_styled(
        doc,
        "Phạm vi kỹ thuật và môi trường thực nghiệm của đề tài được giới hạn như sau:",
    )
    add_bullet_point(
        doc,
        "Ngôn ngữ lập trình mục tiêu: ",
        "Đề tài tập trung nghiên cứu sâu trên ngôn ngữ lập trình Python và JavaScript/TypeScript, đại diện cho hai họ ngôn ngữ "
        "được sử dụng phổ biến nhất trong các ứng dụng web và dịch vụ đám mây hiện đại.",
    )
    add_bullet_point(
        doc,
        "Mô hình ngôn ngữ sử dụng: ",
        "Sử dụng mô hình ngôn ngữ lớn thế hệ mới GPT-6-luna (thông qua cổng ủy quyền cục bộ tương thích giao thức OpenAI API), "
        "với các siêu tham số được đóng băng chặt chẽ (nhiệt độ suy luận temperature = 0.2 nhằm giảm thiểu tính ngẫu nhiên, "
        "giới hạn token sinh tối đa max_completion_tokens = 32,768 nhằm triệt tiêu lỗi cắt cụt phản hồi).",
    )
    add_bullet_point(
        doc,
        "Môi trường tích hợp: ",
        "Hệ thống tích hợp trực tiếp với nền tảng GitHub thông qua dịch vụ nhận Webhook sự kiện pull_request, tải mã nguồn "
        "vào không gian làm việc cục bộ tạm thời, và đăng tải nhận xét kiểm toán thông qua GitHub REST API.",
    )
    add_bullet_point(
        doc,
        "Phạm vi can thiệp: ",
        "Hệ thống đóng vai trò như một trợ lý an ninh tự động (Automated Security Auditor) đưa ra cảnh báo và khuyến nghị sửa chữa; "
        "hệ thống không tự ý thực hiện hành động chặn (block) hoặc ghi đè mã nguồn nếu không có sự xác nhận của lập trình viên.",
    )

    # -------------------------------------------------------------------------
    # 1.4. Phương pháp nghiên cứu
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.4. Phương pháp nghiên cứu")

    add_paragraph_styled(
        doc,
        "Để đảm bảo tính khoa học, độ tin cậy và khả năng tái lập kết quả, đề tài áp dụng phối hợp ba phương pháp nghiên cứu chính:",
    )

    add_bullet_point(
        doc,
        "Phương pháp nghiên cứu lý thuyết: ",
        "Thu thập, phân tích và tổng hợp các tài liệu học thuật trong và ngoài nước về phương pháp phân tích tĩnh SAST, cấu trúc AST, "
        "lý thuyết đồ thị hai phía (Bipartite Graph), cơ chế chú ý (Self-Attention) trong kiến trúc Transformer của LLM, và các tiêu chuẩn "
        "an ninh công nghiệp (NIST SP 800-53, OWASP ASVS, MITRE CWE).",
    )

    add_bullet_point(
        doc,
        "Phương pháp nghiên cứu thực nghiệm và đối chuẩn (Benchmarking): ",
        "Xây dựng công cụ kiểm chuẩn tự động hóa hoàn toàn. Đóng băng tập dữ liệu 100 ca thực nghiệm độc lập và vận hành 400 lượt rà soát "
        "trên cùng một cơ sở hạ tầng. Áp dụng các chỉ số thống kê toán học tiêu chuẩn gồm Precision (Độ chính xác), Recall (Độ phủ), "
        "F1-Score (Chỉ số điều hòa) và Clean Control False Positive Rate (Tỷ lệ cảnh báo giả trên tập sạch) để đánh giá khách quan.",
    )

    add_bullet_point(
        doc,
        "Phương pháp kiểm thử và xác thực hệ thống kỹ thuật phần mềm: ",
        "Áp dụng quy trình kiểm thử nghiêm ngặt bao gồm 367 bài kiểm thử đơn vị và tích hợp tự động với bộ công cụ pytest, "
        "kiểm tra phong cách mã và lỗi tĩnh với Ruff (đạt 0 lỗi), kiểm toán toàn vẹn hàm băm mật mã SHA-256 trên mã nguồn, "
        "và kiểm chứng luồng hoạt động thực tế trên GitHub Pull Request.",
    )

    # -------------------------------------------------------------------------
    # 1.5. Đóng góp của đề tài
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.5. Đóng góp của đề tài")

    add_paragraph_styled(
        doc,
        "Những đóng góp chính của đề tài nghiên cứu bao gồm:",
    )

    add_bullet_point(
        doc,
        "1. Đề xuất và hiện thực hóa kiến trúc lai tối ưu (Contextual Hybrid - Cấu hình D): ",
        "Chứng minh bằng thực nghiệm rằng việc cung cấp toàn bộ phát hiện tĩnh thô (raw static findings) kết hợp mã nguồn trích xuất "
        "cho LLM trong vai trò bối cảnh bổ sung giúp hệ thống đạt độ chính xác Precision cao nhất (52.31%) và F1-Score cao nhất (56.67%), "
        "đồng thời giảm thiểu tới 77.4% lượng cảnh báo giả so với phương pháp phân tích tĩnh truyền thống.",
    )

    add_bullet_point(
        doc,
        "2. Phát hiện và xử lý hiện tượng 'Over-Pruning' trong kiến trúc Triage (Cấu hình C): ",
        "Làm rõ hiện tượng kỹ thuật khi LLM chỉ được yêu cầu lọc danh sách cảnh báo tĩnh thô: mặc dù đạt độ phủ cao nhất (Recall 63.64%), "
        "nhưng mô hình gặp khó khăn trong việc bác bỏ các cảnh báo tĩnh sai, dẫn tới phát sinh 150 cảnh báo giả và kéo tụt Precision xuống còn 18.92%.",
    )

    add_bullet_point(
        doc,
        "3. Xây dựng khung đối chuẩn Benchmark 100 ca có nhóm đối chứng sạch: ",
        "Bộ dữ liệu gồm 50 ca lỗi và 50 ca sạch cho phép đo lường chính xác tỷ lệ Clean Control FPR (từ 10% đến 20%), cung cấp một phương pháp "
        "luận kiểm chuẩn đáng tin cậy cho cộng đồng nghiên cứu DevSecOps ứng dụng AI.",
    )

    add_bullet_point(
        doc,
        "4. Cơ chế kiểm soát tài chính bất biến và bảo vệ kết quả suy luận phân tán: ",
        "Đề xuất mô hình BenchmarkBudgetGuard và Sổ cái ngân sách (Budget Ledger) với nguyên lý ghi nối tiếp (append-only), ngăn chặn hoàn toàn "
        "tình trạng thất thoát ngân sách do gọi suy luận trùng lặp khi mạng bị gián đoạn, đảm bảo an toàn tuyệt đối cho tài khoản API trả phí.",
    )

    add_bullet_point(
        doc,
        "5. Sản phẩm phần mềm hoàn chỉnh sẵn sàng tích hợp sản xuất: ",
        "Hệ thống phần mềm mã nguồn mở với backend FastAPI, hàng đợi SQLite WAL chịu lỗi cao, điều phối Git workspace cô lập an toàn, "
        "và đăng tải nhận xét tương tác trực tiếp trên giao diện GitHub Pull Request.",
    )

    # -------------------------------------------------------------------------
    # 1.6. Cấu trúc của báo cáo
    # -------------------------------------------------------------------------
    add_heading_2(doc, "1.6. Cấu trúc của báo cáo")

    add_paragraph_styled(
        doc,
        "Nội dung của Báo cáo Đồ án 1 được tổ chức thành 6 chương chính cùng hệ thống Tài liệu tham khảo và Phụ lục, cụ thể như sau:",
    )

    add_bullet_point(
        doc,
        "Chương 1. Mở đầu: ",
        "Trình bày bối cảnh thực tiễn, tính cấp thiết của đề tài, mục tiêu nghiên cứu, đối tượng, phạm vi, phương pháp luận và các đóng góp chính của đề tài.",
    )

    add_bullet_point(
        doc,
        "Chương 2. Cơ sở lý thuyết và Các công nghệ liên quan: ",
        "Trình bày nền tảng lý thuyết về phân tích tĩnh AST, phân loại điểm yếu bảo mật CWE và OWASP Top 10, nguyên lý hoạt động của Mô hình Ngôn ngữ Lớn, "
        "kỹ thuật token budgeting, cơ chế xác thực Webhook HMAC-SHA256, hàng đợi bền vững SQLite WAL, và các độ đo hiệu năng hệ thống.",
    )

    add_bullet_point(
        doc,
        "Chương 3. Phân tích và Thiết kế hệ thống: ",
        "Mô tả chi tiết các yêu cầu chức năng (FR) và phi chức năng (NFR), biểu đồ ca sử dụng (Use Case), thiết kế kiến trúc tổng thể, "
        "sơ đồ tuần tự tiếp nhận sự kiện, máy trạng thái hàng đợi tác vụ, sơ đồ triển khai và lược đồ cơ sở dữ liệu.",
    )

    add_bullet_point(
        doc,
        "Chương 4. Triển khai hệ thống: ",
        "Chi tiết hóa các mô đun kỹ thuật đã lập trình: động cơ phân tích tĩnh StaticEngine, bộ tích hợp LLM và BenchmarkBudgetGuard, "
        "dịch vụ FastAPI Webhook, worker xử lý bất đồng bộ SQLite WAL, bộ điều phối GitWorkspaceProvider và hệ thống đăng nhận xét GitHub PR.",
    )

    add_bullet_point(
        doc,
        "Chương 5. Thực nghiệm và Đánh giá kết quả: ",
        "Trình bày chi tiết bộ dữ liệu chuẩn 100 ca, thuật toán so khớp Maximum Bipartite Matching, bảng kết quả 400 ca thực nghiệm, "
        "phân tích chuyên sâu 5 biểu đồ đối sánh, phân tích chi phí tài chính $3.78 USD, minh chứng kiểm chuẩn GitHub PR #1 thực tế, và các nguy cơ đe dọa tính hợp lệ.",
    )

    add_bullet_point(
        doc,
        "Chương 6. Kết luận và Hướng phát triển: ",
        "Tổng kết các kết quả đạt được, đánh giá ưu điểm và hạn chế của hệ thống, đồng thời vạch ra lộ trình nghiên cứu và phát triển trong tương lai.",
    )

    add_bullet_point(
        doc,
        "Tài liệu tham khảo và Phụ lục: ",
        "Liệt kê danh mục 20 tài liệu học thuật uy tín và các phụ lục chi tiết về danh mục 100 ca thử nghiệm, bảng ánh xạ quy tắc an ninh sang CWE, "
        "và nhật ký kiểm toán toàn vẹn mã nguồn.",
    )

    doc.add_page_break()
    print("Chapter 1 generated successfully.")
