from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    UpdateView,
)

from .forms import (
    AdminReportFilterForm,
    FixedSeatAssignmentForm,
    InstitutionForm,
    RouteForm,
    DailyRouteListFilterForm,
    SeatStatusForm,
    SporadicBookingForm,
    StopForm,
    StudentDocumentForm,
    StudentForm,
)
from .models import (
    DailyBooking,
    Absence,
    FixedSeatAssignment,
    Institution,
    Route,
    Seat,
    Stop,
    Student,
    StudentDocument,
)
from .services.generate_admin_report import generate_admin_report
from .services.generate_daily_list import generate_daily_list
from .services.reserve_sporadic_seat import cancel_sporadic_booking, reserve_sporadic_seat


def home(request):
    today = timezone.localdate()
    active_students = Student.objects.filter(status=Student.Status.ACTIVE)
    approved_students = active_students.filter(is_approved=True)
    daily_bookings = DailyBooking.objects.filter(
        date=today,
        status__in=[
            DailyBooking.Status.BOOKED,
            DailyBooking.Status.USED,
        ],
    )
    reported_absences = Absence.objects.filter(
        date=today,
        status__in=[
            Absence.Status.REPORTED,
            Absence.Status.CONFIRMED,
        ],
    )

    context = {
        "titulo": "Operação do transporte",
        "descricao": "",
        "today": today,
        "operation_cards": [
            ("Reservas hoje", daily_bookings.count(), "Reservas ativas para a data atual."),
            ("Ausências hoje", reported_absences.count(), "Alunos fixos que liberaram vaga."),
            ("Assentos ativos", Seat.objects.filter(is_active=True).count(), "Capacidade disponível para operação."),
            ("Alunos aprovados", approved_students.count(), "Cadastros ativos prontos para uso."),
        ],
        "resumo": [
            ("Instituições", Institution.objects.count()),
            ("Rotas", Route.objects.count()),
            ("Paradas", Stop.objects.count()),
            ("Alunos", Student.objects.count()),
            ("Assentos", Seat.objects.count()),
            ("Assentos fixos", FixedSeatAssignment.objects.count()),
            ("Reservas esporádicas", DailyBooking.objects.count()),
        ],
    }
    return render(request, "transporte/home.html", context)


class FriendlyFormMixin(SuccessMessageMixin):
    error_message = "Verifique os campos destacados e tente novamente."

    def form_invalid(self, form):
        messages.error(self.request, self.error_message)
        return super().form_invalid(form)


class DeleteMessageMixin:
    delete_message = "Registro removido com sucesso."

    def form_valid(self, form):
        messages.success(self.request, self.delete_message)
        return super().form_valid(form)


class InstitutionListView(ListView):
    model = Institution
    template_name = "transporte/institutions/list.html"
    context_object_name = "institutions"


class InstitutionDetailView(DetailView):
    model = Institution
    template_name = "transporte/institutions/detail.html"
    context_object_name = "institution"


class InstitutionCreateView(FriendlyFormMixin, CreateView):
    model = Institution
    form_class = InstitutionForm
    template_name = "transporte/institutions/form.html"
    success_url = reverse_lazy("transporte:institution_list")
    success_message = "Instituicao cadastrada com sucesso."


class InstitutionUpdateView(FriendlyFormMixin, UpdateView):
    model = Institution
    form_class = InstitutionForm
    template_name = "transporte/institutions/form.html"
    success_url = reverse_lazy("transporte:institution_list")
    success_message = "Instituicao atualizada com sucesso."


class InstitutionDeleteView(DeleteMessageMixin, DeleteView):
    model = Institution
    template_name = "transporte/institutions/confirm_delete.html"
    success_url = reverse_lazy("transporte:institution_list")
    delete_message = "Instituicao removida com sucesso."


class RouteListView(ListView):
    model = Route
    template_name = "transporte/routes/list.html"
    context_object_name = "routes"


class RouteDetailView(DetailView):
    model = Route
    template_name = "transporte/routes/detail.html"
    context_object_name = "route"


class RouteCreateView(FriendlyFormMixin, CreateView):
    model = Route
    form_class = RouteForm
    template_name = "transporte/routes/form.html"
    success_url = reverse_lazy("transporte:route_list")
    success_message = "Rota cadastrada com sucesso."


class RouteUpdateView(FriendlyFormMixin, UpdateView):
    model = Route
    form_class = RouteForm
    template_name = "transporte/routes/form.html"
    success_url = reverse_lazy("transporte:route_list")
    success_message = "Rota atualizada com sucesso."


class RouteDeleteView(DeleteMessageMixin, DeleteView):
    model = Route
    template_name = "transporte/routes/confirm_delete.html"
    success_url = reverse_lazy("transporte:route_list")
    delete_message = "Rota removida com sucesso."


class StopListView(ListView):
    model = Stop
    template_name = "transporte/stops/list.html"
    context_object_name = "stops"

    def get_queryset(self):
        return Stop.objects.select_related("route")


class StopDetailView(DetailView):
    model = Stop
    template_name = "transporte/stops/detail.html"
    context_object_name = "stop"


class StopCreateView(FriendlyFormMixin, CreateView):
    model = Stop
    form_class = StopForm
    template_name = "transporte/stops/form.html"
    success_url = reverse_lazy("transporte:stop_list")
    success_message = "Parada cadastrada com sucesso."


class StopUpdateView(FriendlyFormMixin, UpdateView):
    model = Stop
    form_class = StopForm
    template_name = "transporte/stops/form.html"
    success_url = reverse_lazy("transporte:stop_list")
    success_message = "Parada atualizada com sucesso."


class StopDeleteView(DeleteMessageMixin, DeleteView):
    model = Stop
    template_name = "transporte/stops/confirm_delete.html"
    success_url = reverse_lazy("transporte:stop_list")
    delete_message = "Parada removida com sucesso."


class StudentListView(ListView):
    model = Student
    template_name = "transporte/students/list.html"
    context_object_name = "students"

    def get_queryset(self):
        queryset = Student.objects.select_related("institution", "route", "primary_stop")
        search = self.request.GET.get("q", "").strip()
        student_type = self.request.GET.get("type", "").strip()
        approval = self.request.GET.get("approved", "").strip()
        route_id = self.request.GET.get("route", "").strip()

        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search)
                | Q(registration_number__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
            )

        if student_type in Student.StudentType.values:
            queryset = queryset.filter(student_type=student_type)

        if approval == "yes":
            queryset = queryset.filter(is_approved=True)
        elif approval == "no":
            queryset = queryset.filter(is_approved=False)

        if route_id.isdigit():
            queryset = queryset.filter(route_id=route_id)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filters = {
            "q": self.request.GET.get("q", "").strip(),
            "type": self.request.GET.get("type", "").strip(),
            "approved": self.request.GET.get("approved", "").strip(),
            "route": self.request.GET.get("route", "").strip(),
        }
        context["filters"] = filters
        context["student_type_choices"] = Student.StudentType.choices
        context["routes"] = Route.objects.filter(is_active=True).order_by("name")
        context["has_filters"] = any(filters.values())
        return context


class StudentDetailView(DetailView):
    model = Student
    template_name = "transporte/students/detail.html"
    context_object_name = "student"


class StudentCreateView(FriendlyFormMixin, CreateView):
    model = Student
    form_class = StudentForm
    template_name = "transporte/students/form.html"
    success_url = reverse_lazy("transporte:student_list")
    success_message = "Aluno cadastrado com sucesso."


class StudentUpdateView(FriendlyFormMixin, UpdateView):
    model = Student
    form_class = StudentForm
    template_name = "transporte/students/form.html"
    success_url = reverse_lazy("transporte:student_list")
    success_message = "Aluno atualizado com sucesso."


class StudentDeleteView(DeleteMessageMixin, DeleteView):
    model = Student
    template_name = "transporte/students/confirm_delete.html"
    success_url = reverse_lazy("transporte:student_list")
    delete_message = "Aluno removido com sucesso."


class StudentDocumentListView(ListView):
    model = StudentDocument
    template_name = "transporte/student_documents/list.html"
    context_object_name = "documents"

    def get_queryset(self):
        return StudentDocument.objects.select_related("student")


class StudentDocumentDetailView(DetailView):
    model = StudentDocument
    template_name = "transporte/student_documents/detail.html"
    context_object_name = "document"


class StudentDocumentCreateView(FriendlyFormMixin, CreateView):
    model = StudentDocument
    form_class = StudentDocumentForm
    template_name = "transporte/student_documents/form.html"
    success_url = reverse_lazy("transporte:student_document_list")
    success_message = "Documento cadastrado com sucesso."


class StudentDocumentUpdateView(FriendlyFormMixin, UpdateView):
    model = StudentDocument
    form_class = StudentDocumentForm
    template_name = "transporte/student_documents/form.html"
    success_url = reverse_lazy("transporte:student_document_list")
    success_message = "Documento atualizado com sucesso."


class StudentDocumentDeleteView(DeleteMessageMixin, DeleteView):
    model = StudentDocument
    template_name = "transporte/student_documents/confirm_delete.html"
    success_url = reverse_lazy("transporte:student_document_list")
    delete_message = "Documento removido com sucesso."


class FixedSeatAssignmentListView(ListView):
    model = FixedSeatAssignment
    template_name = "transporte/fixed_seat_assignments/list.html"
    context_object_name = "assignments"

    def get_queryset(self):
        return FixedSeatAssignment.objects.select_related("student", "seat")


class FixedSeatAssignmentDetailView(DetailView):
    model = FixedSeatAssignment
    template_name = "transporte/fixed_seat_assignments/detail.html"
    context_object_name = "assignment"


class FixedSeatAssignmentCreateView(FriendlyFormMixin, CreateView):
    model = FixedSeatAssignment
    form_class = FixedSeatAssignmentForm
    template_name = "transporte/fixed_seat_assignments/form.html"
    success_url = reverse_lazy("transporte:fixed_seat_assignment_list")
    success_message = "Assento fixo cadastrado com sucesso."


class FixedSeatAssignmentUpdateView(FriendlyFormMixin, UpdateView):
    model = FixedSeatAssignment
    form_class = FixedSeatAssignmentForm
    template_name = "transporte/fixed_seat_assignments/form.html"
    success_url = reverse_lazy("transporte:fixed_seat_assignment_list")
    success_message = "Assento fixo atualizado com sucesso."


class FixedSeatAssignmentDeleteView(DeleteMessageMixin, DeleteView):
    model = FixedSeatAssignment
    template_name = "transporte/fixed_seat_assignments/confirm_delete.html"
    success_url = reverse_lazy("transporte:fixed_seat_assignment_list")
    delete_message = "Assento fixo removido com sucesso."


class SeatListView(ListView):
    model = Seat
    template_name = "transporte/seats/list.html"
    context_object_name = "seats"


class SeatUpdateView(FriendlyFormMixin, UpdateView):
    model = Seat
    form_class = SeatStatusForm
    template_name = "transporte/seats/form.html"
    success_url = reverse_lazy("transporte:seat_list")
    success_message = "Status do assento atualizado com sucesso."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["seat"] = self.object
        return context


class SporadicBookingListView(ListView):
    model = DailyBooking
    template_name = "transporte/sporadic_bookings/list.html"
    context_object_name = "bookings"

    def get_queryset(self):
        return (
            DailyBooking.objects.filter(
                student__student_type=Student.StudentType.OCCASIONAL
            )
            .select_related("student", "seat", "route")
            .order_by("-date", "seat__code")
        )


class SporadicBookingCreateView(FormView):
    template_name = "transporte/sporadic_bookings/form.html"
    form_class = SporadicBookingForm
    success_url = reverse_lazy("transporte:sporadic_booking_list")

    def form_valid(self, form):
        result = reserve_sporadic_seat(
            student=form.cleaned_data["student"],
            route=form.cleaned_data["route"],
            booking_date=form.cleaned_data["date"],
            seat=form.cleaned_data.get("seat"),
            notes=form.cleaned_data.get("notes", ""),
            performed_by=self.request.user.get_username()
            if self.request.user.is_authenticated
            else "",
        )

        if not result.ok:
            for field, field_errors in result.errors.items():
                target_field = None if field == "__all__" else field
                for error in field_errors:
                    form.add_error(target_field, error)
            messages.error(self.request, result.message)
            return self.form_invalid(form)

        booking = result.data["booking"]
        auto_selected = form.cleaned_data.get("seat") is None
        success_message = f"Reserva criada com sucesso para o assento {booking.seat.code}."
        if auto_selected:
            success_message += " O assento foi escolhido automaticamente."
        messages.success(self.request, success_message)
        return super().form_valid(form)

    def form_invalid(self, form):
        if not form.non_field_errors() and not any(form.errors.values()):
            messages.error(self.request, "Verifique os dados da reserva e tente novamente.")
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        route, booking_date = self._get_selected_route_and_date()
        context["selected_route"] = route
        context["selected_date"] = booking_date

        if route and booking_date:
            daily_result = generate_daily_list(route=route, reference_date=booking_date)
            context["daily_result"] = daily_result
            if daily_result.ok:
                summary = daily_result.data["summary"]
                context["daily_summary_cards"] = [
                    ("Fixos previstos", summary["fixed_students"]),
                    ("Reservas esporadicas", summary["sporadic_bookings"]),
                    ("Ausencias", summary["reported_absences"]),
                    ("Vagas liberadas", summary["released_seats"]),
                    ("Assentos livres", summary["available_seats"]),
                ]
            else:
                context["daily_summary_cards"] = []
        else:
            context["daily_result"] = None
            context["daily_summary_cards"] = []
        return context

    def _get_selected_route_and_date(self):
        form = self.get_form()
        if form.is_bound and form.is_valid():
            return form.cleaned_data.get("route"), form.cleaned_data.get("date")

        route_id = self.request.GET.get("route") or self.request.POST.get("route")
        booking_date_value = self.request.GET.get("date") or self.request.POST.get("date")
        route = Route.objects.filter(pk=route_id).first() if route_id else None

        booking_date = None
        if booking_date_value:
            try:
                booking_date = form.fields["date"].to_python(booking_date_value)
            except Exception:
                booking_date = None

        return route, booking_date


class SporadicBookingCancelView(View):
    def post(self, request, pk):
        booking = get_object_or_404(
            DailyBooking.objects.select_related("student", "seat", "route"),
            pk=pk,
            student__student_type=Student.StudentType.OCCASIONAL,
        )
        result = cancel_sporadic_booking(
            booking=booking,
            performed_by=request.user.get_username() if request.user.is_authenticated else "",
        )
        if result.ok:
            messages.success(request, result.message)
        else:
            messages.error(request, result.message)
        return redirect("transporte:sporadic_booking_list")


class DailyRouteListView(FormView):
    template_name = "transporte/daily_route_list/result.html"
    form_class = DailyRouteListFilterForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.request.GET:
            kwargs["data"] = self.request.GET
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["daily_result"] = None
        context["daily_summary_cards"] = []

        form = context["form"]
        if form.is_bound and form.is_valid():
            route = form.cleaned_data["route"]
            reference_date = form.cleaned_data["date"]
            result = generate_daily_list(route=route, reference_date=reference_date)
            context["daily_result"] = result

            if result.ok:
                summary = result.data["summary"]
                context["daily_summary_cards"] = [
                    ("Passageiros do dia", summary["daily_entries"]),
                    ("Fixos confirmados", summary["fixed_students"]),
                    ("Esporadicos", summary["sporadic_bookings"]),
                    ("Ausencias", summary["reported_absences"]),
                    ("Assentos livres", summary["available_seats"]),
                ]
        return context


class AdminReportView(FormView):
    template_name = "transporte/reports/dashboard.html"
    form_class = AdminReportFilterForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.request.GET:
            kwargs["data"] = self.request.GET
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["report_result"] = None
        context["occupancy_result"] = None
        context["summary_cards"] = []
        form = context["form"]

        if form.is_bound and form.is_valid():
            report_result = generate_admin_report(
                start_date=form.cleaned_data["start_date"],
                end_date=form.cleaned_data["end_date"],
            )
            context["report_result"] = report_result

            if report_result.ok:
                summary = report_result.data["summary"]
                context["summary_cards"] = [
                    ("Alunos totais", summary["students_total"]),
                    ("Alunos fixos", summary["fixed_students_total"]),
                    ("Alunos esporadicos", summary["sporadic_students_total"]),
                    ("Ausencias no periodo", summary["absences_total"]),
                    ("Vagas liberadas", summary["released_absences_total"]),
                    ("Reservas no periodo", summary["bookings_total"]),
                ]

            occupancy_route = form.cleaned_data.get("occupancy_route")
            occupancy_date = form.cleaned_data.get("occupancy_date")
            if occupancy_route and occupancy_date:
                context["occupancy_result"] = generate_daily_list(
                    route=occupancy_route,
                    reference_date=occupancy_date,
                )

        return context
