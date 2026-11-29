class UnsupportedFileError(Exception):
    """File không thuộc định dạng được hỗ trợ."""


class EmptyContentError(Exception):
    """Đọc được file nhưng không bóc tách được nội dung chữ nào."""


class FileReadError(Exception):
    """File hỏng hoặc không đọc được."""
