"""Validation and explicit rejections shared by the gym adapters."""

import math
from typing import Any


class RequestError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def number(data: dict[str, Any], key: str) -> float | int:
    value = data.get(key)
    if type(value) not in (int, float) or abs(value) > 1e308 or not math.isfinite(value):
        raise RequestError(400, f'{key} must be a finite number')
    return value
