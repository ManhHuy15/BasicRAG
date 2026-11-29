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

# Minimum extracted characters on a PDF page to treat it as selectable text;
# pages below this threshold are treated as scanned/image pages and fall back to Tesseract OCR.
_MIN_TEXT_CHARS_PER_PAGE = 20
_OCR_DPI = 200


class FileLoader:
    """File -> list[Document]. Reading only — no chunking.

    Sole responsibility: extract text from files while preserving native format structure
    (Markdown headings, PDF layout). All chunking decisions belong to Chunker.

    Each Document carries a `file_type` metadata field so Chunker knows which strategy to apply.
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
                f"Unsupported file format. Accepted formats: {', '.join(SUPPORTED_EXTENSIONS)}"
            )

        if not docs:
            raise EmptyContentError("No extractable text found in the file.")
        return docs

    def _load_md(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Return raw Markdown intact — Chunker splits by headings."""
        text = file_bytes.decode("utf-8").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "md"})]

    def _load_txt(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Plain text with no structural headings to exploit."""
        text = file_bytes.decode("utf-8").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "txt"})]

    def _load_pdf(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Convert PDF to structured Markdown via PyMuPDF4LLM (preserving tables, layout, headings).

        - Standard text PDFs: exported as continuous Markdown across pages without mid-sentence breaks.
        - Scanned/image pages (< 20 text chars): automatically rendered and processed with Tesseract OCR.
        """
        try:
            pdf = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception as e:
            logger.error(f"Error opening PDF file: {e}")
            raise FileReadError("Unable to read the uploaded PDF file.")

        try:
            total_pages = len(pdf)
            if total_pages == 0:
                raise EmptyContentError("The PDF file contains no pages.")

            scanned_indices = {
                i
                for i, page in enumerate(pdf)
                if len(page.get_text("text").strip()) < _MIN_TEXT_CHARS_PER_PAGE
            }

            if not scanned_indices:
                text = pymupdf4llm.to_markdown(pdf).strip()
            else:
                logger.info(
                    "PDF has %d/%d scanned/image pages; falling back to OCR (%s)",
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
                "No extractable text found in the PDF file (even after OCR)."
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
        """Render a scanned PDF page to an image and extract text with Tesseract OCR."""
        try:
            pix = page.get_pixmap(dpi=_OCR_DPI)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            return self._ocr_image(image)
        except Exception as e:
            logger.error(f"Error running OCR on PDF page {page_num}: {e}")
            raise FileReadError(
                f"Failed to run OCR on page {page_num} of the PDF file."
            )

    def _ocr_image(self, image: Image.Image) -> str:
        return pytesseract.image_to_string(image, lang=self.ocr_lang).strip()

    def _load_image(self, file_bytes: bytes, metadata: dict) -> list[Document]:
        """Extract text from an image using Tesseract OCR (language configured via OCR_LANG)."""
        try:
            image = Image.open(io.BytesIO(file_bytes))
            text = self._ocr_image(image)
        except Exception as e:
            logger.error(f"Error running OCR on image: {e}")
            raise FileReadError("Failed to extract text from the uploaded image.")

        if not text:
            return []
        return [Document(page_content=text, metadata={**metadata, "file_type": "image"})]
