"""Unit tests for validation_api ExtensionService."""

from __future__ import annotations

import pytest

from omni.mycompany.validation_api.services.extension_service import ExtensionService


def test_extension_trigger_rejects_unregistered_operations():
    service = ExtensionService()

    with pytest.raises(ValueError, match="no registered operations"):
        service.trigger("custom_operation", {})

    state = service.get_state()
    assert state["last_operation"] == "custom_operation"
    assert state["last_error"]
    assert state["state_version"] == 1
