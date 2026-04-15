"""PDF Processing - Extract text and metadata from PDFs."""

import io
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class PDFMetadata:
    """Metadata extracted from a PDF."""

    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    creator: Optional[str] = None
    producer: Optional[str] = None
    page_count: int = 0
    file_size: int = 0


@dataclass
class PDFPage:
    """A page extracted from a PDF."""

    page_number: int
    text: str
    width: Optional[float] = None
    height: Optional[float] = None


@dataclass
class PDFExtractionResult:
    """Result of PDF extraction."""

    pages: List[PDFPage]
    metadata: PDFMetadata
    full_text: str
    total_chars: int


class PDFProcessor:
    """Process PDF files for text extraction."""

    def __init__(self):
        self._pypdf_available = self._check_pypdf()
        self._pdfplumber_available = self._check_pdfplumber()

    def _check_pypdf(self) -> bool:
        """Check if pypdf is available."""
        try:
            import pypdf

            return True
        except ImportError:
            return False

    def _check_pdfplumber(self) -> bool:
        """Check if pdfplumber is available."""
        try:
            import pdfplumber

            return True
        except ImportError:
            return False

    def extract_text(self, data: bytes) -> PDFExtractionResult:
        """Extract text from PDF bytes."""
        if self._pdfplumber_available:
            return self._extract_with_pdfplumber(data)
        elif self._pypdf_available:
            return self._extract_with_pypdf(data)
        else:
            logger.warning("No PDF library available, returning empty result")
            return PDFExtractionResult(
                pages=[],
                metadata=PDFMetadata(),
                full_text="",
                total_chars=0,
            )

    def _extract_with_pdfplumber(self, data: bytes) -> PDFExtractionResult:
        """Extract text using pdfplumber."""
        import pdfplumber

        pages: List[PDFPage] = []
        metadata = PDFMetadata()
        full_text_parts: List[str] = []

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            metadata.page_count = len(pdf.pages)

            if pdf.metadata:
                metadata.title = pdf.metadata.get("Title")
                metadata.author = pdf.metadata.get("Author")
                metadata.subject = pdf.metadata.get("Subject")
                metadata.creator = pdf.metadata.get("Creator")
                metadata.producer = pdf.metadata.get("Producer")

            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                pages.append(
                    PDFPage(
                        page_number=i + 1,
                        text=text,
                        width=page.width,
                        height=page.height,
                    )
                )
                full_text_parts.append(text)

        metadata.file_size = len(data)
        full_text = "\n\n".join(full_text_parts)

        return PDFExtractionResult(
            pages=pages,
            metadata=metadata,
            full_text=full_text,
            total_chars=len(full_text),
        )

    def _extract_with_pypdf(self, data: bytes) -> PDFExtractionResult:
        """Extract text using pypdf."""
        import pypdf

        pages: List[PDFPage] = []
        metadata = PDFMetadata()
        full_text_parts: List[str] = []

        reader = pypdf.PdfReader(io.BytesIO(data))
        metadata.page_count = len(reader.pages)

        if reader.metadata:
            metadata.title = reader.metadata.get("/Title")
            metadata.author = reader.metadata.get("/Author")
            metadata.subject = reader.metadata.get("/Subject")
            metadata.creator = reader.metadata.get("/Creator")
            metadata.producer = reader.metadata.get("/Producer")

        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append(
                PDFPage(
                    page_number=i + 1,
                    text=text,
                )
            )
            full_text_parts.append(text)

        metadata.file_size = len(data)
        full_text = "\n\n".join(full_text_parts)

        return PDFExtractionResult(
            pages=pages,
            metadata=metadata,
            full_text=full_text,
            total_chars=len(full_text),
        )

    def get_page_count(self, data: bytes) -> int:
        """Get number of pages in PDF."""
        if self._pypdf_available:
            import pypdf

            reader = pypdf.PdfReader(io.BytesIO(data))
            return len(reader.pages)

        result = self.extract_text(data)
        return result.metadata.page_count

    def extract_page(self, data: bytes, page_number: int) -> Optional[PDFPage]:
        """Extract a specific page."""
        result = self.extract_text(data)

        for page in result.pages:
            if page.page_number == page_number:
                return page

        return None

    def get_metadata(self, data: bytes) -> PDFMetadata:
        """Get PDF metadata without full extraction."""
        result = self.extract_text(data)
        return result.metadata

    def is_pdf(self, data: bytes) -> bool:
        """Check if data is a PDF."""
        return data.startswith(b"%PDF")

    def chunk_text(
        self,
        data: bytes,
        chunk_size: int = 4000,
        overlap: int = 200,
    ) -> List[str]:
        """Extract and chunk text for LLM processing."""
        result = self.extract_text(data)

        if not result.full_text:
            return []

        chunks: List[str] = []
        text = result.full_text

        start = 0
        while start < len(text):
            end = start + chunk_size

            if end < len(text):
                last_space = text.rfind(" ", start, end)
                if last_space > start:
                    end = last_space

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - overlap
            if start <= chunks[-1] if chunks else 0:
                start = end

        return chunks
