"""Config of scope edit by chat (specs/features/scope/scope-edit-chat.md §10 item 15 · AC-config).

Interfaces these tests expect: `GuardsConfig.max_topic_name_chars` and
`GuardsConfig.max_scope_reason_chars` in app/settings.py, both ≥ 1, from config/ai.yaml.
"""

import pytest
from pydantic import ValidationError

from app.settings import GuardsConfig, get_settings


def test_SM06_scope_edit_caps_load_from_config() -> None:
    guards = get_settings().ai.guards
    assert guards.max_topic_name_chars >= 1
    assert guards.max_scope_reason_chars >= 1


@pytest.mark.parametrize("key", ["max_topic_name_chars", "max_scope_reason_chars"])
def test_SM06_scope_edit_caps_must_be_positive(key) -> None:
    assert key in GuardsConfig.model_fields  # not refused only for being an unknown key
    data = get_settings().ai.guards.model_dump() | {key: 0}
    with pytest.raises(ValidationError):
        GuardsConfig.model_validate(data)
