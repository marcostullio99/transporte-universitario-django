from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import AuditLog, Student

from .assign_route import assign_route
from .results import OperationResult
from .validate_documents import validate_documents


def renew_student(
    *,
    student: Student,
    institution=None,
    route=None,
    primary_stop=None,
    notes: str = "",
    performed_by: str = "",
) -> OperationResult:
    if not student.pk:
        return OperationResult.failure(
            "Aluno invalido para renovacao.",
            status="invalid_student",
            errors={"student": ["Informe um aluno valido."]},
        )

    documents_result = validate_documents(student=student)
    if not documents_result.ok:
        return OperationResult.failure(
            "Nao foi possivel renovar o aluno porque os documentos estao pendentes.",
            status="documents_invalid",
            errors=documents_result.errors,
            data={"document_validation": documents_result},
        )

    try:
        with transaction.atomic():
            if route is not None:
                route_result = assign_route(
                    student=student,
                    route=route,
                    primary_stop=primary_stop,
                    performed_by=performed_by,
                    log_action=False,
                )
                if not route_result.ok:
                    return route_result
            elif primary_stop is not None:
                if primary_stop.route_id != student.route_id:
                    return OperationResult.failure(
                        "A parada principal deve pertencer a rota atual do aluno.",
                        status="invalid_stop",
                        errors={
                            "primary_stop": [
                                "A parada informada nao pertence a rota atual do aluno."
                            ]
                        },
                    )
                student.primary_stop = primary_stop

            if institution is not None:
                student.institution = institution

            student.status = Student.Status.ACTIVE
            renewal_note = f"Renovado em {date.today():%d/%m/%Y}."
            composed_notes = [student.notes.strip(), renewal_note, notes.strip()]
            student.notes = "\n".join(part for part in composed_notes if part)
            student.full_clean()
            student.save()

            AuditLog.objects.create(
                entity="Student",
                object_id=str(student.pk),
                action=AuditLog.Action.UPDATE,
                description=f"Aluno {student.full_name} renovado.",
                performed_by=performed_by,
            )

            return OperationResult.success(
                "Aluno renovado com sucesso.",
                status="renewed",
                data={
                    "student": student,
                    "document_validation": documents_result,
                },
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel renovar o aluno.",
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
