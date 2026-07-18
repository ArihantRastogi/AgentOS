"""Unit tests for secrets manager."""

from pydantic import SecretStr

from agentos.secrets.manager import LLMCredentials, SecretScope, SecretsManager


def test_store_and_retrieve():
    mgr = SecretsManager()
    scope = SecretScope(agent_name="summarizer")
    creds = LLMCredentials(api_key=SecretStr("sk-test"), model="gpt-4o-mini")
    mgr.store(scope, creds)
    retrieved = mgr.get(scope)
    assert retrieved is not None
    assert retrieved.model == "gpt-4o-mini"


def test_deployment_scope_fallback():
    mgr = SecretsManager()
    agent_scope = SecretScope(agent_name="summarizer")
    mgr.store(agent_scope, LLMCredentials(api_key=SecretStr("sk-agent")))
    dep_scope = SecretScope(agent_name="summarizer", deployment_id="dep_001")
    assert mgr.get(dep_scope) is not None


def test_env_vars_never_empty_key():
    mgr = SecretsManager()
    scope = SecretScope(agent_name="echo")
    creds = LLMCredentials(api_key=SecretStr("sk-secret123"))
    mgr.store(scope, creds)
    env = mgr.env_vars(scope)
    assert env["LLM_API_KEY"] == "sk-secret123"
    assert "LLM_MODEL" in env


def test_delete():
    mgr = SecretsManager()
    scope = SecretScope(agent_name="echo")
    mgr.store(scope, LLMCredentials(api_key=SecretStr("sk-test")))
    mgr.delete(scope)
    assert mgr.get(scope) is None
