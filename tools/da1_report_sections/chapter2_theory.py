"""Chapter 2: CƠ SỞ LÝ THUYẾT VÀ CÁC CÔNG NGHỆ LIÊN QUAN for Đồ án 1 Report."""

from __future__ import annotations

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

from tools.da1_report_sections.common import (
    add_bullet_point,
    add_callout,
    add_caption,
    add_heading_1,
    add_heading_2,
    add_paragraph_styled,
    set_cell_background,
    set_cell_margins,
    set_table_borders,
)


def build_chapter_2(doc: Document):
    # =========================================================================
    # CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ CÁC CÔNG NGHỆ LIÊN QUAN
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ CÁC CÔNG NGHỆ LIÊN QUAN")

    # -------------------------------------------------------------------------
    # 2.1. Kiểm thử an ninh ứng dụng tĩnh (SAST) và Cây cú pháp trừu tượng (AST)
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.1. Kiểm thử an ninh ứng dụng tĩnh (SAST) và Cây cú pháp trừu tượng (AST)",
    )

    add_paragraph_styled(
        doc,
        "Kiểm thử an ninh ứng dụng tĩnh (Static Application Security Testing - SAST) là phương pháp phân tích "
        "mã nguồn phần mềm ở trạng thái tĩnh (không yêu cầu biên dịch hoặc thực thi chương trình) nhằm phát hiện sớm "
        "các điểm yếu bảo mật, vi phạm tiêu chuẩn lập trình an toàn và các mẫu thiết kế nguy hiểm. Trong kiến trúc SAST hiện đại, "
        "trọng tâm kỹ thuật là việc chuyển đổi văn bản mã nguồn thành một cấu trúc dữ liệu dạng cây có thứ bậc được gọi là "
        "Cây cú pháp trừu tượng (Abstract Syntax Tree - AST).",
    )

    add_paragraph_styled(
        doc,
        "AST là một đồ thị phân cấp biểu diễn ngữ pháp trừu tượng của mã nguồn, trong đó mỗi nút (node) biểu diễn "
        "cho một cấu trúc ngôn ngữ cụ thể (chẳng hạn như lời gọi hàm - Call, phép gán giá trị - Assign, cấu trúc điều kiện - If, "
        "hoặc câu lệnh nạp thư viện - Import). Bộ phân tích tĩnh duyệt qua cây AST bằng thuật toán Visitor Pattern để tìm kiếm "
        "các cấu trúc mã vi phạm quy tắc an toàn. Ví dụ, khi phát hiện một nút lời gọi hàm `eval()` hoặc `subprocess.Popen(shell=True)`, "
        "bộ duyệt AST sẽ ngay lập tức đối sánh với tập quy tắc an ninh và sinh ra cảnh báo.",
    )

    add_paragraph_styled(
        doc,
        "Mặc dù SAST sở hữu nhiều ưu điểm vượt trội như tốc độ phân tích tính bằng mili-giây, tính tất định 100% "
        "(cùng một mã nguồn luôn cho ra cùng một kết quả), và khả năng quét 100% không gian cú pháp, phương pháp này bộc lộ những "
        "khiếm khuyết căn bản về mặt lý thuyết:",
    )

    add_bullet_point(
        doc,
        "Thiếu khả năng phân tích ngữ nghĩa sâu: ",
        "SAST phân tích cú pháp dựa trên các mẫu cục bộ nên không thể hiểu được ngữ cảnh nghiệp vụ logic, dẫn đến việc báo động sai "
        "khi một biến đầu vào đã được làm sạch (sanitized) ở một hàm tiện ích bên ngoài phạm vi của tập tin hiện tại.",
    )

    add_bullet_point(
        doc,
        "Hạn chế trong phân tích luồng dữ liệu liên hàm (Inter-procedural Taint Analysis): ",
        "Việc theo dõi luồng dữ liệu (data flow) từ nguồn vào (source) qua các hàm trung gian đến điểm thực thi nguy hiểm (sink) trên quy mô "
        "toàn dự án đòi hỏi chi phí tính toán bùng nổ tổ hợp, khiến các công cụ SAST nhẹ (nhẹ về tài nguyên) phải đơn giản hóa quy tắc, "
        "từ đó làm gia tăng đột biến số lượng cảnh báo giả.",
    )

    # -------------------------------------------------------------------------
    # 2.2. Hệ thống phân loại lỗ hổng phần mềm: CWE và OWASP Top 10
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.2. Hệ thống phân loại lỗ hổng phần mềm: CWE và OWASP Top 10",
    )

    add_paragraph_styled(
        doc,
        "Để đảm bảo tính nhất quán và chuẩn hóa trong việc định danh và đánh giá các điểm yếu phần mềm, cộng đồng an ninh "
        "thông tin quốc tế đã thiết lập hai hệ thống phân loại tiêu chuẩn có uy tín cao nhất là CWE và OWASP Top 10.",
    )

    add_paragraph_styled(
        doc,
        "Danh mục Điểm yếu Phổ biến (Common Weakness Enumeration - CWE) do tổ chức MITRE duy trì là một từ điển chuẩn hóa "
        "phân loại các lỗi thiết kế, kiến trúc và mã nguồn phần mềm. Mỗi lỗ hổng được gán một mã định danh số duy nhất (ví dụ CWE-89 "
        "đại diện cho lỗi tiêm lệnh SQL). Trong khi đó, Dự án An ninh Ứng dụng Web Mở (Open Worldwide Application Security Project - OWASP) "
        "định kỳ công bố danh sách OWASP Top 10, tổng hợp mười nhóm nguy cơ an ninh nghiêm trọng nhất đe dọa các ứng dụng hiện đại.",
    )

    add_caption(
        doc,
        "Bảng 2.1: Các phân loại lỗ hổng bảo mật CWE phổ biến được khảo sát trong nghiên cứu",
        is_table=True,
    )

    cwe_table_data = [
        (
            "CWE-89",
            "Improper Neutralization of Special Elements used in an SQL Command ('SQL Injection')",
            "Chèn chuỗi không an toàn vào câu truy vấn cơ sở dữ liệu SQL.",
            "Nghiêm trọng (Critical)",
        ),
        (
            "CWE-78",
            "Improper Neutralization of Special Elements used in an OS Command ('OS Command Injection')",
            "Thực thi trực tiếp lệnh hệ điều hành thông qua chuỗi do người dùng cung cấp.",
            "Nghiêm trọng (Critical)",
        ),
        (
            "CWE-22",
            "Improper Limitation of a Pathname to a Restricted Directory ('Path Traversal')",
            "Truy cập tệp tin nằm ngoài thư mục cho phép thông qua chuỗi '../'.",
            "Cao (High)",
        ),
        (
            "CWE-798",
            "Use of Hard-coded Credentials",
            "Lưu trữ khóa API, mật khẩu hoặc khóa bí mật trực tiếp trong mã nguồn.",
            "Cao (High)",
        ),
        (
            "CWE-502",
            "Deserialization of Untrusted Data",
            "Giải tuần tự hóa đối tượng không an toàn bằng module pickle hoặc yaml.load.",
            "Nghiêm trọng (Critical)",
        ),
        (
            "CWE-327",
            "Use of a Broken or Risky Cryptographic Algorithm",
            "Sử dụng thuật toán mã hóa lỗi thời hoặc dễ bị phá mã (DES, RC4).",
            "Trung bình (Medium)",
        ),
        (
            "CWE-328",
            "Use of Weak Hash",
            "Sử dụng hàm băm không an toàn cho mục đích mật mã (MD5, SHA-1).",
            "Trung bình (Medium)",
        ),
        (
            "CWE-601",
            "URL Redirection to Untrusted Site ('Open Redirect')",
            "Chuyển hướng người dùng đến URL độc hại mà không xác thực tên miền.",
            "Trung bình (Medium)",
        ),
        (
            "CWE-79",
            "Improper Neutralization of Input During Web Page Generation ('Cross-site Scripting')",
            "Hiển thị dữ liệu chưa lọc sạch vào trang web, cho phép chèn mã script độc hại.",
            "Cao (High)",
        ),
    ]

    tbl_cwe = doc.add_table(rows=len(cwe_table_data) + 1, cols=4)
    tbl_cwe.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_cwe)

    cwe_headers = [
        "Mã CWE",
        "Tên tiêu chuẩn quốc tế",
        "Mô tả bản chất nguy cơ",
        "Mức độ rủi ro",
    ]
    for i, h in enumerate(cwe_headers):
        cell = tbl_cwe.cell(0, i)
        set_cell_background(cell, "F1F5F9")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True

    for row_idx, (cid, cname, cdesc, csev) in enumerate(
        cwe_table_data, start=1
    ):
        c0 = tbl_cwe.cell(row_idx, 0)
        c1 = tbl_cwe.cell(row_idx, 1)
        c2 = tbl_cwe.cell(row_idx, 2)
        c3 = tbl_cwe.cell(row_idx, 3)
        c0.width = Cm(2.2)
        c1.width = Cm(5.0)
        c2.width = Cm(6.0)
        c3.width = Cm(2.8)
        set_cell_margins(c0, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c1, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c2, top=60, bottom=60, left=100, right=100)
        set_cell_margins(c3, top=60, bottom=60, left=100, right=100)

        for cell, val, bold in [
            (c0, cid, True),
            (c1, cname, False),
            (c2, cdesc, False),
            (c3, csev, True),
        ]:
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
            r.font.bold = bold

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    # -------------------------------------------------------------------------
    # 2.3. Mô hình Ngôn ngữ Lớn (LLM) và Kỹ thuật điều phối Ngân sách Ngữ cảnh
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.3. Mô hình Ngôn ngữ Lớn (LLM) và Kỹ thuật điều phối Ngân sách Ngữ cảnh (Token Budgeting)",
    )

    add_paragraph_styled(
        doc,
        "Mô hình Ngôn ngữ Lớn (LLM) là các mạng nơ-ron sâu được xây dựng trên kiến trúc Transformer, sử dụng cơ chế "
        "tự chú ý (Self-Attention) để nắm bắt mối quan hệ phụ thuộc xa giữa các từ/ký hiệu trong chuỗi dữ liệu. Văn bản mã nguồn "
        "trước khi đưa vào mô hình được phân tách thành các đơn vị cơ sở gọi là token thông qua thuật toán Byte-Pair Encoding (BPE).",
    )

    add_paragraph_styled(
        doc,
        "Trong các tác vụ rà soát mã nguồn tự động, việc điều phối cửa sổ ngữ cảnh (Context Window) là yếu tố kỹ thuật sống còn. "
        "Nếu toàn bộ tệp mã nguồn lớn được đưa trực tiếp vào prompt một cách thụ động, mô hình không những tiêu tốn chi phí suy luận "
        "rất lớn mà còn dễ gặp hiện tượng 'lạc trôi thông tin ở giữa' (Lost in the Middle), làm giảm khả năng nhận biết lỗi bảo mật. "
        "Do đó, nghiên cứu này áp dụng kỹ thuật Phân bổ ngân sách Token (Token Budgeting) chặt chẽ theo ba phân vùng:",
    )

    add_bullet_point(
        doc,
        "Ngân sách mã nguồn thay đổi (Source Chunk Budget): ",
        "Mã nguồn được phân tách thành các đoạn độc lập (chunks) có kích thước tối đa 800-1200 dòng mã kết hợp ngữ cảnh dòng liền kề, "
        "đảm bảo đầy đủ logic hàm mà không làm tràn bộ nhớ của mô hình.",
    )

    add_bullet_point(
        doc,
        "Ngân sách phát hiện tĩnh bổ trợ (Static Findings Budget): ",
        "Trong cấu hình lai (Cấu hình D), các cảnh báo tĩnh thô từ SAST được chắt lọc và định dạng ngắn gọn dưới dạng bối cảnh gợi ý, "
        "giúp LLM tập trung chú ý vào các vị trí nghi vấn mà không bị quá tải token đầu vào.",
    )

    add_bullet_point(
        doc,
        "Ngân sách phản hồi đầu ra (Output Completion Budget): ",
        "Cần thiết lập tham số max_completion_tokens đủ lớn để đảm bảo mô hình có thể xuất bản toàn bộ danh sách phát hiện kèm đoạn mã dẫn chứng "
        "mà không bị đứt đoạn giữa chừng. Trong quá trình thử nghiệm sơ bộ ban đầu, khi đặt tham số này ở mức 4,096 token, Cấu hình C đã gặp hiện tượng "
        "cắt cụt JSON (output truncation) trên các trường hợp có số lượng cảnh báo lớn. Vấn đề này đã được nhóm nghiên cứu khắc phục triệt để "
        "bằng việc nâng ngưỡng max_completion_tokens lên 32,768 token kết hợp cơ chế kiểm toán cấu trúc JSON nghiêm ngặt.",
    )

    add_callout(
        doc,
        "Kỹ thuật Ép buộc Cấu trúc (Structured Output / JSON Schema Enforcement): Để ngăn chặn triệt để hiện tượng mô hình trả về "
        "văn bản tự do không thể phân tích tự động, hệ thống sử dụng tham số response_format={'type': 'json_object'} kết hợp lời nhắc "
        "yêu cầu mô hình tuân thủ tuyệt đối cấu trúc danh sách findings với các trường bắt buộc: file, line, rule_id, severity, confidence, "
        "cwe, title, description, code_snippet, và fix_recommendation.",
        title="KIỂM SOÁT ĐỊNH DẠNG ĐẦU RA BẰNG JSON SCHEMA",
        box_type="info",
    )

    # -------------------------------------------------------------------------
    # 2.4. Phân tích khác biệt mã nguồn trong Git (Unified Diff)
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.4. Phân tích khác biệt mã nguồn trong Git (Unified Diff) và Không gian làm việc tạm thời",
    )

    add_paragraph_styled(
        doc,
        "Trong quy trình phát triển thực tế, các yêu cầu kiểm toán an ninh phát sinh trên từng Pull Request của Git. "
        "Dữ liệu thay đổi được biểu diễn dưới dạng định dạng khác biệt thống nhất (Git Unified Diff). Cấu trúc của một đoạn diff "
        "chứa các tiêu đề khúc (Hunk Header) có dạng `@@ -start_old,len_old +start_new,len_new @@`, theo sau bởi các dòng bị xóa "
        "(ký tự đầu là '-'), các dòng thêm mới (ký tự đầu là '+'), và các dòng ngữ cảnh giữ nguyên (ký tự đầu là khoảng trắng).",
    )

    add_paragraph_styled(
        doc,
        "Để tối ưu hóa hiệu năng và tránh lãng phí chi phí suy luận vào những đoạn mã cũ không bị can thiệp, hệ thống thực hiện "
        "trích xuất tập hợp các dải dòng bị thay đổi (changed line ranges) và chỉ tập trung rà soát các phát hiện nằm trong phạm vi này. "
        "Đồng thời, để đảm bảo tính cô lập và an toàn tuyệt đối cho hệ thống máy chủ, toàn bộ quá trình tải mã nguồn (clone/checkout) "
        "được thực hiện bên trong các thư mục làm việc tạm thời (Temporary Workspace). Sau khi hoàn thành tác vụ kiểm toán, thư mục "
        "này sẽ được tự động xóa bỏ hoàn toàn, không để lại bất kỳ dấu vết hay nguy cơ rò rỉ mã nguồn nào trên máy chủ kiểm toán.",
    )

    # -------------------------------------------------------------------------
    # 2.5. Bảo mật Webhook và Cơ chế Xác thực Chữ ký HMAC-SHA256
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.5. Bảo mật Webhook và Cơ chế Xác thực Chữ ký HMAC-SHA256",
    )

    add_paragraph_styled(
        doc,
        "Khi tích hợp với GitHub, máy chủ nhận Webhook đóng vai trò là điểm tiếp nhận các sự kiện kéo mã nguồn từ Internet. "
        "Để ngăn chặn các cuộc tấn công giả mạo yêu cầu (Request Forgery) hoặc tiêm dữ liệu độc hại từ các tác nhân thứ ba, "
        "giao thức Webhook của GitHub sử dụng cơ chế xác thực thông điệp dựa trên hàm băm mật mã (HMAC-SHA256).",
    )

    add_paragraph_styled(
        doc,
        "Cụ thể, GitHub sử dụng một chuỗi bí mật chia sẻ trước (Webhook Secret) để tính toán chữ ký số trên toàn bộ nội dung thô "
        "(raw payload bytes) của yêu cầu HTTP POST, sau đó gửi kèm giá trị chữ ký dạng hex trong tiêu đề `X-Hub-Signature-256` "
        "(tiền tố `sha256=`). Khi nhận được yêu cầu, máy chủ AI Code Auditor sẽ tự tính toán lại mã HMAC tương ứng và tiến hành so sánh. "
        "Đặc biệt, để ngăn chặn triệt để hình thức tấn công dò thời gian (Timing Attack), phép so sánh giữa hai chuỗi chữ ký bắt buộc phải "
        "được thực hiện thông qua hàm `hmac.compare_digest()`, đảm bảo thời gian thực thi là hằng số bất kể vị trí ký tự sai khác.",
    )

    # -------------------------------------------------------------------------
    # 2.6. Hàng đợi bền vững dựa trên SQLite WAL và Worker Lease Fencing
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.6. Hàng đợi bền vững dựa trên SQLite WAL và Cơ chế Worker Lease Fencing",
    )

    add_paragraph_styled(
        doc,
        "Trong các hệ thống phân tán xử lý tác vụ nền nặng (như phân tích mã và gọi LLM), việc sử dụng hàng đợi trong bộ nhớ "
        "(in-memory queues) tiềm ẩn nguy cơ mất mát dữ liệu nghiêm trọng nếu máy chủ gặp sự cố sập nguồn hoặc khởi động lại. "
        "Để đảm bảo độ bền vững tuyệt đối (durability) mà không cần phụ thuộc vào các hạ tầng phức tạp như Redis hay RabbitMQ, "
        "hệ thống triển khai một hàng đợi bền vững dựa trên hệ quản trị cơ sở dữ liệu SQLite cấu hình chế độ Write-Ahead Logging (WAL).",
    )

    add_paragraph_styled(
        doc,
        "Chế độ WAL cho phép các tiến trình đọc (readers) và tiến trình ghi (writer) hoạt động đồng thời mà không chặn lẫn nhau, "
        "đáp ứng hoàn hảo mô hình tiếp nhận Webhook nhanh (Fast Intake) và xử lý nền tuần tự. Để ngăn chặn xung đột tài nguyên giữa "
        "nhiều worker khi cùng tranh chấp nhận việc, hệ thống áp dụng kỹ thuật Phân quyền có thời hạn (Worker Lease Fencing):",
    )

    add_bullet_point(
        doc,
        "Giao dịch nguyên tử có khóa (BEGIN IMMEDIATE): ",
        "Khi worker tìm kiếm tác vụ ở trạng thái 'queued', nó mở giao dịch `BEGIN IMMEDIATE` để khóa hàng đợi ở mức bảng, cập nhật trạng thái "
        "thành 'processing', gán mã worker_id, sinh mã claim_token ngẫu nhiên, và thiết lập thời hạn khóa (lease_expires_at).",
    )

    add_bullet_point(
        doc,
        "Cơ chế duy trì nhịp tim (Heartbeat): ",
        "Trong suốt quá trình kiểm toán mã nguồn, worker định kỳ cập nhật nhịp tim và gia hạn lease_expires_at. Nếu worker gặp sự cố sập hoặc "
        "bị treo quá thời gian quy định (ví dụ 300 giây), tiến trình phục hồi (Recovery Sweeper) sẽ tự động thu hồi tác vụ (reclaim) "
        "và đưa trở lại trạng thái 'queued' để worker khác xử lý tiếp.",
    )

    add_bullet_point(
        doc,
        "Bảo vệ bằng mã định danh Fencing Token: ",
        "Mọi thao tác cập nhật kết quả cuối cùng ('completed' hoặc 'failed') đều yêu cầu điều kiện khớp chính xác cả audit_id và claim_token. "
        "Điều này loại trừ hoàn toàn nguy cơ một worker bị chậm (Zombie Worker) ghi đè kết quả sau khi tác vụ của nó đã bị thu hồi.",
    )

    # -------------------------------------------------------------------------
    # 2.7. Các chỉ số đo lường hiệu năng và Thuật toán Maximum Bipartite Matching
    # -------------------------------------------------------------------------
    add_heading_2(
        doc,
        "2.7. Các chỉ số đo lường hiệu năng và Thuật toán Đối chuẩn Maximum Bipartite Matching",
    )

    add_paragraph_styled(
        doc,
        "Để đánh giá năng lực phát hiện lỗ hổng một cách khoa học, nghiên cứu sử dụng hệ thống các chỉ số đo lường "
        "phân loại nhị phân kinh điển kết hợp với các chỉ số hiệu chỉnh nâng cao:",
    )

    add_bullet_point(
        doc,
        "True Positive (TP - Báo động đúng): ",
        "Số lượng lỗ hổng an ninh có thực trong tập chân lý (Ground Truth) được hệ thống phát hiện chính xác về cả vị trí tệp, "
        "dòng mã và loại lỗi CWE tương thích.",
    )

    add_bullet_point(
        doc,
        "False Positive (FP - Cảnh báo giả): ",
        "Số lượng cảnh báo được mô hình sinh ra nhưng không khớp với bất kỳ lỗ hổng ground-truth nào trong tập dữ liệu chuẩn.",
    )

    add_bullet_point(
        doc,
        "False Negative (FN - Báo động sót): ",
        "Số lượng lỗ hổng an ninh có thực trong ground-truth mà hệ thống hoàn toàn bỏ sót.",
    )

    add_bullet_point(
        doc,
        "Precision (Độ chính xác) và Recall (Độ phủ): ",
        "Precision = TP / (TP + FP) phản ánh mức độ đáng tin cậy của mỗi cảnh báo đưa ra (tỷ lệ cảnh báo đúng trên tổng số cảnh báo). "
        "Recall = TP / (TP + FN) phản ánh năng lực bao phủ an ninh của hệ thống (tỷ lệ lỗ hổng tìm thấy trên tổng số lỗ hổng thực tế).",
    )

    add_bullet_point(
        doc,
        "F1-Score: ",
        "Là trung bình điều hòa giữa Precision và Recall: F1 = 2 * (Precision * Recall) / (Precision + Recall), đại diện cho năng lực tổng thể của mô hình.",
    )

    add_bullet_point(
        doc,
        "Tỷ lệ cảnh báo giả trên nhóm đối chứng sạch (Clean Control FPR): ",
        "FPR_clean = (Số ca sạch bị cảnh báo ít nhất 1 lần) / 50. Chỉ số này phản ánh khả năng chống lại hiện tượng ảo giác (hallucination) "
        "và độ nhiễu của hệ thống khi chạy trên các đoạn mã nguồn an toàn hoàn toàn.",
    )

    add_callout(
        doc,
        "Thuật toán Đối chuẩn Ghép cặp Cực đại (Maximum Bipartite Matching): Trong các nghiên cứu trước đây, việc đối sánh "
        "giữa cảnh báo của mô hình và nhãn chân lý ground-truth thường thực hiện thủ công hoặc so khớp chuỗi lỏng lẻo, dẫn đến kết quả thiếu tin cậy. "
        "Đề tài này hiện thực hóa thuật toán Maximum Bipartite Matching trên đồ thị hai phía G = (U, V, E), trong đó tập đỉnh U là các phát hiện "
        "của mô hình, tập đỉnh V là các nhãn ground-truth, và cạnh e = (u, v) được thiết lập khi và chỉ khi: (1) Cùng tên tệp tin; "
        "(2) Độ lệch dòng mã |line_u - line_v| <= 10 dòng (cho phép dung sai do định dạng và chú thích); và (3) Mã CWE tương thích "
        "(cùng mã chính hoặc chung họ CWE). Thuật toán giải bài toán ghép cặp cực đại để đảm bảo mỗi nhãn ground-truth chỉ được ghép với tối đa "
        "một phát hiện của mô hình, đảm bảo tính công bằng và loại bỏ hoàn toàn hiện tượng một lỗi được đếm nhiều lần.",
        title="THUẬT TOÁN ĐỐI SOÁT GHÉP CẶP CỰC ĐẠI (MAXIMUM BIPARTITE MATCHING)",
        box_type="info",
    )

    doc.add_page_break()
    print("Chapter 2 generated successfully.")
