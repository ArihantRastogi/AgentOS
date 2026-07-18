"""Agent configuration loaded from environment (injected by platform at deploy time)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class AgentConfig:
    agent_name: str
    capability: str
    kafka_bootstrap: str = "localhost:9092"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    @classmethod
    def from_env(cls) -> AgentConfig:
        return cls(
            agent_name=os.environ["AGENT_NAME"],
            capability=os.environ.get("AGENT_CAPABILITY", "echo"),
            kafka_bootstrap=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"),
            llm_api_key=os.environ.get("LLM_API_KEY", ""),
            llm_base_url=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"),
            llm_model=os.environ.get("LLM_MODEL", "gpt-4o-mini"),
        )
