"""BYO-LLM secret management — inject credentials into agent pods."""

from __future__ import annotations

from pydantic import BaseModel, Field, SecretStr


class LLMCredentials(BaseModel):
    api_key: SecretStr
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"


class SecretScope(BaseModel):
    agent_name: str
    deployment_id: str | None = None


class SecretsManager:
    """Stores and retrieves LLM credentials scoped to agents/deployments."""

    def __init__(self) -> None:
        self._secrets: dict[str, LLMCredentials] = {}

    def _key(self, scope: SecretScope) -> str:
        if scope.deployment_id:
            return f"{scope.agent_name}:{scope.deployment_id}"
        return scope.agent_name

    def store(self, scope: SecretScope, creds: LLMCredentials) -> None:
        self._secrets[self._key(scope)] = creds

    def get(self, scope: SecretScope) -> LLMCredentials | None:
        key = self._key(scope)
        if key in self._secrets:
            return self._secrets[key]
        if scope.deployment_id:
            return self._secrets.get(scope.agent_name)
        return None

    def delete(self, scope: SecretScope) -> None:
        self._secrets.pop(self._key(scope), None)

    def env_vars(self, scope: SecretScope) -> dict[str, str]:
        """Return env vars to inject into an agent pod. Never logs secret values."""
        creds = self.get(scope)
        if creds is None:
            return {}
        return {
            "LLM_API_KEY": creds.api_key.get_secret_value(),
            "LLM_BASE_URL": creds.base_url,
            "LLM_MODEL": creds.model,
        }

    def list_scopes(self) -> list[str]:
        return list(self._secrets.keys())
