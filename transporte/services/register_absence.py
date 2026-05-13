from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import Absence, AuditLog, Student

from .results import OperationResult


def register_absence(
    *,
    student: Student,
    absence_date: date,
    reason: str = "",
    release_seat: bool = True,
    performed_by: str = "",
) -> OperationResult:
    if student.student_type != Student.StudentType.FIXED:
        return OperationResult.failure(
            "Somente alunos fixos podem registrar ausencia.",
            status="invalid_student_type",
            errors={"student": ["A ausencia diaria se aplica apenas a alunos fixos."]},
        )

    if Absence.objects.filter(student=student, date=absence_date).exists():
        return OperationResult.failure(
            "Ja existe ausencia registrada para este aluno nesta data.",
            status="duplicate_absence",
            errors={"date": ["A ausencia desta data ja foi registrada."]},
        )

    try:
        with transaction.atomic():
            absence = Absence(
                student=student,
                date=absence_date,
                status=Absence.Status.REPORTED,
                release_seat=release_seat,
                reason=reason,
            )
            absence.full_clean()
            absence.save()

            AuditLog.objects.create(
                entity="Absence",
                object_id=str(absence.pk),
                action=AuditLog.Action.CREATE,
                description=(
                    f"Ausencia registrada para {student.full_name} em {absence_date:%d/%m/%Y}."
                ),
                performed_by=performed_by,
            )

            return OperationResult.success(
                "Ausencia registrada com sucesso.",
                status="created",
                data={"absence": absence},
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel registrar a ausencia.",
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
