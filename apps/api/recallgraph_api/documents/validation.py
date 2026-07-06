from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import PurePath

from recallgraph_api.documents.contracts import DocumentFileType, DocumentValidationResult

MAX_PDF_BYTES = 25 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_IMAGE_COUNT = 1

_SUPPORTED_SUFFIXES = {
    ".pdf": DocumentFileType.PDF,
    ".png": DocumentFileType.PNG,
    ".jpg": DocumentFileType.JPG,
    ".jpeg": DocumentFileType.JPEG,
    ".tif": DocumentFileType.TIFF,
    ".tiff": DocumentFileType.TIFF,
}


class DocumentValidationError(ValueError):
    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def compute_content_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sanitize_file_name(original_file_name: str) -> str:
    file_name = PurePath(original_file_name).name.strip()
    if not file_name:
        raise DocumentValidationError("blank_file_name", "Uploaded file name must not be blank.")
    return file_name


def validate_uploaded_file(
    *,
    original_file_name: str,
    content_type: str,
    content: bytes,
) -> DocumentValidationResult:
    file_name = sanitize_file_name(original_file_name)
    file_type = detect_file_type(file_name=file_name, content_type=content_type, content=content)
    byte_size = len(content)

    if byte_size == 0:
        raise DocumentValidationError("empty_file", "Uploaded file must not be empty.")
    if file_type is None:
        raise DocumentValidationError("unsupported_file_type", "Unsupported upload file type.")

    page_count: int | None = None
    image_count: int | None = None
    if file_type is DocumentFileType.PDF:
        if byte_size > MAX_PDF_BYTES:
            raise DocumentValidationError("file_too_large", "PDF uploads must be 25 MB or smaller.")
        page_count = count_pdf_pages(content)
        if page_count is not None and page_count > MAX_PDF_PAGES:
            raise DocumentValidationError(
                "too_many_pages",
                "PDF uploads must be 100 pages or fewer.",
            )
    else:
        if byte_size > MAX_IMAGE_BYTES:
            raise DocumentValidationError(
                "file_too_large",
                "Image uploads must be 10 MB or smaller.",
            )
        image_count = 1
        if image_count > MAX_IMAGE_COUNT:
            raise DocumentValidationError(
                "too_many_images",
                "Image uploads must contain one image.",
            )

    return DocumentValidationResult(
        accepted=True,
        file_type=file_type,
        original_file_name=file_name,
        content_type=file_type.mime_type,
        byte_size=byte_size,
        page_count=page_count,
        image_count=image_count,
        metadata={
            "max_pdf_bytes": MAX_PDF_BYTES,
            "max_image_bytes": MAX_IMAGE_BYTES,
            "max_pdf_pages": MAX_PDF_PAGES,
        },
    )


def detect_file_type(
    *,
    file_name: str,
    content_type: str,
    content: bytes,
) -> DocumentFileType | None:
    suffix_type = _SUPPORTED_SUFFIXES.get(PurePath(file_name).suffix.lower())
    magic_type = detect_magic_file_type(content)
    normalized_content_type = content_type.lower().strip()

    if magic_type is not None:
        if suffix_type in {DocumentFileType.JPG, DocumentFileType.JPEG} and magic_type in {
            DocumentFileType.JPG,
            DocumentFileType.JPEG,
        }:
            return suffix_type
        if suffix_type is None or suffix_type == magic_type:
            return magic_type
        if magic_type is DocumentFileType.TIFF and suffix_type is DocumentFileType.TIFF:
            return suffix_type
        return None

    if suffix_type is None:
        return None
    if normalized_content_type and normalized_content_type != suffix_type.mime_type:
        return None
    return suffix_type


def detect_magic_file_type(content: bytes) -> DocumentFileType | None:
    if content.startswith(b"%PDF-"):
        return DocumentFileType.PDF
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return DocumentFileType.PNG
    if content.startswith(b"\xff\xd8\xff"):
        return DocumentFileType.JPG
    if content.startswith((b"II*\x00", b"MM\x00*")):
        return DocumentFileType.TIFF
    return None


def count_pdf_pages(content: bytes) -> int | None:
    text = content.decode("latin-1", errors="ignore")
    page_count = len(re.findall(r"/Type\s*/Page\b", text))
    return page_count or None


def build_upload_object_uri(
    *,
    bucket: str,
    file_type: DocumentFileType,
    retrieved_at: datetime,
    content_hash: str,
) -> str:
    return (
        f"s3://{bucket}/upload/{retrieved_at:%Y/%m/%d}/"
        f"{content_hash}.{file_type.extension}"
    )
