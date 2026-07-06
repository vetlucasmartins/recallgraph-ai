from __future__ import annotations

import hashlib
import re

from recallgraph_api.documents.contracts import DocumentChunkData, DocumentPageText


def build_document_chunks(
    *,
    content_hash: str,
    pages: list[DocumentPageText],
    max_chars: int = 900,
) -> list[DocumentChunkData]:
    chunks: list[DocumentChunkData] = []
    for page in pages:
        page_text = normalize_text(page.text)
        if not page_text:
            continue

        page_parts = split_text(page_text, max_chars=max_chars)
        cursor = 0
        for index, part in enumerate(page_parts, start=1):
            start_offset = page.text.find(part, cursor)
            if start_offset == -1:
                start_offset = page.source_start_offset
                end_offset = page.source_end_offset
            else:
                end_offset = start_offset + len(part)
                cursor = end_offset

            chunk_key = build_chunk_key(
                content_hash=content_hash,
                page_number=page.page_number,
                index=index,
                text=part,
            )
            chunks.append(
                DocumentChunkData(
                    chunk_key=chunk_key,
                    text=part,
                    page_number=page.page_number,
                    source_start_offset=start_offset,
                    source_end_offset=end_offset,
                    metadata={
                        **page.metadata,
                        "page_number": page.page_number,
                        "parser": page.parser,
                        "source_start_offset": start_offset,
                        "source_end_offset": end_offset,
                        "text_trust": "untrusted_upload",
                    },
                )
            )
    return chunks


def normalize_text(text: str) -> str:
    paragraphs = [re.sub(r"[ \t]+", " ", part.strip()) for part in text.split("\n\n")]
    return "\n\n".join(part for part in paragraphs if part)


def split_text(text: str, *, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        candidate = paragraph if not current else f"{current}\n\n{paragraph}"
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        chunks.extend(split_long_text(paragraph, max_chars=max_chars))
        current = ""
    if current:
        chunks.append(current)
    return chunks


def split_long_text(text: str, *, max_chars: int) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    current_words: list[str] = []
    current_len = 0
    for word in words:
        projected_len = current_len + len(word) + int(bool(current_words))
        if current_words and projected_len > max_chars:
            chunks.append(" ".join(current_words))
            current_words = [word]
            current_len = len(word)
            continue
        current_words.append(word)
        current_len = projected_len
    if current_words:
        chunks.append(" ".join(current_words))
    return chunks


def build_chunk_key(*, content_hash: str, page_number: int, index: int, text: str) -> str:
    digest = hashlib.sha256(f"{content_hash}:{page_number}:{index}:{text}".encode()).hexdigest()
    return f"p{page_number:04d}-c{index:04d}-{digest[:16]}"

