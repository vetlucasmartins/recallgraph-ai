from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recallgraph_api.models import AgentRun


@dataclass(frozen=True, slots=True)
class AgentRunCreate:
    run_id: UUID
    workflow_name: str
    status: str
    input_payload: dict[str, Any]
    trace_id: str | None = None
    record_metadata: dict[str, Any] | None = None


class AgentRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_started(
        self,
        *,
        run_id: UUID,
        workflow_name: str,
        status: str,
        input_payload: dict[str, Any],
        trace_id: str | None = None,
        record_metadata: dict[str, Any] | None = None,
    ) -> AgentRun:
        agent_run = AgentRun(
            id=run_id,
            workflow_name=workflow_name,
            status=status,
            input_payload=input_payload,
            output_payload={},
            trace_id=trace_id,
            record_metadata=record_metadata or {},
        )
        self._session.add(agent_run)
        await self._session.flush()
        await self._session.refresh(agent_run)
        return agent_run

    async def complete(
        self,
        *,
        run_id: UUID,
        status: str,
        output_payload: dict[str, Any],
    ) -> AgentRun:
        agent_run = await self.get(run_id)
        if agent_run is None:
            raise ValueError(f"agent run not found: {run_id}")

        agent_run.status = status
        agent_run.output_payload = output_payload
        agent_run.completed_at = datetime.now(UTC)
        await self._session.flush()
        await self._session.refresh(agent_run)
        return agent_run

    async def get(self, run_id: UUID) -> AgentRun | None:
        result = await self._session.execute(select(AgentRun).where(AgentRun.id == run_id))
        return result.scalar_one_or_none()
