"""Tests for app models and validation."""

from __future__ import annotations

import pytest

from agentos.apps.models import ScalingSpec
from agentos.apps.validator import AppValidationError, validate_app


def test_scaling_bounds():
    with pytest.raises(ValueError):
        ScalingSpec(min=3, max=1, initial=2)


def test_validate_minimal_app(minimal_app):
    validate_app(minimal_app)


def test_validate_unknown_invoke(minimal_app):
    minimal_app.spec.orchestrators[0].invokes = ["missing"]
    with pytest.raises(AppValidationError, match="unknown"):
        validate_app(minimal_app)


def test_validate_gateway_orchestrator(minimal_app):
    minimal_app.spec.gateway = {
        "routes": [{"path": "/x", "method": "POST", "orchestrator": "nope", "capability": "ping"}]
    }
    with pytest.raises(AppValidationError, match="orchestrator"):
        validate_app(minimal_app)
