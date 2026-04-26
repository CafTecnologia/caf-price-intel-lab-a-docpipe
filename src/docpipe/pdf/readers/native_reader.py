from __future__ import annotations

from pathlib import Path

import fitz
from pypdf import PdfReader

from docpipe.pdf.models import PDFBlock, PDFDocumentData, PDFPageData


class NativePDFReader:
    SUPPORTED_EXTENSIONS = {".pdf"}

    def supports(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS

    def read(self, file_path: Path) -> PDFDocumentData:
        pdf_reader = PdfReader(str(file_path))
        document = fitz.open(file_path)
        pages: list[PDFPageData] = []
        for page_index, page in enumerate(document, start=1):
            blocks = []
            for block_offset, block in enumerate(page.get_text("blocks"), start=1):
                x0, y0, x1, y1, text, *_ = block
                clean_text = str(text or "").strip()
                if not clean_text:
                    continue
                blocks.append(
                    PDFBlock(
                        page_number=page_index,
                        block_id=f"p{page_index}_b{block_offset}",
                        text=clean_text,
                        bbox=(float(x0), float(y0), float(x1), float(y1)),
                    )
                )
            words = [
                {
                    "x0": float(item[0]),
                    "y0": float(item[1]),
                    "x1": float(item[2]),
                    "y1": float(item[3]),
                    "text": str(item[4]),
                    "block_no": int(item[5]),
                    "line_no": int(item[6]),
                    "word_no": int(item[7]),
                }
                for item in page.get_text("words")
            ]
            pages.append(
                PDFPageData(
                    page_number=page_index,
                    width=float(page.rect.width),
                    height=float(page.rect.height),
                    text=page.get_text("text"),
                    blocks=blocks,
                    words=words,
                )
            )
        stats = file_path.stat()
        metadata = {
            key: str(value)
            for key, value in (pdf_reader.metadata or {}).items()
            if value is not None
        }
        document.close()
        return PDFDocumentData(
            file_name=file_path.name,
            file_path=str(file_path),
            extension=file_path.suffix.lower(),
            size_bytes=stats.st_size,
            page_count=len(pages),
            metadata=metadata,
            pages=pages,
        )
