"""Prompt mặc định cho pipeline RAG (viết lại câu hỏi & trả lời theo ngữ cảnh).

Vì sao cần rewrite prompt: người dùng hỏi nối tiếp "Cái đầu tiên hoạt động ra sao?" —
đem nguyên câu đó đi tìm trong vector DB thì embedding không khớp với chủ đề trước đó.
Phải biến nó thành câu hỏi độc lập (VD: "Sản phẩm A hoạt động ra sao?") thì retriever
mới tìm đúng ngữ cảnh.

Ví dụ mẫu (few-shot) là BẮT BUỘC: chỉ ra lệnh "hãy thay thế từ tham chiếu" thì model
thường vẫn giữ cụm "cái đầu tiên". Cần có ví dụ cụ thể để model làm theo chính xác.
"""

REWRITE_PROMPT_TEMPLATE = """Viết lại câu hỏi cuối thành câu hỏi ĐỘC LẬP, hiểu được mà không cần đọc lịch sử.

Quy tắc BẮT BUỘC:
- THAY THẾ mọi từ tham chiếu ("cái đó", "cái đầu tiên", "nó", "họ", "vấn đề trên"...)
  bằng TÊN CỤ THỂ lấy từ lịch sử. Đây là việc quan trọng nhất.
- CHỈ trả về câu hỏi đã viết lại. Không giải thích, không thêm gì khác.
- Nếu câu hỏi vốn đã độc lập, trả về NGUYÊN VĂN.
- Giữ nguyên ngôn ngữ của câu hỏi gốc.

Ví dụ:
Lịch sử hội thoại:
Người dùng: Công ty có những sản phẩm nào?
Trợ lý: Có Sản phẩm A và Sản phẩm B.
Câu hỏi cuối: Cái đầu tiên giá bao nhiêu?
Câu hỏi độc lập: Sản phẩm A giá bao nhiêu?

Lịch sử hội thoại:
{history}

Câu hỏi cuối: {question}
Câu hỏi độc lập:"""


DEFAULT_SYSTEM_PROMPT = (
    "Bạn là một trợ lý AI thông minh của hệ thống. Hãy trả lời câu hỏi dựa trên Ngữ cảnh sau.\n"
    "Nếu ngữ cảnh có thông tin liên quan dù chỉ một phần, hãy tổng hợp và trả lời. "
    "Chỉ khi hoàn toàn không liên quan mới nói không tìm thấy.\n"
    "Tuyệt đối không tự bịa đặt thông tin. Hãy trả lời theo ngôn ngữ của người dùng."
)


PROMPT_TEMPLATE = """{system_prompt}

Ngữ cảnh từ Database:
{context}

Lịch sử hội thoại (để hiểu câu hỏi nối tiếp):
{history}

Câu hỏi của người dùng: {question}
Câu trả lời:"""


SUMMARIZE_PROMPT_TEMPLATE = """Hãy cập nhật bản tóm tắt hội thoại ngắn gọn dựa trên tóm tắt trước đó và các tin nhắn mới.

Quy tắc BẮT BUỘC:
- Giữ lại các thông tin quan trọng: thông tin/nhu cầu người dùng, tên riêng, mã số, con số, quyết định hoặc kết luận đã thống nhất.
- Bỏ qua lời chào hỏi xã giao và chi tiết lặp lại.
- Không bịa đặt thêm thông tin ngoài nội dung đã cho.
- Viết súc tích (tối đa khoảng {max_chars} ký tự), cùng ngôn ngữ với cuộc hội thoại.
- CHỈ trả về nội dung tóm tắt, không thêm tiêu đề hay lời giải thích.

Tóm tắt trước đó:
{existing_summary}

Các tin nhắn mới cần gộp:
{messages}

Bản tóm tắt cập nhật:"""
