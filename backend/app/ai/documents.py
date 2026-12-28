"""Validate uploads, read PDF and DOCX text, and split it into chunks."""

import io
import zipfile

from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

MAX_UNZIPPED = 100 * 1024 * 1024
splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)


class InvalidDocument(ValueError):
    pass


def detect_type(file_name: str, data: bytes) -> str:
    """Check the real content too, because a file name can lie."""
    extension = file_name.rsplit(".", 1)[-1].lower()
    if extension == "pdf" and data.startswith(b"%PDF-"):
        return "pdf"
    if extension == "docx" and data.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
                    raise InvalidDocument("This DOCX file is too large when unpacked.")
                if "word/document.xml" in archive.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            pass
    raise InvalidDocument("Only real PDF and DOCX files are accepted.")


def extract_chunks(file_type: str, data: bytes) -> list[tuple[int | None, str]]:
    """Return (page_number, text) pairs. DOCX files have no fixed pages."""
    try:
        if file_type == "pdf":
            pages = [(n, page.extract_text() or "") for n, page in enumerate(PdfReader(io.BytesIO(data)).pages, 1)]
        else:
            document = Document(io.BytesIO(data))
            sections = [[]]
            for paragraph in document.paragraphs:
                if paragraph.style.name.startswith("Heading"):
                    sections.append([])  # a new topic starts, so do not mix it with the last one
                sections[-1].append(paragraph.text)
            sections += [[" | ".join(c.text for c in row.cells) for row in table.rows] for table in document.tables]
            pages = [(None, "\n".join(lines)) for lines in sections]
    except Exception as error:
        raise InvalidDocument("This file is damaged or password protected.") from error
    chunks = [(page, chunk) for page, text in pages for chunk in splitter.split_text(text) if chunk.strip()]
    if not chunks:
        raise InvalidDocument("No readable text found. Scanned images are not supported.")
    return chunks
