"""Builds the content of budget.json: every call, and the totals."""

from dataclasses import asdict
from typing import Any

from tribunal.agent_run import AgentRun

TOTAL_NAMES = ("input_tokens", "output_tokens", "cost", "duration_seconds")


def build_budget(agent_runs: list[AgentRun]) -> dict[str, Any]:
    calls = [asdict(call) for agent_run in agent_runs for call in agent_run.calls]
    totals = {
        name: build_total([call[name] for call in calls]) for name in TOTAL_NAMES
    }
    return {"calls": calls, "totals": totals}


def build_total(values: list[float | None]) -> dict[str, Any]:
    """Add up the known values, and say if any value is missing."""
    known_values = [value for value in values if value is not None]
    return {
        "value": sum(known_values) if known_values else None,
        "is_partial": len(known_values) < len(values),
    }
