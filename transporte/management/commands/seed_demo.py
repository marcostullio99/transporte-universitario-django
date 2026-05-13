from datetime import date

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from transporte.models import (
    FixedSeatAssignment,
    Institution,
    Route,
    Seat,
    Stop,
    Student,
)


class Command(BaseCommand):
    help = "Cria dados de demonstracao minimos e consistentes para o sistema."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Garantindo a carga padrao de assentos...")
        call_command("seed_seats")
        self.stdout.write("")

        institutions = self._create_institutions()
        routes = self._create_routes()
        stops = self._create_stops(routes)
        students = self._create_students(institutions, routes, stops)
        assignments = self._create_fixed_assignments(students)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Seed de demonstracao finalizado."))
        self.stdout.write(
            f"Instituicoes: {len(institutions)} | Rotas: {len(routes)} | "
            f"Paradas: {len(stops)} | Alunos: {len(students)} | "
            f"Assentos fixos: {len(assignments)}"
        )

    def _create_institutions(self):
        dataset = [
            {
                "name": "Universidade Estadual de Montes Claros",
                "short_name": "Unimontes",
                "city": "Montes Claros",
            },
            {
                "name": "Instituto Federal do Norte de Minas Gerais",
                "short_name": "IFNMG",
                "city": "Montes Claros",
            },
        ]

        institutions = []
        for item in dataset:
            institution, created = Institution.objects.update_or_create(
                name=item["name"],
                defaults=item,
            )
            institutions.append(institution)
            self._print_result("Instituicao", institution.name, created)
        return institutions

    def _create_routes(self):
        dataset = [
            {
                "code": "MOC-N01",
                "name": "Centro para Campus Darcy Ribeiro",
                "shift": Route.Shift.NIGHT,
                "origin": "Montes Claros",
                "destination": "Campus Darcy Ribeiro",
                "is_active": True,
            },
            {
                "code": "MOC-M01",
                "name": "Grande Maracana para IFNMG",
                "shift": Route.Shift.MORNING,
                "origin": "Montes Claros",
                "destination": "IFNMG Campus Montes Claros",
                "is_active": True,
            },
        ]

        routes = []
        for item in dataset:
            route, created = Route.objects.update_or_create(
                code=item["code"],
                defaults=item,
            )
            routes.append(route)
            self._print_result("Rota", route.code, created)
        return routes

    def _create_stops(self, routes):
        route_map = {route.code: route for route in routes}
        dataset = [
            {
                "route": route_map["MOC-N01"],
                "sequence": 1,
                "name": "Praca Doutor Chaves",
                "address": "Centro",
                "reference": "Em frente a catedral",
            },
            {
                "route": route_map["MOC-N01"],
                "sequence": 2,
                "name": "Praca de Esportes",
                "address": "Melo",
                "reference": "Ao lado do ginasio",
            },
            {
                "route": route_map["MOC-N01"],
                "sequence": 3,
                "name": "Campus Darcy Ribeiro",
                "address": "Avenida Rui Braga",
                "reference": "Portaria principal",
            },
            {
                "route": route_map["MOC-M01"],
                "sequence": 1,
                "name": "Grande Maracana",
                "address": "Bairro Maracana",
                "reference": "Ponto central do bairro",
            },
            {
                "route": route_map["MOC-M01"],
                "sequence": 2,
                "name": "Major Prates",
                "address": "Avenida Castelar Prates",
                "reference": "Proximo ao supermercado",
            },
            {
                "route": route_map["MOC-M01"],
                "sequence": 3,
                "name": "IFNMG Campus",
                "address": "Vila Exposicao",
                "reference": "Portao principal",
            },
        ]

        stops = []
        for item in dataset:
            route = item["route"]
            stop, created = Stop.objects.update_or_create(
                route=route,
                sequence=item["sequence"],
                defaults={
                    "name": item["name"],
                    "address": item["address"],
                    "reference": item["reference"],
                    "is_active": True,
                },
            )
            stops.append(stop)
            self._print_result("Parada", f"{route.code} / {stop.name}", created)
        return stops

    def _create_students(self, institutions, routes, stops):
        institution_map = {item.short_name: item for item in institutions}
        route_map = {item.code: item for item in routes}
        stop_map = {(item.route.code, item.sequence): item for item in stops}
        dataset = [
            {
                "registration_number": "2026001",
                "full_name": "Ana Clara Souza",
                "student_type": Student.StudentType.FIXED,
                "institution": institution_map["Unimontes"],
                "route": route_map["MOC-N01"],
                "primary_stop": stop_map[("MOC-N01", 1)],
                "phone": "(38) 99911-0001",
                "email": "ana.clara@example.com",
            },
            {
                "registration_number": "2026002",
                "full_name": "Bruno Henrique Lima",
                "student_type": Student.StudentType.FIXED,
                "institution": institution_map["Unimontes"],
                "route": route_map["MOC-N01"],
                "primary_stop": stop_map[("MOC-N01", 2)],
                "phone": "(38) 99911-0002",
                "email": "bruno.lima@example.com",
            },
            {
                "registration_number": "2026003",
                "full_name": "Carla Mendes Rocha",
                "student_type": Student.StudentType.OCCASIONAL,
                "institution": institution_map["Unimontes"],
                "route": route_map["MOC-N01"],
                "primary_stop": stop_map[("MOC-N01", 1)],
                "phone": "(38) 99911-0003",
                "email": "carla.rocha@example.com",
            },
            {
                "registration_number": "2026101",
                "full_name": "Diego Alves Pereira",
                "student_type": Student.StudentType.FIXED,
                "institution": institution_map["IFNMG"],
                "route": route_map["MOC-M01"],
                "primary_stop": stop_map[("MOC-M01", 1)],
                "phone": "(38) 99922-0001",
                "email": "diego.pereira@example.com",
            },
            {
                "registration_number": "2026102",
                "full_name": "Eduarda Martins Silva",
                "student_type": Student.StudentType.OCCASIONAL,
                "institution": institution_map["IFNMG"],
                "route": route_map["MOC-M01"],
                "primary_stop": stop_map[("MOC-M01", 2)],
                "phone": "(38) 99922-0002",
                "email": "eduarda.silva@example.com",
            },
        ]

        students = []
        for item in dataset:
            student, created = Student.objects.update_or_create(
                registration_number=item["registration_number"],
                defaults={
                    "full_name": item["full_name"],
                    "student_type": item["student_type"],
                    "institution": item["institution"],
                    "route": item["route"],
                    "primary_stop": item["primary_stop"],
                    "phone": item["phone"],
                    "email": item["email"],
                    "status": Student.Status.ACTIVE,
                    "is_approved": True,
                    "notes": "",
                },
            )
            students.append(student)
            self._print_result("Aluno", student.registration_number, created)
        return students

    def _create_fixed_assignments(self, students):
        seat_map = {
            "01A": Seat.objects.get(code="01A"),
            "01B": Seat.objects.get(code="01B"),
            "02A": Seat.objects.get(code="02A"),
        }
        student_map = {student.registration_number: student for student in students}
        today = date.today()
        dataset = [
            {
                "student": student_map["2026001"],
                "seat": seat_map["01A"],
                "start_date": today,
            },
            {
                "student": student_map["2026002"],
                "seat": seat_map["01B"],
                "start_date": today,
            },
            {
                "student": student_map["2026101"],
                "seat": seat_map["02A"],
                "start_date": today,
            },
        ]

        assignments = []
        for item in dataset:
            assignment, created = FixedSeatAssignment.objects.update_or_create(
                student=item["student"],
                defaults={
                    "seat": item["seat"],
                    "start_date": item["start_date"],
                    "end_date": None,
                    "is_active": True,
                    "notes": "Carga inicial de demonstracao",
                },
            )
            assignments.append(assignment)
            self._print_result(
                "Assento fixo",
                f"{assignment.student.full_name} -> {assignment.seat.code}",
                created,
            )
        return assignments

    def _print_result(self, label, value, created):
        if created:
            self.stdout.write(self.style.SUCCESS(f"{label} criado: {value}"))
            return
        self.stdout.write(f"{label} atualizado: {value}")
