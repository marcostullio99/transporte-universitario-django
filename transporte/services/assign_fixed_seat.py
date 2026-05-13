from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import AuditLog, FixedSeatAssignment, Seat, Student

from .results import OperationResult


def assign_fixed_seat(
    *,
    student: Student,
    seat: Seat,
    start_date: date | None = None,
    end_date=None,
    notes: str = "",
    performed_by: str = "",
) -> OperationResult:
    if student.student_type != Student.StudentType.FIXED:
        return OperationResult.failure(
            "Somente alunos fixos podem receber assento fixo.",
            status="invalid_student_type",
            errors={"student": ["O aluno precisa ser do tipo fixo."]},
        )

    if not seat.is_active:
        return OperationResult.failure(
            "Nao e possivel vincular um assento inativo.",
            status="inactive_seat",
            errors={"seat": ["O assento selecionado esta inativo."]},
        )

    current_assignment = (
        FixedSeatAssignment.objects.filter(student=student, is_active=True)
        .select_related("seat")
        .first()
    )
    seat_assignment = (
        FixedSeatAssignment.objects.filter(seat=seat, is_active=True)
        .select_related("student")
        .first()
    )

    if seat_assignment and seat_assignment.student_id != student.id:
        return OperationResult.failure(
            "O assento informado ja esta ocupado por outro aluno.",
            status="seat_unavailable",
            errors={"seat": [f"O assento {seat.code} ja possui um vinculo ativo."]},
        )

    if current_assignment and current_assignment.seat_id == seat.id:
        return OperationResult.success(
            "O aluno ja possui este assento fixo ativo.",
            status="noop",
            data={"assignment": current_assignment},
        )

    try:
        with transaction.atomic():
            if current_assignment:
                current_assignment.is_active = False
                current_assignment.end_date = start_date or date.today()
                current_assignment.save(update_fields=["is_active", "end_date", "updated_at"])

            assignment = FixedSeatAssignment(
                student=student,
                seat=seat,
                start_date=start_date or date.today(),
                end_date=end_date,
                is_active=True,
                notes=notes,
            )
            assignment.full_clean()
            assignment.save()

            AuditLog.objects.create(
                entity="FixedSeatAssignment",
                object_id=str(assignment.pk),
                action=AuditLog.Action.UPDATE if current_assignment else AuditLog.Action.CREATE,
                description=(
                    f"Assento fixo {seat.code} vinculado ao aluno {student.full_name}."
                ),
                performed_by=performed_by,
            )

            return OperationResult.success(
                "Assento fixo atribuido com sucesso.",
                status="assigned",
                data={"assignment": assignment, "previous_assignment": current_assignment},
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel atribuir o assento fixo.",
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
