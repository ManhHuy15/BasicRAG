from dto.response import StreamEvent


def format_sse(event: StreamEvent) -> str:
    """Serialize an event as a Server-Sent Events frame.

    SSE framing: each event is a `data: <payload>` line terminated by a blank line.

    JSON is used intentionally because it escapes embedded newlines as `\\n`, keeping
    the payload on a single line. Raw multiline text would break SSE framing.
    """
    return f"data: {event.model_dump_json(exclude_none=True)}\n\n"
