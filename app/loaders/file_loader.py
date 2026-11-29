import io
import logging

import pymupdf
import pymupdf4llm
import pytesseract
from PIL import Image
from langchain_core.documents import Document

from core.exceptions import EmptyContentError, FileReadError, UnsupportedFileError

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = (".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg")

# Ngưỡng tối thiểu số ký tự trên 1 trang PDF để coi là trang text;
# dưới ngưỡng này sẽ coi là trang scan/ảnh và tự động fallback sang Tesseract OCR.
_MIN_TEXT_CHARS_PER_PAGE = 20
_OCR_DPI = 200


class FileLoader:
    """File → List[Document]. CHỈ đọc, không cắt.

    Nhiệm vụ duy nhất: bóc chữ ra khỏi file và giữ nguyên những gì định dạng cho sẵn
    (PDF cho các trang, markdown cho text thô). Mọi quyết định CẮT thuộc về Chunker.

    Mỗi Document mang metadata "file_type" để Chunker biết áp chiến lược nào.
    """

    def __init__(self, ocr_lang: str = "vie+eng"):
        self.ocr_lang = ocr_lang

    def load(self, filename: str, file_bytes: bytes, metadata: dict) -> list[Document]:
        name = filename.lower()

        if name.endswith(".md"):
            docs = self._load_md(file_bytes, metadata)
        elif name.endswith(".txt"):
            docs = self._load_txt(file_bytes, metadata)
        elif name.endswith(".pdf"):
            docs = self._load_pdf(file_bytes, metadata)
        elif name.endswith((".png", ".jpg", ".jpeg")):
            docs = self._load_image(file_bytes, metadata)
        else:
            raise UnsupportedFileError(
                f"Định dạng không hỗ trợ. Chỉ nhận: {', '.join(SUPPORTED_EXTENSIONS)}"
            )

        if not docs:
            raise EmptyContentError("Không tìm thấy nội dung chữ nào trong file.")
        return docs

    def _load_md(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Trả markdown thô nguyên vẹn — Chunker sẽ cắt theo heading."""
        text = file_bytes.decode("utf-8").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "md"})]

    def _load_txt(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Văn bản thuần, không có cấu trúc để khai thác."""
        text = file_bytes.decode("utf-8").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "txt"})]

    def _load_pdf(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Chuyển PDF sang Markdown có cấu trúc bằng PyMuPDF4LLM (giữ bảng, layout, heading).

        - Tài liệu text bình thường: xuất Markdown liền mạch toàn file, không đứt đoạn giữa 2 trang.
        - Trang scan/ảnh (ít hơn 20 ký tự text): tự động render trang và chạy Tesseract OCR.
        """
        try:
            pdf = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            logger.error(f"Lỗi khi mở file PDF: {e}")
            raise FileReadError("Không thể đọc nội dung file PDF này.")

        try:
            total_pages = len(pdf)
            if total_pages == 0:
                raise EmptyContentError("File PDF không có trang nào.")

            scanned_indices = {
                i
                for i, page in enumerate(pdf)
                if len(page.get_text("text").strip()) < _MIN_TEXT_CHARS_PER_PAGE
            }

            if not scanned_indices:
                text = pymupdf4llm.to_markdown(pdf).strip()
            else:
                logger.info(
                    "PDF co %d/%d trang dang scan/anh, bat fallback OCR (%s)",
                    len(scanned_indices),
                    total_pages,
                    self.ocr_lang,
                )
                parts: list[str] = []
                for i in range(total_pages):
                    if i in scanned_indices:
                        page_text = self._ocr_pdf_page(pdf[i], i + 1)
                    else:
                        page_text = pymupdf4llm.to_markdown(pdf, pages=[i]).strip()
                    if page_text:
                        parts.append(page_text)
                text = "\n\n".join(parts).strip()
        finally:
            pdf.close()

        if not text:
            raise EmptyContentError(
                "Không tìm thấy nội dung chữ nào trong file PDF (kể cả sau khi OCR)."
            )

        return [
            Document(
                page_content=text,
                metadata={
                    **metadata,
                    "file_type": "pdf_md",
                    "total_pages": total_pages,
                },
            )
        ]

    def _ocr_pdf_page(self, page: pymupdf.Page, page_num: int) -> str:
        """Render một trang PDF scan thành ảnh và bóc chữ bằng Tesseract OCR."""
        try:
            pix = page.get_pixmap(dpi=_OCR_DPI)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            return self._ocr_image(image)
        except Exception as e:
            logger.error(f"Lỗi khi chạy OCR trang PDF {page_num}: {e}")
            raise FileReadError(
                f"Không thể nhận diện chữ (OCR) từ trang {page_num} của file PDF."
            )

    def _ocr_image(self, image: Image.Image) -> str:
        return pytesseract.image_to_string(image, lang=self.ocr_lang).strip()

    def _load_image(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Bóc chữ từ ảnh bằng Tesseract OCR (ngôn ngữ cấu hình qua OCR_LANG)."""
        try:
            image = Image.open(io.BytesIO(file_bytes))
            text = self._ocr_image(image)
        except Exception as e:
            logger.error(f"Lỗi khi chạy OCR hình ảnh: {e}")
            raise FileReadError("Không thể nhận diện chữ từ hình ảnh này.")

        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "image"})]
