from datetime import date

from transporte.models import Absence, DailyBooking, FixedSeatAssignment, Seat

from .results import OperationResult


def generate_daily_list(*, route, reference_date: date) -> OperationResult:
    fixed_assignments = list(
        FixedSeatAssignment.objects.filter(
            student__route=route,
            is_active=True,
            seat__is_active=True,
        )
        .select_related("student", "seat")
        .order_by("seat__pair_number", "seat__code")
    )

    absences = {
        absence.student_id: absence
        for absence in Absence.objects.filter(student__route=route, date=reference_date)
        .exclude(status=Absence.Status.CANCELLED)
        .select_related("student")
    }

    bookings = list(
        DailyBooking.objects.filter(
            route=route,
            date=reference_date,
            status__in=[DailyBooking.Status.BOOKED, DailyBooking.Status.USED],
        )
        .select_related("student", "seat")
        .order_by("seat__pair_number", "seat__code")
    )

    fixed_entries = []
    occupied_seat_ids = set()
    released_seat_ids = set()
    daily_entries = []

    for assignment in fixed_assignments:
        absence = absences.get(assignment.student_id)
        is_released = bool(absence and absence.release_seat)
        if is_released:
            released_seat_ids.add(assignment.seat_id)
        else:
            occupied_seat_ids.add(assignment.seat_id)

        fixed_entries.append(
            {
                "student": assignment.student,
                "seat": assignment.seat,
                "assignment": assignment,
                "absence": absence,
                "released": is_released,
            }
        )
        if absence is None:
            stop = assignment.student.primary_stop
            daily_entries.append(
                {
                    "student": assignment.student,
                    "student_type": assignment.student.get_student_type_display(),
                    "seat": assignment.seat,
                    "stop": stop,
                    "stop_order": stop.sequence if stop else 9999,
                    "stop_time": getattr(stop, "time", None),
                    "route": route,
                    "day_status": "Confirmado",
                    "source": "fixed_assignment",
                }
            )

    booking_entries = []
    for booking in bookings:
        occupied_seat_ids.add(booking.seat_id)
        booking_entries.append(
            {
                "student": booking.student,
                "seat": booking.seat,
                "booking": booking,
                "booking_type": booking.booking_type,
            }
        )
        stop = booking.student.primary_stop
        daily_entries.append(
            {
                "student": booking.student,
                "student_type": booking.student.get_student_type_display(),
                "seat": booking.seat,
                "stop": stop,
                "stop_order": stop.sequence if stop else 9999,
                "stop_time": getattr(stop, "time", None),
                "route": booking.route,
                "day_status": "Reserva ativa",
                "source": "daily_booking",
            }
        )

    available_seats = list(
        Seat.objects.filter(is_active=True)
        .exclude(pk__in=occupied_seat_ids)
        .order_by("pair_number", "code")
    )
    daily_entries.sort(
        key=lambda item: (
            item["stop_order"],
            item["student"].full_name.lower(),
        )
    )

    data = {
        "route": route,
        "date": reference_date,
        "fixed_entries": fixed_entries,
        "booking_entries": booking_entries,
        "daily_entries": daily_entries,
        "absences": list(absences.values()),
        "released_seat_ids": released_seat_ids,
        "available_seats": available_seats,
        "summary": {
            "fixed_students": len([entry for entry in fixed_entries if not entry["absence"]]),
            "sporadic_bookings": len(booking_entries),
            "reported_absences": len(absences),
            "released_seats": len(released_seat_ids),
            "available_seats": len(available_seats),
            "daily_entries": len(daily_entries),
        },
    }

    return OperationResult.success(
        "Lista diaria gerada com sucesso.",
        status="generated",
        data=data,
    )
