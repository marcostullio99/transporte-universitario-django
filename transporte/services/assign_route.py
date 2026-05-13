from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import AuditLog, Route, Stop, Student

from .results import OperationResult


def assign_route(
    *,
    student: Student,
    route: Route,
    primary_stop: Stop | None = None,
    performed_by: str = "",
    log_action: bool = True,
) -> OperationResult:
    if primary_stop and primary_stop.route_id != route.id:
        return OperationResult.failure(
            "A parada principal deve pertencer a rota escolhida.",
            status="invalid_stop",
            errors={"primary_stop": ["A parada informada nao pertence a rota."]},
        )

    try:
        with transaction.atomic():
            student.route = route
            student.primary_stop = primary_stop
            student.full_clean()
            student.save()

            if log_action:
                AuditLog.objects.create(
                    entity="Student",
                    object_id=str(student.pk),
                    action=AuditLog.Action.UPDATE,
                    description=(
                        f"Rota do aluno {student.full_name} definida para {route.name}."
                    ),
                    performed_by=performed_by,
                )

            return OperationResult.success(
                "Rota atribuida com sucesso.",
                status="assigned",
                data={"student": student, "route": route, "primary_stop": primary_stop},
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel atribuir a rota.",
            status="validation_error",
            errors=_normalize_validation_error(exc),
        )


def _normalize_validation_error(exc: ValidationError) -> dict[str, list[str]]:
    if hasattr(exc, "message_dict"):
        return {
            field: [str(message) for message in messages]
            for field, messages in exc.message_dict.items()
        }
    return {"__all__": [str(message) for message in exc.messages]}
