from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class OperationResult:
    ok: bool
    status: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    errors: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def success(
        cls,
        message: str,
        *,
        status: str = "success",
        data: dict[str, Any] | None = None,
    ) -> "OperationResult":
        return cls(
            ok=True,
            status=status,
            message=message,
            data=data or {},
            errors={},
        )

    @classmethod
    def failure(
        cls,
        message: str,
        *,
        status: str = "error",
        errors: dict[str, list[str]] | None = None,
        data: dict[str, Any] | None = None,
    ) -> "OperationResult":
        return cls(
            ok=False,
            status=status,
            message=message,
            data=data or {},
            errors=errors or {},
        )
