from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import (
    Absence,
    AuditLog,
    DailyBooking,
    FixedSeatAssignment,
    Route,
    Seat,
    Student,
)

from .results import OperationResult


def reserve_sporadic_seat(
    *,
    student: Student,
    booking_date: date,
    route: Route,
    seat: Seat | None = None,
    notes: str = "",
    performed_by: str = "",
) -> OperationResult:
    if student.student_type != Student.StudentType.OCCASIONAL:
        return OperationResult.failure(
            "A reserva esporadica esta disponivel apenas para alunos esporadicos.",
            status="invalid_student_type",
            errors={"student": ["O aluno precisa ser do tipo esporadico."]},
        )

    if student.status != Student.Status.ACTIVE:
        return OperationResult.failure(
            "Apenas alunos ativos podem reservar assentos.",
            status="inactive_student",
            errors={"student": ["O aluno informado esta inativo."]},
        )

    if not student.is_approved:
        return OperationResult.failure(
            "Apenas alunos aprovados podem reservar assentos.",
            status="student_not_approved",
            errors={"student": ["O aluno informado ainda nao esta aprovado."]},
        )

    if student.route_id != route.id:
        return OperationResult.failure(
            "A rota informada precisa ser a mesma rota vinculada ao aluno.",
            status="invalid_route",
            errors={"route": ["A rota informada nao pertence ao aluno selecionado."]},
        )

    if DailyBooking.objects.filter(
        student=student,
        date=booking_date,
        status__in=[DailyBooking.Status.BOOKED, DailyBooking.Status.USED],
    ).exists():
        return OperationResult.failure(
            "O aluno ja possui uma reserva ativa nesta data.",
            status="duplicate_booking",
            errors={"date": ["Ja existe uma reserva ativa para este aluno."]},
        )

    available_seats, released_seat_ids = get_daily_available_seats(
        route=route,
        booking_date=booking_date,
    )
    if seat is None:
        seat = available_seats.first()

    if seat is None:
        return OperationResult.failure(
            "Nao ha assentos disponiveis para esta data.",
            status="no_seats_available",
            errors={"seat": ["Nenhum assento esta disponivel."]},
        )

    if not available_seats.filter(pk=seat.pk).exists():
        return OperationResult.failure(
            "O assento selecionado nao esta disponivel para reserva.",
            status="seat_unavailable",
            errors={"seat": [f"O assento {seat.code} nao esta disponivel."]},
        )

    booking_type = (
        DailyBooking.BookingType.RELEASED
        if seat.pk in released_seat_ids
        else DailyBooking.BookingType.FREE
    )

    try:
        with transaction.atomic():
            booking = DailyBooking(
                student=student,
                seat=seat,
                route=route,
                date=booking_date,
                booking_type=booking_type,
                status=DailyBooking.Status.BOOKED,
                notes=notes,
            )
            booking.full_clean()
            booking.save()

            AuditLog.objects.create(
                entity="DailyBooking",
                object_id=str(booking.pk),
                action=AuditLog.Action.BOOKING,
                description=(
                    f"Reserva esporadica criada para {student.full_name} no assento {seat.code} "
                    f"em {booking_date:%d/%m/%Y}."
                ),
                performed_by=performed_by,
            )

            return OperationResult.success(
                "Reserva esporadica realizada com sucesso.",
                status="booked",
                data={
                    "booking": booking,
                    "booking_type": booking_type,
                    "route": route,
                },
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel realizar a reserva esporadica.",
            status="validation_error",
            errors=_normalize_validation_error(exc),
        )


def cancel_sporadic_booking(
    *,
    booking: DailyBooking,
    performed_by: str = "",
) -> OperationResult:
    if booking.status == DailyBooking.Status.CANCELLED:
        return OperationResult.success(
            "A reserva ja estava cancelada.",
            status="noop",
            data={"booking": booking},
        )

    booking.status = DailyBooking.Status.CANCELLED
    booking.full_clean()
    booking.save(update_fields=["status", "updated_at"])

    AuditLog.objects.create(
        entity="DailyBooking",
        object_id=str(booking.pk),
        action=AuditLog.Action.CANCELLATION,
        description=(
            f"Reserva do aluno {booking.student.full_name} no assento {booking.seat.code} "
            f"em {booking.date:%d/%m/%Y} foi cancelada."
        ),
        performed_by=performed_by,
    )

    return OperationResult.success(
        "Reserva cancelada com sucesso.",
        status="cancelled",
        data={"booking": booking},
    )


def get_daily_available_seats(*, route: Route, booking_date: date):
    booked_ids = DailyBooking.objects.filter(
        route=route,
        date=booking_date,
        status__in=[DailyBooking.Status.BOOKED, DailyBooking.Status.USED],
    ).values_list("seat_id", flat=True)

    active_fixed_assignments = FixedSeatAssignment.objects.filter(
        student__route=route,
        is_active=True,
        seat__is_active=True,
    ).select_related("student", "seat")

    released_student_ids = set(
        Absence.objects.filter(
            student__route=route,
            date=booking_date,
            release_seat=True,
        )
        .exclude(status=Absence.Status.CANCELLED)
        .values_list("student_id", flat=True)
    )

    blocked_fixed_seat_ids = [
        assignment.seat_id
        for assignment in active_fixed_assignments
        if assignment.student_id not in released_student_ids
    ]
    released_seat_ids = {
        assignment.seat_id
        for assignment in active_fixed_assignments
        if assignment.student_id in released_student_ids
    }

    available_seats = Seat.objects.filter(is_active=True).exclude(
        pk__in=list(booked_ids) + blocked_fixed_seat_ids
    )
    return available_seats.order_by("pair_number", "code"), released_seat_ids


def _normalize_validation_error(exc: ValidationError) -> dict[str, list[str]]:
    if hasattr(exc, "message_dict"):
        return {
            field: [str(message) for message in messages]
            for field, messages in exc.message_dict.items()
        }
    return {"__all__": [str(message) for message in exc.messages]}
