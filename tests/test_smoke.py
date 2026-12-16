import pytest
from pydantic import BaseModel, ValidationError


class Item(BaseModel):
    name: str
    count: int


def test_env_pydantic_valid_payload() -> None:
    item = Item.model_validate({"name": "a", "count": 2})
    assert item.count == 2


def test_env_pydantic_invalid_payload_raises() -> None:
    with pytest.raises(ValidationError):
        Item.model_validate({"name": "a", "count": "not-a-number"})
