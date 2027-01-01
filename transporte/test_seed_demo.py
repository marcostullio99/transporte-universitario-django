from contextlib import redirect_stdout
from io import StringIO

from django.core.management import call_command
from django.db.models import F
from django.test import TestCase

from transporte.models import FixedSeatAssignment, Institution, Route, Seat, Stop, Student


class SeedDemoCommandTests(TestCase):
    def run_seed_demo(self):
        with redirect_stdout(StringIO()):
            call_command("seed_demo")

    def test_seed_demo_creates_linked_demo_data_on_empty_database(self):
        self.run_seed_demo()

        self.assertEqual(Seat.objects.count(), 42)
        self.assertEqual(Institution.objects.count(), 2)
        self.assertEqual(Route.objects.count(), 2)
        self.assertEqual(Stop.objects.count(), 6)
        self.assertEqual(Student.objects.count(), 5)
        self.assertEqual(
            Student.objects.filter(
                is_approved=True,
                status=Student.Status.ACTIVE,
                institution__isnull=False,
                primary_stop__route_id=F("route_id"),
            ).count(),
            5,
        )
        assignments = FixedSeatAssignment.objects.filter(
            is_active=True, seat__is_active=True, student__student_type=Student.StudentType.FIXED
        )
        self.assertEqual(FixedSeatAssignment.objects.count(), 3)
        self.assertCountEqual(
            assignments.values_list("student__route__code", "student__registration_number", "seat__code"),
            [
                ("MOC-N01", "2026001", "01A"),
                ("MOC-N01", "2026002", "01B"),
                ("MOC-M01", "2026101", "02A"),
            ],
        )

    def test_seed_demo_reuses_records_on_second_run(self):
        self.run_seed_demo()
        models = (Seat, Institution, Route, Stop, Student, FixedSeatAssignment)
        original_ids = {model: list(model.objects.values_list("pk", flat=True)) for model in models}

        self.run_seed_demo()

        for model, ids in original_ids.items():
            with self.subTest(model=model.__name__):
                self.assertCountEqual(model.objects.values_list("pk", flat=True), ids)
