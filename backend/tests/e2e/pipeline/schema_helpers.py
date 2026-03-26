"""Schema validation helpers for pipeline e2e tests."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


def validate_schema[T: BaseModel](resp: Any, model: type[T], expected_status: int = 200) -> T:
    """Assert status code and validate response JSON against a Pydantic model.

    Returns the validated model instance for further assertions.
    """
    assert resp.status_code == expected_status, (
        f"Expected {expected_status}, got {resp.status_code}: {resp.text}"
    )
    return model.model_validate(resp.json())
