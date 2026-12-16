from datetime import date, timedelta

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from transporte.forms import SporadicBookingForm, StudentForm
from transporte.models import (
    Absence,
    AuditLog,
    DailyBooking,
    FixedSeatAssignment,
    Institution,
    Route,
    Seat,
    Stop,
    Student,
    StudentDocument,
)
from transporte.services.assign_fixed_seat import assign_fixed_seat
from transporte.services.generate_admin_report import generate_admin_report
from transporte.services.generate_daily_list import generate_daily_list
from transporte.services.register_absence import register_absence
from transporte.services.register_student import register_student
from transporte.services.reserve_sporadic_seat import (
    get_daily_available_seats,
    reserve_sporadic_seat,
)


class BaseTransporteTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.institution = Institution.objects.create(name="Unimontes")
        cls.route = Route.objects.create(
            name="Centro para Campus",
            code="R-001",
            shift=Route.Shift.NIGHT,
            destination="Campus Darcy Ribeiro",
        )
        cls.other_route = Route.objects.create(
            name="Major Prates para IFNMG",
            code="R-002",
            shift=Route.Shift.MORNING,
            destination="IFNMG",
        )
        cls.stop_1 = Stop.objects.create(
            route=cls.route,
            name="Praca Central",
            sequence=1,
        )
        cls.stop_2 = Stop.objects.create(
            route=cls.route,
            name="Praca de Esportes",
            sequence=2,
        )
        cls.other_stop = Stop.objects.create(
            route=cls.other_route,
            name="Major Prates",
            sequence=1,
        )

        cls.seat_01a = Seat.objects.create(
            code="01A",
            pair_number=1,
            side=Seat.Side.LEFT,
            position=Seat.Position.WINDOW,
        )
        cls.seat_01b = Seat.objects.create(
            code="01B",
            pair_number=1,
            side=Seat.Side.RIGHT,
            position=Seat.Position.AISLE,
        )
        cls.seat_02a = Seat.objects.create(
            code="02A",
            pair_number=2,
            side=Seat.Side.LEFT,
            position=Seat.Position.WINDOW,
        )
        cls.seat_02b = Seat.objects.create(
            code="02B",
            pair_number=2,
            side=Seat.Side.RIGHT,
            position=Seat.Position.AISLE,
        )

    def create_student(
        self,
        *,
        registration_number: str,
        full_name: str,
        student_type: str,
        route=None,
        primary_stop=None,
        is_approved=True,
        status=Student.Status.ACTIVE,
    ) -> Student:
        return Student.objects.create(
            full_name=full_name,
            registration_number=registration_number,
            student_type=student_type,
            institution=self.institution,
            route=route or self.route,
            primary_stop=primary_stop or self.stop_1,
            phone="(38) 99999-9999",
            email=f"{registration_number}@example.com",
            status=status,
            is_approved=is_approved,
        )


class SeedSeatsCommandTests(TestCase):
    def test_seed_seats_creates_42_seats_and_is_idempotent(self):
        call_command("seed_seats")
        self.assertEqual(Seat.objects.count(), 42)

        call_command("seed_seats")
        self.assertEqual(Seat.objects.count(), 42)
        self.assertTrue(Seat.objects.filter(code="21B", pair_number=21).exists())


class ConstraintTests(BaseTransporteTestCase):
    def test_daily_booking_prevents_duplicate_seat_same_date(self):
        student_1 = self.create_student(
            registration_number="2026001",
            full_name="Ana Clara",
            student_type=Student.StudentType.OCCASIONAL,
        )
        student_2 = self.create_student(
            registration_number="2026002",
            full_name="Bruno Lima",
            student_type=Student.StudentType.OCCASIONAL,
        )
        booking_date = date.today()

        DailyBooking.objects.create(
            student=student_1,
            seat=self.seat_01a,
            route=self.route,
            date=booking_date,
            booking_type=DailyBooking.BookingType.FREE,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DailyBooking.objects.create(
                    student=student_2,
                    seat=self.seat_01a,
                    route=self.route,
                    date=booking_date,
                    booking_type=DailyBooking.BookingType.FREE,
                )

    def test_daily_booking_prevents_duplicate_student_same_date(self):
        student = self.create_student(
            registration_number="2026003",
            full_name="Carla Rocha",
            student_type=Student.StudentType.OCCASIONAL,
        )
        booking_date = date.today()

        DailyBooking.objects.create(
            student=student,
            seat=self.seat_01a,
            route=self.route,
            date=booking_date,
            booking_type=DailyBooking.BookingType.FREE,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DailyBooking.objects.create(
                    student=student,
                    seat=self.seat_01b,
                    route=self.route,
                    date=booking_date,
                    booking_type=DailyBooking.BookingType.FREE,
                )

    def test_fixed_seat_assignment_prevents_second_active_assignment(self):
        student_1 = self.create_student(
            registration_number="2026004",
            full_name="Diego Alves",
            student_type=Student.StudentType.FIXED,
        )
        student_2 = self.create_student(
            registration_number="2026005",
            full_name="Eduarda Martins",
            student_type=Student.StudentType.FIXED,
        )

        FixedSeatAssignment.objects.create(
            student=student_1,
            seat=self.seat_02a,
            start_date=date.today(),
            is_active=True,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FixedSeatAssignment.objects.create(
                    student=student_2,
                    seat=self.seat_02a,
                    start_date=date.today(),
                    is_active=True,
                )


class ServiceTests(BaseTransporteTestCase):
    def test_register_student_creates_student_documents_and_audit_log(self):
        result = register_student(
            student_data={
                "full_name": "Fernanda Souza",
                "registration_number": "2026010",
                "student_type": Student.StudentType.OCCASIONAL,
                "institution": self.institution,
                "route": self.route,
                "primary_stop": self.stop_1,
                "phone": "(38) 98888-1111",
                "email": "fernanda@example.com",
                "status": Student.Status.ACTIVE,
                "is_approved": True,
            },
            documents_data=[
                {
                    "document_type": StudentDocument.DocumentType.CPF,
                    "document_number": "12345678900",
                },
                {
                    "document_type": StudentDocument.DocumentType.PROOF_OF_ENROLLMENT,
                    "document_number": "MAT-2026",
                    "expires_on": date.today() + timedelta(days=30),
                },
            ],
            performed_by="teste",
        )

        self.assertTrue(result.ok)
        self.assertEqual(Student.objects.count(), 1)
        self.assertEqual(StudentDocument.objects.count(), 2)
        self.assertTrue(
            AuditLog.objects.filter(entity="Student", action=AuditLog.Action.CREATE).exists()
        )

    def test_assign_fixed_seat_deactivates_previous_assignment(self):
        student = self.create_student(
            registration_number="2026011",
            full_name="Gabriel Costa",
            student_type=Student.StudentType.FIXED,
        )
        previous_assignment = FixedSeatAssignment.objects.create(
            student=student,
            seat=self.seat_01a,
            start_date=date.today() - timedelta(days=10),
            is_active=True,
        )

        result = assign_fixed_seat(
            student=student,
            seat=self.seat_01b,
            start_date=date.today(),
            performed_by="teste",
        )

        previous_assignment.refresh_from_db()
        self.assertTrue(result.ok)
        self.assertFalse(previous_assignment.is_active)
        self.assertEqual(result.data["assignment"].seat, self.seat_01b)

    def test_register_absence_creates_record_and_audit_log(self):
        student = self.create_student(
            registration_number="2026012",
            full_name="Helena Nunes",
            student_type=Student.StudentType.FIXED,
        )

        result = register_absence(
            student=student,
            absence_date=date.today(),
            reason="Prova",
            release_seat=True,
            performed_by="teste",
        )

        self.assertTrue(result.ok)
        self.assertEqual(Absence.objects.count(), 1)
        self.assertTrue(
            AuditLog.objects.filter(entity="Absence", action=AuditLog.Action.CREATE).exists()
        )

    def test_reserve_sporadic_seat_auto_selects_first_available_seat(self):
        student = self.create_student(
            registration_number="2026013",
            full_name="Igor Pires",
            student_type=Student.StudentType.OCCASIONAL,
            is_approved=True,
        )
        booking_date = date.today()

        result = reserve_sporadic_seat(
            student=student,
            route=self.route,
            booking_date=booking_date,
            seat=None,
            performed_by="teste",
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.data["booking"].seat, self.seat_01a)
        self.assertTrue(
            AuditLog.objects.filter(entity="DailyBooking", action=AuditLog.Action.BOOKING).exists()
        )

    def test_daily_availability_excludes_reserved_and_keeps_released_fixed_seat(self):
        fixed_student = self.create_student(
            registration_number="2026014",
            full_name="Julia Prado",
            student_type=Student.StudentType.FIXED,
        )
        sporadic_student = self.create_student(
            registration_number="2026015",
            full_name="Kaique Melo",
            student_type=Student.StudentType.OCCASIONAL,
            is_approved=True,
        )
        booking_date = date.today()

        FixedSeatAssignment.objects.create(
            student=fixed_student,
            seat=self.seat_01a,
            start_date=booking_date,
            is_active=True,
        )
        DailyBooking.objects.create(
            student=sporadic_student,
            seat=self.seat_01b,
            route=self.route,
            date=booking_date,
            booking_type=DailyBooking.BookingType.FREE,
        )
        Absence.objects.create(
            student=fixed_student,
            date=booking_date,
            release_seat=True,
        )

        available_seats, released_seat_ids = get_daily_available_seats(
            route=self.route,
            booking_date=booking_date,
        )

        self.assertIn(self.seat_01a.id, released_seat_ids)
        self.assertTrue(available_seats.filter(pk=self.seat_01a.pk).exists())
        self.assertFalse(available_seats.filter(pk=self.seat_01b.pk).exists())

    def test_generate_daily_list_includes_fixed_and_sporadic_sorted_by_stop(self):
        fixed_student = self.create_student(
            registration_number="2026016",
            full_name="Lara Dias",
            student_type=Student.StudentType.FIXED,
            primary_stop=self.stop_2,
        )
        sporadic_student = self.create_student(
            registration_number="2026017",
            full_name="Marcos Viana",
            student_type=Student.StudentType.OCCASIONAL,
            primary_stop=self.stop_1,
            is_approved=True,
        )
        absent_fixed_student = self.create_student(
            registration_number="2026018",
            full_name="Nina Castro",
            student_type=Student.StudentType.FIXED,
            primary_stop=self.stop_1,
        )
        booking_date = date.today()

        FixedSeatAssignment.objects.create(
            student=fixed_student,
            seat=self.seat_02a,
            start_date=booking_date,
            is_active=True,
        )
        FixedSeatAssignment.objects.create(
            student=absent_fixed_student,
            seat=self.seat_02b,
            start_date=booking_date,
            is_active=True,
        )
        Absence.objects.create(
            student=absent_fixed_student,
            date=booking_date,
            release_seat=True,
        )
        DailyBooking.objects.create(
            student=sporadic_student,
            seat=self.seat_01a,
            route=self.route,
            date=booking_date,
            booking_type=DailyBooking.BookingType.FREE,
        )

        result = generate_daily_list(route=self.route, reference_date=booking_date)

        self.assertTrue(result.ok)
        daily_entries = result.data["daily_entries"]
        self.assertEqual(len(daily_entries), 2)
        self.assertEqual(daily_entries[0]["student"], sporadic_student)
        self.assertEqual(daily_entries[1]["student"], fixed_student)
        self.assertNotIn(absent_fixed_student, [entry["student"] for entry in daily_entries])


class FormValidationTests(BaseTransporteTestCase):
    def test_student_form_requires_stop_to_match_route(self):
        form = StudentForm(
            data={
                "full_name": "Olivia Rocha",
                "registration_number": "2026019",
                "student_type": Student.StudentType.FIXED,
                "institution": self.institution.pk,
                "route": self.route.pk,
                "primary_stop": self.other_stop.pk,
                "phone": "",
                "email": "",
                "status": Student.Status.ACTIVE,
                "is_approved": True,
                "notes": "",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("primary_stop", form.errors)

    def test_sporadic_booking_form_requires_student_route_match(self):
        student = self.create_student(
            registration_number="2026020",
            full_name="Paulo Esteves",
            student_type=Student.StudentType.OCCASIONAL,
            route=self.route,
            is_approved=True,
        )
        form = SporadicBookingForm(
            data={
                "student": student.pk,
                "route": self.other_route.pk,
                "date": date.today().isoformat(),
                "notes": "",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("route", form.errors)


class AdminReportTests(BaseTransporteTestCase):
    def test_report_filters_bookings_by_period_and_counts_distinct_seats(self):
        student = self.create_student(
            registration_number="2026030",
            full_name="Estudante de teste",
            student_type=Student.StudentType.OCCASIONAL,
        )
        start_date = date(2026, 5, 11)
        end_date = start_date + timedelta(days=1)
        for booking_date, seat, booking_type in (
            (start_date, self.seat_01a, DailyBooking.BookingType.FREE),
            (end_date, self.seat_01a, DailyBooking.BookingType.RELEASED),
            (end_date + timedelta(days=1), self.seat_01b, DailyBooking.BookingType.FREE),
        ):
            DailyBooking.objects.create(
                student=student,
                seat=seat,
                route=self.route,
                date=booking_date,
                booking_type=booking_type,
            )

        result = generate_admin_report(start_date=start_date, end_date=end_date)

        self.assertTrue(result.ok)
        summary = result.data["summary"]
        self.assertEqual(summary["bookings_total"], 2)
        self.assertEqual(summary["free_bookings_total"], 1)
        self.assertEqual(summary["released_bookings_total"], 1)
        (occupancy,) = result.data["route_occupancy"]
        self.assertEqual(occupancy["route__id"], self.route.pk)
        self.assertEqual(occupancy["occupied_seats"], 1)
        self.assertEqual(occupancy["bookings_total"], 2)

    def test_report_distinguishes_absences_from_seat_releases(self):
        student = self.create_student(
            registration_number="2026031",
            full_name="Estudante de teste",
            student_type=Student.StudentType.FIXED,
        )
        start_date = date(2026, 5, 11)
        end_date = start_date + timedelta(days=2)
        released = Absence.objects.create(
            student=student,
            date=start_date,
            status=Absence.Status.CONFIRMED,
            release_seat=True,
        )
        for absence_date, status, release_seat in (
            (start_date + timedelta(days=1), Absence.Status.CANCELLED, True),
            (end_date, Absence.Status.CONFIRMED, False),
            (end_date + timedelta(days=1), Absence.Status.CONFIRMED, True),
        ):
            Absence.objects.create(
                student=student,
                date=absence_date,
                status=status,
                release_seat=release_seat,
            )

        result = generate_admin_report(start_date=start_date, end_date=end_date)

        self.assertTrue(result.ok)
        self.assertEqual(result.data["summary"]["absences_total"], 3)
        self.assertEqual(result.data["summary"]["released_absences_total"], 1)
        self.assertEqual(result.data["released_absences"], [released])
