from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.models import EvalResult


@dataclass(frozen=True, slots=True)
class EvalHistoryRecord:
    eval_run_id: str
    dataset_version: str
    metric_name: str
    metric_value: float
    pass_fail: bool
    git_sha: str | None = None
    prompt_version: str | None = None
    model_version: str | None = None
    retriever_version: str | None = None
    trace_url: str | None = None
    record_metadata: dict[str, Any] | None = None


class EvalHistoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record_metric(self, record: EvalHistoryRecord) -> EvalResult:
        result = EvalResult(
            eval_run_id=record.eval_run_id,
            git_sha=record.git_sha,
            dataset_version=record.dataset_version,
            prompt_version=record.prompt_version,
            model_version=record.model_version,
            retriever_version=record.retriever_version,
            metric_name=record.metric_name,
            metric_value=record.metric_value,
            pass_fail=record.pass_fail,
            trace_url=record.trace_url,
            record_metadata=record.record_metadata or {},
        )
        self._session.add(result)
        await self._session.flush()
        await self._session.refresh(result)
        return result

    async def list_recent(self, *, limit: int = 20) -> list[EvalResult]:
        if limit <= 0:
            raise ValueError("limit must be positive")
        statement = select(EvalResult).order_by(desc(EvalResult.created_at)).limit(limit)
        rows = await self._session.scalars(statement)
        return list(rows)
