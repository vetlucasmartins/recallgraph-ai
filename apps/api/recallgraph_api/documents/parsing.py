from __future__ import annotations

import re
from typing import Protocol

from recallgraph_api.documents.contracts import (
    DocumentFileType,
    DocumentPageText,
    DocumentParseResult,
    DocumentValidationResult,
    ParserStatus,
)


class OcrEngine(Protocol):
    name: str

    def extract_image_text(
        self,
        *,
        original_file_name: str,
        file_type: DocumentFileType,
        content: bytes,
    ) -> list[DocumentPageText]:
        raise NotImplementedError

    def extract_scanned_pdf_text(
        self,
        *,
        original_file_name: str,
        page_count: int | None,
        content: bytes,
    ) -> list[DocumentPageText]:
        raise NotImplementedError


class DeterministicOcrEngine:
    name = "deterministic_ocr_stub"

    def extract_image_text(
        self,
        *,
        original_file_name: str,
        file_type: DocumentFileType,
        content: bytes,
    ) -> list[DocumentPageText]:
        del content
        return [
            DocumentPageText(
                page_number=1,
                text=(
                    f"OCR fallback stub for {original_file_name} "
                    f"({file_type.value}). Real OCR adapter not configured."
                ),
                parser=self.name,
                source_start_offset=None,
                source_end_offset=None,
                metadata={"ocr_engine": self.name, "ocr_status": "stubbed"},
            )
        ]

    def extract_scanned_pdf_text(
        self,
        *,
        original_file_name: str,
        page_count: int | None,
        content: bytes,
    ) -> list[DocumentPageText]:
        del content
        pages = page_count or 1
        return [
            DocumentPageText(
                page_number=page_number,
                text=(
                    f"OCR fallback stub for {original_file_name} page {page_number}. "
                    "Real OCR adapter not configured."
                ),
                parser=self.name,
                source_start_offset=None,
                source_end_offset=None,
                metadata={"ocr_engine": self.name, "ocr_status": "stubbed"},
            )
            for page_number in range(1, pages + 1)
        ]


class SimpleDocumentParser:
    def __init__(self, ocr_engine: OcrEngine | None = None) -> None:
        self._ocr_engine = ocr_engine or DeterministicOcrEngine()

    def parse(
        self,
        *,
        original_file_name: str,
        file_type: DocumentFileType,
        content: bytes,
        validation: DocumentValidationResult,
    ) -> DocumentParseResult:
        if file_type is DocumentFileType.PDF:
            pages = extract_pdf_text_pages(content)
            if pages:
                return DocumentParseResult(
                    status=ParserStatus.PARSED,
                    pages=pages,
                    metadata={"parser": "simple_pdf_text_extractor"},
                )
            return DocumentParseResult(
                status=ParserStatus.OCR_STUBBED,
                pages=self._ocr_engine.extract_scanned_pdf_text(
                    original_file_name=original_file_name,
                    page_count=validation.page_count,
                    content=content,
                ),
                metadata={"parser": self._ocr_engine.name},
            )

        if file_type.is_image:
            return DocumentParseResult(
                status=ParserStatus.OCR_STUBBED,
                pages=self._ocr_engine.extract_image_text(
                    original_file_name=original_file_name,
                    file_type=file_type,
                    content=content,
                ),
                metadata={"parser": self._ocr_engine.name},
            )

        return DocumentParseResult(status=ParserStatus.FAILED, pages=[], metadata={})


def extract_pdf_text_pages(content: bytes) -> list[DocumentPageText]:
    text = content.decode("latin-1", errors="ignore")
    objects = extract_pdf_objects(text)
    pages: list[DocumentPageText] = []

    for _, page_body in objects:
        if re.search(r"/Type\s*/Page\b", page_body) is None:
            continue
        content_ref = re.search(r"/Contents\s+(\d+)\s+\d+\s+R", page_body)
        if content_ref is None:
            continue
        stream_body = find_object_body(objects, content_ref.group(1))
        if stream_body is None:
            continue
        stream_text = extract_stream_text(stream_body)
        page_text = extract_pdf_text_literals(stream_text)
        if page_text:
            pages.append(
                DocumentPageText(
                    page_number=len(pages) + 1,
                    text=page_text,
                    parser="simple_pdf_text_extractor",
                    source_start_offset=0,
                    source_end_offset=len(page_text),
                    metadata={"extraction_method": "pdf_text_literal"},
                )
            )

    if pages:
        return pages

    fallback_text = extract_pdf_text_literals(text)
    if not fallback_text:
        return []
    return [
        DocumentPageText(
            page_number=1,
            text=fallback_text,
            parser="simple_pdf_text_extractor",
            source_start_offset=0,
            source_end_offset=len(fallback_text),
            metadata={"extraction_method": "pdf_text_literal_fallback"},
        )
    ]


def extract_pdf_objects(text: str) -> list[tuple[str, str]]:
    return re.findall(r"(\d+)\s+\d+\s+obj(.*?)endobj", text, flags=re.DOTALL)


def find_object_body(objects: list[tuple[str, str]], object_id: str) -> str | None:
    for candidate_id, body in objects:
        if candidate_id == object_id:
            return body
    return None


def extract_stream_text(object_body: str) -> str:
    stream_match = re.search(r"stream\r?\n?(.*?)\r?\n?endstream", object_body, re.DOTALL)
    return stream_match.group(1) if stream_match else object_body


def extract_pdf_text_literals(stream_text: str) -> str:
    literals: list[str] = []
    literals.extend(
        decode_pdf_literal(match.group(1))
        for match in re.finditer(r"\(((?:\\.|[^\\)])*)\)\s*Tj", stream_text)
    )
    for array_match in re.finditer(r"\[(.*?)\]\s*TJ", stream_text, flags=re.DOTALL):
        literals.extend(
            decode_pdf_literal(match.group(1))
            for match in re.finditer(r"\(((?:\\.|[^\\)])*)\)", array_match.group(1))
        )
    return " ".join(literal.strip() for literal in literals if literal.strip())


def decode_pdf_literal(value: str) -> str:
    decoded: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char != "\\":
            decoded.append(char)
            index += 1
            continue

        index += 1
        if index >= len(value):
            break
        escaped = value[index]
        replacements = {
            "n": "\n",
            "r": "\r",
            "t": "\t",
            "b": "\b",
            "f": "\f",
            "(": "(",
            ")": ")",
            "\\": "\\",
        }
        decoded.append(replacements.get(escaped, escaped))
        index += 1
    return "".join(decoded)

