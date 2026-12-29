"""Central, explicit Astra model execution for newsroom agents.

No network call occurs until execute() is called. Credentials remain in the
environment; never log source material or credentials here.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional

ASTRA_MODEL = "gpt-6.3-astra"
EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})


@dataclass(frozen=True)
class AgentModelConfig:
    model: str = ASTRA_MODEL
    reasoning_effort: str = "high"
    max_output_tokens: int = 8192
    timeout_seconds: float = 120.0

    def __post_init__(self) -> None:
        if self.model != ASTRA_MODEL:
            raise ValueError("All Astra agents must use " + ASTRA_MODEL)
        if self.reasoning_effort not in EFFORTS:
            raise ValueError("Invalid reasoning effort")
        if not 1 <= self.max_output_tokens <= 128000:
            raise ValueError("Invalid output token budget")
        if not 0 < self.timeout_seconds <= 600:
            raise ValueError("Invalid timeout")

    @classmethod
    def from_env(cls) -> AgentModelConfig:
        return cls(
            model=os.getenv("CODEX_ASTRA_MODEL", ASTRA_MODEL),
            reasoning_effort=os.getenv("CODEX_REASONING_EFFORT", "high"),
            max_output_tokens=int(os.getenv("CODEX_MAX_OUTPUT_TOKENS", "8192")),
            timeout_seconds=float(os.getenv("CODEX_MODEL_TIMEOUT", "120")),
        )


class AstraExecutor:
    """Inject a client for tests; create the official SDK client lazily."""

    def __init__(self, config: Optional[AgentModelConfig] = None, client: Any = None):
        self.config = config or AgentModelConfig.from_env()
        self._client = client

    def execute(self, *, instructions: str, task: str) -> dict[str, Any]:
        if not instructions.strip() or not task.strip():
            raise ValueError("Instructions and task are required")
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(timeout=self.config.timeout_seconds, max_retries=2)
        response = self._client.responses.create(
            model=self.config.model,
            instructions=instructions,
            input=task,
            reasoning={"effort": self.config.reasoning_effort},
            max_output_tokens=self.config.max_output_tokens,
            store=False,
        )
        if response.status != "completed" or not response.output_text:
            raise RuntimeError("Model did not produce a complete text response")
        return {
            "model": response.model,
            "response_id": response.id,
            "text": response.output_text,
            "usage": response.usage.model_dump() if response.usage else None,
        }
