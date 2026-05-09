"""
Resume Parser - Extracts text and structured data from PDF/DOCX resumes
"""
import io
import PyPDF2
import docx
from pathlib import Path
from loguru import logger


class ResumeParser:
    """Parses resume files (PDF or DOCX) and extracts text content."""

    def parse(self, file_bytes: bytes, filename: str) -> str:
        """Parse resume file and return extracted text."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            return self._parse_pdf(file_bytes)
        elif ext in (".doc", ".docx"):
            return self._parse_docx(file_bytes)
        else:
            # Try plain text
            try:
                return file_bytes.decode("utf-8")
            except Exception:
                raise ValueError(f"Unsupported file format: {ext}")

    def _parse_pdf(self, file_bytes: bytes) -> str:
        logger.info("Parsing PDF resume...")
        text_parts = []
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        result = "\n".join(text_parts)
        logger.info(f"Extracted {len(result)} characters from PDF")
        return result

    def _parse_docx(self, file_bytes: bytes) -> str:
        logger.info("Parsing DOCX resume...")
        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        result = "\n".join(paragraphs)
        logger.info(f"Extracted {len(result)} characters from DOCX")
        return result