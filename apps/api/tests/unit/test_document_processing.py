from datetime import UTC, datetime
from pathlib import Path

import pytest

from recallgraph_api.documents.chunking import build_document_chunks
from recallgraph_api.documents.contracts import (
    DocumentFileType,
    DocumentPageText,
    ParserStatus,
)
from recallgraph_api.documents.processing import DocumentProcessingService
from recallgraph_api.documents.storage import InMemoryObjectStore
from recallgraph_api.documents.validation import (
    DocumentValidationError,
    build_upload_object_uri,
    compute_content_hash,
    validate_uploaded_file,
)

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "documents"
RETRIEVED_AT = datetime(2026, 7, 2, 12, 0, tzinfo=UTC)
SAMPLE_PDF = (FIXTURE_DIR / "sample_recall_notice.pdf").read_bytes()


def test_upload_validation_accepts_supported_file_types() -> None:
    cases = [
        ("notice.pdf", "application/pdf", SAMPLE_PDF, DocumentFileType.PDF),
        ("label.png", "image/png", b"\x89PNG\r\n\x1a\nlocal-test", DocumentFileType.PNG),
        ("label.jpg", "image/jpeg", b"\xff\xd8\xff\xe0local-test", DocumentFileType.JPG),
        ("label.jpeg", "image/jpeg", b"\xff\xd8\xff\xe0local-test", DocumentFileType.JPEG),
        ("label.tiff", "image/tiff", b"II*\x00local-test", DocumentFileType.TIFF),
    ]

    for file_name, content_type, content, expected_file_type in cases:
        validation = validate_uploaded_file(
            original_file_name=file_name,
            content_type=content_type,
            content=content,
        )

        assert validation.accepted is True
        assert validation.file_type == expected_file_type
        assert validation.byte_size == len(content)


def test_upload_validation_rejects_unsupported_files() -> None:
    with pytest.raises(DocumentValidationError) as exc_info:
        validate_uploaded_file(
            original_file_name="notes.txt",
            content_type="text/plain",
            content=b"not a supported upload",
        )

    assert exc_info.value.reason == "unsupported_file_type"


def test_content_hash_and_object_uri_are_stable() -> None:
    content_hash = compute_content_hash(b"example upload")

    object_uri = build_upload_object_uri(
        bucket="recallgraph-raw",
        file_type=DocumentFileType.PDF,
        retrieved_at=RETRIEVED_AT,
        content_hash=content_hash,
    )

    assert content_hash == (
        "0957bdf3d5f80717555299483d807254887b9523f9ae3fe07968a67172172bcc"
    )
    assert object_uri == f"s3://recallgraph-raw/upload/2026/07/02/{content_hash}.pdf"


def test_pdf_fixture_processing_extracts_page_text_and_chunks() -> None:
    object_store = InMemoryObjectStore()
    service = DocumentProcessingService(object_store=object_store)

    processed = service.process_upload(
        original_file_name="sample_recall_notice.pdf",
        content_type="application/pdf",
        content=SAMPLE_PDF,
        retrieved_at=RETRIEVED_AT,
    )

    assert processed.parser_status == ParserStatus.PARSED
    assert processed.validation.file_type == DocumentFileType.PDF
    assert processed.validation.page_count == 2
    assert [page.page_number for page in processed.pages] == [1, 2]
    assert "Battery overheating" in processed.pages[0].text
    assert "replacement guidance" in processed.pages[1].text
    assert len(processed.chunks) == 2
    assert processed.object_uri in object_store.objects
    assert object_store.objects[processed.object_uri].content == SAMPLE_PDF


def test_image_upload_uses_deterministic_ocr_fallback_contract() -> None:
    object_store = InMemoryObjectStore()
    service = DocumentProcessingService(object_store=object_store)

    processed = service.process_upload(
        original_file_name="sample-label.png",
        content_type="image/png",
        content=b"\x89PNG\r\n\x1a\nlocal-test",
        retrieved_at=RETRIEVED_AT,
    )

    assert processed.parser_status == ParserStatus.OCR_STUBBED
    assert processed.pages[0].parser == "deterministic_ocr_stub"
    assert processed.pages[0].page_number == 1
    assert "sample-label.png" in processed.pages[0].text
    assert processed.chunks[0].metadata["parser"] == "deterministic_ocr_stub"


def test_document_chunk_generation_preserves_offsets_and_keys_are_stable() -> None:
    pages = [
        DocumentPageText(
            page_number=1,
            text="First paragraph about a recall.\n\nSecond paragraph with hazard details.",
            parser="fixture",
            source_start_offset=0,
            source_end_offset=70,
            metadata={"fixture": True},
        )
    ]

    first_chunks = build_document_chunks(content_hash="a" * 64, pages=pages, max_chars=80)
    second_chunks = build_document_chunks(content_hash="a" * 64, pages=pages, max_chars=80)

    assert [chunk.chunk_key for chunk in first_chunks] == [
        chunk.chunk_key for chunk in second_chunks
    ]
    assert first_chunks[0].page_number == 1
    assert first_chunks[0].source_start_offset == 0
    assert first_chunks[0].source_end_offset == 70
    assert first_chunks[0].metadata["page_number"] == 1
    assert first_chunks[0].metadata["source_start_offset"] == 0
