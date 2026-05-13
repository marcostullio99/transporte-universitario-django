from datetime import date

from django.db.models import Count, Q

from transporte.models import (
    Absence,
    DailyBooking,
    FixedSeatAssignment,
    Institution,
    Route,
    Student,
    StudentDocument,
)

from .results import OperationResult
from .validate_documents import validate_documents


def generate_admin_report(
    *,
    start_date: date,
    end_date: date | None = None,
) -> OperationResult:
    end_date = end_date or start_date

    active_students = Student.objects.filter(status=Student.Status.ACTIVE)
    bookings = DailyBooking.objects.filter(date__range=(start_date, end_date))
    absences = Absence.objects.filter(date__range=(start_date, end_date))

    students_by_type = dict(
        Student.objects.values_list("student_type").annotate(total=Count("id"))
    )
    bookings_by_type = dict(
        bookings.values_list("booking_type").annotate(total=Count("id"))
    )

    institutions = list(
        Institution.objects.annotate(student_total=Count("students"))
        .values("id", "name", "student_total")
        .order_by("name")
    )
    routes = list(
        Route.objects.annotate(
            student_total=Count("students", distinct=True),
            fixed_seat_total=Count(
                "students__fixed_seat_assignments",
                filter=Q(students__fixed_seat_assignments__is_active=True),
                distinct=True,
            ),
        )
        .values("id", "name", "code", "student_total", "fixed_seat_total")
        .order_by("name")
    )
    route_occupancy = list(
        bookings.values("route__id", "route__name", "route__code")
        .annotate(
            occupied_seats=Count("seat", distinct=True),
            bookings_total=Count("id"),
        )
        .order_by("route__name")
    )

    expiring_documents = list(
        StudentDocument.objects.filter(
            expires_on__isnull=False,
            expires_on__range=(start_date, end_date),
        )
        .select_related("student")
        .order_by("expires_on", "student__full_name")
    )
    absence_details = list(
        absences.select_related("student", "student__route")
        .order_by("-date", "student__full_name")
    )
    released_absences = [
        absence
        for absence in absence_details
        if absence.release_seat and absence.status != Absence.Status.CANCELLED
    ]
    pending_students = list(
        Student.objects.select_related("institution", "route", "primary_stop")
        .filter(
            Q(is_approved=False)
            | Q(status=Student.Status.INACTIVE)
            | Q(primary_stop__isnull=True)
        )
        .order_by("full_name")
    )
    invalid_document_students = _collect_invalid_document_students()

    data = {
        "period": {
            "start_date": start_date,
            "end_date": end_date,
        },
        "summary": {
            "students_total": Student.objects.count(),
            "active_students_total": active_students.count(),
            "fixed_students_total": students_by_type.get(Student.StudentType.FIXED, 0),
            "sporadic_students_total": students_by_type.get(
                Student.StudentType.OCCASIONAL, 0
            ),
            "institutions_total": Institution.objects.count(),
            "routes_total": Route.objects.count(),
            "active_fixed_seats_total": FixedSeatAssignment.objects.filter(
                is_active=True
            ).count(),
            "absences_total": absences.count(),
            "released_absences_total": absences.filter(release_seat=True).exclude(
                status=Absence.Status.CANCELLED
            ).count(),
            "bookings_total": bookings.count(),
            "released_bookings_total": bookings_by_type.get(
                DailyBooking.BookingType.RELEASED, 0
            ),
            "free_bookings_total": bookings_by_type.get(
                DailyBooking.BookingType.FREE, 0
            ),
        },
        "students_by_type": students_by_type,
        "bookings_by_type": bookings_by_type,
        "institutions": institutions,
        "routes": routes,
        "route_occupancy": route_occupancy,
        "absence_details": absence_details,
        "released_absences": released_absences,
        "pending_students": pending_students,
        "invalid_document_students": invalid_document_students,
        "expiring_documents": expiring_documents,
    }

    return OperationResult.success(
        "Relatorio administrativo gerado com sucesso.",
        status="generated",
        data=data,
    )


def _collect_invalid_document_students():
    students = Student.objects.prefetch_related("documents").order_by("full_name")
    invalid_students = []

    for student in students:
        result = validate_documents(student=student)
        if not result.ok:
            invalid_students.append(
                {
                    "student": student,
                    "errors": result.errors,
                    "missing_document_types": result.data.get(
                        "missing_document_types", []
                    ),
                    "expired_documents": result.data.get("expired_documents", []),
                }
            )

    return invalid_students
