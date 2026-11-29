from dto.response import StreamEvent


def format_sse(event: StreamEvent) -> str:
    """Đóng gói một sự kiện theo chuẩn Server-Sent Events.

    Khung SSE: mỗi sự kiện là dòng "data: <payload>" và kết thúc bằng MỘT DÒNG TRỐNG.

    Dùng JSON là chủ ý: json escape mọi ký tự xuống dòng bên trong nội dung thành \\n,
    nên chuỗi JSON luôn nằm gọn trên một dòng. Nếu đẩy text thô, một câu trả lời có
    xuống dòng sẽ làm VỠ khung SSE (client tưởng sự kiện đã kết thúc giữa chừng).
    """
    return f"data: {event.model_dump_json(exclude_none=True)}\n\n"
