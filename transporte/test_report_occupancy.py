from datetime import date

from django.urls import reverse

from .models import DailyBooking, Student
from .tests import BaseTransporteTestCase


class AdminReportOccupancyTests(BaseTransporteTestCase):
    def test_occupancy_uses_the_selected_route_and_its_own_date(self):
        report_date = date(2026, 5, 11)
        occupancy_date = date(2026, 5, 12)
        student = self.create_student(
            registration_number="2026050",
            full_name="Ana Teste",
            student_type=Student.StudentType.OCCASIONAL,
        )
        other_student = self.create_student(
            registration_number="2026051",
            full_name="Bia Teste",
            student_type=Student.StudentType.OCCASIONAL,
            route=self.other_route,
            primary_stop=self.other_stop,
        )
        for rider, seat, route, booking_date in (
            (student, self.seat_01a, self.route, occupancy_date),
            (student, self.seat_01b, self.route, report_date),
            (other_student, self.seat_02a, self.other_route, occupancy_date),
        ):
            DailyBooking.objects.create(
                student=rider,
                seat=seat,
                route=route,
                date=booking_date,
                booking_type=DailyBooking.BookingType.FREE,
            )

        response = self.client.get(
            reverse("transporte:admin_reports"),
            {
                "start_date": report_date.isoformat(),
                "end_date": report_date.isoformat(),
                "occupancy_route": self.route.pk,
                "occupancy_date": occupancy_date.isoformat(),
            },
        )

        self.assertEqual(response.status_code, 200)
        occupancy = response.context["occupancy_result"]
        self.assertIsNotNone(occupancy)
        self.assertTrue(occupancy.ok)
        self.assertEqual(occupancy.data["route"], self.route)
        self.assertEqual(occupancy.data["date"], occupancy_date)
        self.assertEqual(
            [(entry["student"], entry["seat"]) for entry in occupancy.data["daily_entries"]],
            [(student, self.seat_01a)],
        )

    def test_occupancy_route_requires_a_date(self):
        response = self.client.get(
            reverse("transporte:admin_reports"),
            {
                "start_date": "2026-05-11",
                "end_date": "2026-05-11",
                "occupancy_route": self.route.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.context["form"].errors), {"occupancy_date"})
        self.assertIsNone(response.context["occupancy_result"])
