from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from enum import StrEnum

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
WHITESPACE_PATTERN = re.compile(r"\s+")


class EmbeddingStatus(StrEnum):
    SUCCESS = "success"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    input_text: str
    normalized_input: str
    input_hash: str
    vector: tuple[float, ...]
    model_name: str
    model_version: str
    embedding_dim: int
    status: EmbeddingStatus
    error: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.status == EmbeddingStatus.SUCCESS


class DeterministicLocalEmbeddingAdapter:
    """Deterministic lexical hashing adapter for local tests and smoke indexing."""

    def __init__(
        self,
        *,
        model_name: str = "deterministic-local-hash-embedding",
        model_version: str = "v1",
        dimension: int = 1536,
    ) -> None:
        if dimension <= 0:
            raise ValueError("dimension must be positive")
        self.model_name = model_name
        self.model_version = model_version
        self.dimension = dimension

    def embed(self, text: str) -> EmbeddingResult:
        normalized_input = normalize_embedding_input(text)
        input_hash = compute_embedding_input_hash(text)
        tokens = TOKEN_PATTERN.findall(normalized_input)

        if not tokens:
            return EmbeddingResult(
                input_text=text,
                normalized_input=normalized_input,
                input_hash=input_hash,
                vector=(),
                model_name=self.model_name,
                model_version=self.model_version,
                embedding_dim=self.dimension,
                status=EmbeddingStatus.ERROR,
                error="empty_input",
            )

        vector = [0.0] * self.dimension
        for token in tokens:
            digest = hashlib.sha256(
                f"{self.model_name}:{self.model_version}:{token}".encode()
            ).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        magnitude = math.sqrt(sum(value * value for value in vector))
        normalized_vector = tuple(round(value / magnitude, 8) for value in vector)
        return EmbeddingResult(
            input_text=text,
            normalized_input=normalized_input,
            input_hash=input_hash,
            vector=normalized_vector,
            model_name=self.model_name,
            model_version=self.model_version,
            embedding_dim=self.dimension,
            status=EmbeddingStatus.SUCCESS,
        )


def normalize_embedding_input(text: str) -> str:
    return WHITESPACE_PATTERN.sub(" ", text.strip().lower())


def compute_embedding_input_hash(text: str) -> str:
    normalized = normalize_embedding_input(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
