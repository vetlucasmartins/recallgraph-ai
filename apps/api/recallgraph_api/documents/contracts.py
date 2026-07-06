from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class DocumentFileType(StrEnum):
    PDF = "pdf"
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    TIFF = "tiff"

    @property
    def extension(self) -> str:
        return self.value

    @property
    def mime_type(self) -> str:
        if self is DocumentFileType.PDF:
            return "application/pdf"
        if self is DocumentFileType.PNG:
            return "image/png"
        if self in {DocumentFileType.JPG, DocumentFileType.JPEG}:
            return "image/jpeg"
        return "image/tiff"

    @property
    def is_image(self) -> bool:
        return self in {
            DocumentFileType.PNG,
            DocumentFileType.JPG,
            DocumentFileType.JPEG,
            DocumentFileType.TIFF,
        }


class ParserStatus(StrEnum):
    PARSED = "parsed"
    OCR_STUBBED = "ocr_stubbed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class DocumentValidationResult:
    accepted: bool
    file_type: DocumentFileType | None
    original_file_name: str
    content_type: str
    byte_size: int
    reason: str | None = None
    page_count: int | None = None
    image_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DocumentPageText:
    page_number: int
    text: str
    parser: str
    source_start_offset: int | None = None
    source_end_offset: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DocumentChunkData:
    chunk_key: str
    text: str
    page_number: int | None
    source_start_offset: int | None
    source_end_offset: int | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DocumentParseResult:
    status: ParserStatus
    pages: list[DocumentPageText]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProcessedDocumentUpload:
    original_file_name: str
    accepted_file_type: DocumentFileType
    content_type: str
    byte_size: int
    content_hash: str
    object_uri: str
    retrieved_at: datetime
    validation: DocumentValidationResult
    parser_status: ParserStatus
    pages: list[DocumentPageText]
    chunks: list[DocumentChunkData]
    metadata: dict[str, Any] = field(default_factory=dict)
