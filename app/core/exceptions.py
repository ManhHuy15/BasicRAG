class UnsupportedFileError(Exception):
    """Raised when an uploaded file has an unsupported format."""


class EmptyContentError(Exception):
    """Raised when a file is readable but contains no extractable text."""


class FileReadError(Exception):
    """Raised when a file is corrupted or cannot be read."""
