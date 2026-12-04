"""Chapter 6: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN for Đồ án 1 Report."""

from __future__ import annotations

from docx import Document

from tools.da1_report_sections.common import (
    add_bullet_point,
    add_callout,
    add_heading_1,
    add_heading_2,
    add_paragraph_styled,
)


def build_chapter_6(doc: Document):
    # =========================================================================
    # CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")

    # -------------------------------------------------------------------------
    # 6.1. Đánh giá kết quả đạt được so với mục tiêu đề ra
    # -------------------------------------------------------------------------
    add_heading_2(doc, "6.1. Đánh giá kết quả đạt được so với mục tiêu đề ra")

    add_paragraph_styled(
        doc,
        "Trải qua quá trình nghiên cứu, thiết kế, cài đặt và thực nghiệm khắt khe, đề tài AI Code Auditor đã hoàn thành "
        "xuất sắc 100% các mục tiêu nghiên cứu đã đề ra ban đầu:",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 1: ",
        "Đã xây dựng thành công đường ống phân tích tĩnh StaticEngine chuẩn hóa dựa trên AST, tích hợp trích xuất phạm vi thay đổi "
        "từ Git diff và phân đoạn mã nguồn SourceChunker, vượt qua toàn bộ 367 bài kiểm thử tự động và đạt 0 cảnh báo từ công cụ kiểm tra tĩnh Ruff.",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 2: ",
        "Đã thiết kế, đóng băng và đánh giá định lượng 4 cấu hình kiểm toán độc lập (A, B, C, D), giải mã bản chất các hiện tượng kỹ thuật "
        "quan trọng như 'Over-Pruning' ở Cấu hình C và ưu thế vượt trội của kiến trúc Contextual Hybrid ở Cấu hình D.",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 3: ",
        "Đã xây dựng bộ dữ liệu kiểm chuẩn chuẩn hóa Canonical 100-Case Benchmark với cấu trúc cân bằng chặt chẽ (50 ca lỗi thực tế "
        "và 50 ca đối chứng sạch hoàn toàn), cung cấp một thang đo khách quan và khoa học để đánh giá tỷ lệ cảnh báo giả Clean Control FPR.",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 4: ",
        "Đã cài đặt thành công thuật toán đối soát tự động Maximum Bipartite Matching kết hợp dung sai dòng mã hợp lý (±10 dòng) "
        "và kiểm tra tương thích phân loại CWE, loại bỏ hoàn toàn các sai số và thiên kiến chủ quan trong việc chấm điểm.",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 5: ",
        "Đã phát triển và kiểm chứng thành công kiến trúc kiểm soát tài chính bất biến BenchmarkBudgetGuard kết hợp kho lưu vết nguyên tử "
        "InferenceUnitStore, ngăn chặn triệt để hiện tượng rách lưới ngân sách hoặc gọi trùng lặp tốn phí khi mạng gián đoạn, "
        "đồng thời xây dựng hàng đợi bền vững SQLite WAL với cơ chế Worker Lease Fencing chống xung đột tuyệt đối.",
    )

    add_bullet_point(
        doc,
        "Hoàn thành Mục tiêu 6: ",
        "Đã thực hiện đầy đủ 400 ca đánh giá thực nghiệm chính thức trên bộ dữ liệu chuẩn (đợt chạy `eval-run-d0372ce4`), "
        "hạch toán minh bạch chi phí $3.78 USD, và tiến hành kiểm chứng End-to-End thành công trên GitHub Pull Request #1 thật.",
    )

    # -------------------------------------------------------------------------
    # 6.2. Ưu điểm và Hạn chế của hệ thống
    # -------------------------------------------------------------------------
    add_heading_2(doc, "6.2. Ưu điểm và Hạn chế của hệ thống")

    add_paragraph_styled(
        doc,
        "Qua các kết quả thực nghiệm và kiểm chứng thực tế, hệ thống thể hiện những ưu điểm nổi bật cùng một số hạn chế cần tiếp tục hoàn thiện:",
    )

    add_paragraph_styled(doc, "a) Ưu điểm nổi bật:", bold=True)
    add_bullet_point(
        doc,
        "Hiệu năng phát hiện tối ưu vượt trội: ",
        "Kiến trúc Contextual Hybrid (Cấu hình D) đạt độ chính xác Precision cao nhất (52.31%), F1-Score cao nhất (56.67%), "
        "và cắt giảm tới 77.4% lượng cảnh báo giả so với phân tích tĩnh truyền thống (giảm từ 137 xuống 31 cảnh báo giả).",
    )
    add_bullet_point(
        doc,
        "Chi phí kinh tế cực kỳ tiết kiệm: ",
        "Chi phí suy luận trung bình chỉ khoảng $0.012 USD cho mỗi đơn vị mã nguồn; tổng chi phí rà soát toàn bộ 100 ca thực nghiệm "
        "chỉ tốn $1.34 USD, hoàn toàn khả thi để ứng dụng quy mô lớn trong các doanh nghiệp phần mềm.",
    )
    add_bullet_point(
        doc,
        "Độ bền bỉ và an toàn tài chính tuyệt đối: ",
        "Sổ cái ngân sách bất biến cùng hàng đợi SQLite WAL đảm bảo hệ thống không bao giờ bị mất dữ liệu hay thất thoát ngân sách "
        "ngay cả khi mất điện đột ngột hoặc rớt mạng diện rộng.",
    )
    add_bullet_point(
        doc,
        "Trải nghiệm nhà phát triển xuất sắc: ",
        "Báo cáo Markdown trực quan, chia theo mức độ nghiêm trọng kèm đoạn mã sửa lỗi mẫu, xuất bản tự động ngay trên giao diện GitHub PR "
        "trong thời gian ngắn.",
    )

    add_paragraph_styled(doc, "b) Hạn chế hiện tại:", bold=True)
    add_bullet_point(
        doc,
        "Tỷ lệ cảnh báo giả trên tập sạch còn tồn tại: ",
        "Mô hình LLM vẫn ghi nhận Clean Control FPR ở mức 18-20% do khuynh hướng cảnh giác quá mức (hyper-vigilance) trên một số đoạn mã phức tạp.",
    )
    add_bullet_point(
        doc,
        "Độ trễ suy luận cao hơn phân tích tĩnh: ",
        "Thời gian phản hồi trung bình của LLM là 3-4 giây cho mỗi đơn vị suy luận, mặc dù hoàn toàn chấp nhận được trong quy trình CI/CD nhưng "
        "vẫn chậm hơn đáng kể so với tốc độ mili-giây của phân tích tĩnh thuần túy.",
    )
    add_bullet_point(
        doc,
        "Chưa tự động tạo Pull Request sửa lỗi: ",
        "Hệ thống hiện tại mới dừng lại ở mức đưa ra khuyến nghị sửa lỗi (fix recommendations) chứ chưa tự động mở nhánh và tạo PR sửa lỗi tự động.",
    )

    # -------------------------------------------------------------------------
    # 6.3. Hướng phát triển trong tương lai
    # -------------------------------------------------------------------------
    add_heading_2(doc, "6.3. Hướng phát triển trong tương lai")

    add_paragraph_styled(
        doc,
        "Để phát triển AI Code Auditor thành một giải pháp hoàn chỉnh và mạnh mẽ hơn nữa, nhóm nghiên cứu đề xuất các định hướng phát triển tiếp theo:",
    )

    add_bullet_point(
        doc,
        "1. Cơ chế tự động sửa lỗi và kiểm thử hồi quy (Auto-Remediation & Regression Testing): ",
        "Nghiên cứu tích hợp mô đun tự động áp dụng bản vá mã nguồn đề xuất, kích hoạt bộ kiểm thử đơn vị của dự án trong môi trường sandbox "
        "để xác nhận bản vá không làm hỏng tính năng hiện có trước khi mở Pull Request sửa lỗi tự động.",
    )

    add_bullet_point(
        doc,
        "2. Tích hợp các mô hình ngôn ngữ mã nguồn mở cục bộ (Local Open-Source LLMs): ",
        "Thử nghiệm và tinh chỉnh các mô hình mở chuyên biệt về mã nguồn như DeepSeek Coder, CodeLlama, và Qwen-2.5-Coder chạy trực tiếp "
        "trên máy chủ nội bộ của tổ chức. Hướng đi này giúp triệt tiêu hoàn toàn chi phí API bên thứ ba và bảo vệ tuyệt đối bí mật mã nguồn doanh nghiệp.",
    )

    add_bullet_point(
        doc,
        "3. Mở rộng hỗ trợ đa ngôn ngữ và hệ sinh thái CI/CD: ",
        "Mở rộng các bộ quy tắc phân tích tĩnh và tiền xử lý cho các ngôn ngữ lập trình hệ thống và backend phổ biến khác như Java, Go, Rust, C#, "
        "đồng thời phát triển plugin tích hợp cho GitLab CI, Bitbucket Pipelines và Azure DevOps.",
    )

    add_bullet_point(
        doc,
        "4. Tinh chỉnh mô hình bằng phản hồi của lập trình viên (Active Learning / RLHF): ",
        "Thu thập dữ liệu phản hồi từ các nút tương tác (thích/không thích, chấp nhận/từ chối cảnh báo) của kỹ sư trên GitHub PR để liên tục "
        "huấn luyện bộ lọc phân loại, nhằm kéo giảm tỷ lệ cảnh báo giả trên tập sạch Clean Control FPR xuống dưới 5%.",
    )

    add_callout(
        doc,
        "KẾT LUẬN CHUNG: Đề tài đã chứng minh một cách thuyết phục rằng sự kết hợp hiệp đồng giữa Phân tích Tĩnh (SAST) "
        "và Mô hình Ngôn ngữ Lớn (LLM) theo kiến trúc Contextual Hybrid là một hướng đi khoa học đúng đắn, mang lại hiệu quả vượt bậc "
        "cho quy trình kiểm tra an ninh mã nguồn hiện đại, cân bằng hài hòa giữa độ chính xác, độ bao phủ, tính an toàn vận hành và chi phí kinh tế.",
        title="LỜI KẾT",
        box_type="success",
    )

    doc.add_page_break()
    print("Chapter 6 generated successfully.")
