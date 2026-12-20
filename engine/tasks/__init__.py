"""Shared task contract. An implementation chooses its own input rules and CLI options."""

from collections.abc import Callable
from types import ModuleType
from typing import ClassVar, Protocol

CACHE_BYTES = 2_500_000_000


class Command(Protocol):
    task: ClassVar[str]

    @property
    def load_cli(self) -> Callable[[], ModuleType]: ...

    def validate(self, job: dict, image_count: int, default_steps: int) -> int: ...
    def arguments(self, job: dict) -> list[str]: ...
