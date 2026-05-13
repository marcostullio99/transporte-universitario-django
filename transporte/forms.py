from django import forms

from .models import FixedSeatAssignment, Institution, Route, Seat, Stop, Student, StudentDocument
from .services.reserve_sporadic_seat import get_daily_available_seats


class BaseModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-check-input" if isinstance(
                field.widget, forms.CheckboxInput
            ) else "form-control"
            field.widget.attrs.setdefault("class", css_class)


class InstitutionForm(BaseModelForm):
    class Meta:
        model = Institution
        fields = ["name", "short_name", "city", "is_active"]
        labels = {
            "name": "Nome",
            "short_name": "Nome curto",
            "city": "Cidade",
            "is_active": "Ativa",
        }


class RouteForm(BaseModelForm):
    class Meta:
        model = Route
        fields = ["name", "code", "shift", "origin", "destination", "is_active"]
        labels = {
            "name": "Nome",
            "code": "Codigo",
            "shift": "Turno",
            "origin": "Origem",
            "destination": "Destino",
            "is_active": "Ativa",
        }


class StopForm(BaseModelForm):
    class Meta:
        model = Stop
        fields = ["route", "name", "sequence", "address", "reference", "is_active"]
        labels = {
            "route": "Rota",
            "name": "Nome",
            "sequence": "Ordem",
            "address": "Endereco",
            "reference": "Referencia",
            "is_active": "Ativa",
        }


class StudentForm(BaseModelForm):
    class Meta:
        model = Student
        fields = [
            "full_name",
            "registration_number",
            "student_type",
            "institution",
            "route",
            "primary_stop",
            "phone",
            "email",
            "status",
            "is_approved",
            "notes",
        ]
        labels = {
            "full_name": "Nome completo",
            "registration_number": "Matricula",
            "student_type": "Tipo de aluno",
            "institution": "Instituicao",
            "route": "Rota",
            "primary_stop": "Parada principal",
            "phone": "Telefone",
            "email": "E-mail",
            "status": "Status",
            "is_approved": "Aprovado",
            "notes": "Observacoes",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["primary_stop"].queryset = Stop.objects.select_related("route")
        self.fields["primary_stop"].help_text = (
            "Selecione uma parada compativel com a rota informada."
        )

    def clean(self):
        cleaned_data = super().clean()
        route = cleaned_data.get("route")
        primary_stop = cleaned_data.get("primary_stop")

        if route and primary_stop and primary_stop.route_id != route.id:
            self.add_error(
                "primary_stop",
                "A parada principal precisa pertencer a rota selecionada.",
            )

        return cleaned_data


class StudentDocumentForm(BaseModelForm):
    class Meta:
        model = StudentDocument
        fields = [
            "student",
            "document_type",
            "document_number",
            "issued_on",
            "expires_on",
            "notes",
        ]
        labels = {
            "student": "Aluno",
            "document_type": "Tipo de documento",
            "document_number": "Numero do documento",
            "issued_on": "Emitido em",
            "expires_on": "Vence em",
            "notes": "Observacoes",
        }
        widgets = {
            "issued_on": forms.DateInput(attrs={"type": "date"}),
            "expires_on": forms.DateInput(attrs={"type": "date"}),
        }


class FixedSeatAssignmentForm(BaseModelForm):
    class Meta:
        model = FixedSeatAssignment
        fields = ["student", "seat", "start_date", "end_date", "is_active", "notes"]
        labels = {
            "student": "Aluno",
            "seat": "Assento",
            "start_date": "Data inicial",
            "end_date": "Data final",
            "is_active": "Ativo",
            "notes": "Observacoes",
        }
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.filter(
            student_type=Student.StudentType.FIXED
        )


class SeatStatusForm(BaseModelForm):
    class Meta:
        model = Seat
        fields = ["is_active"]
        labels = {
            "is_active": "Assento ativo",
        }


class SporadicBookingForm(forms.Form):
    student = forms.ModelChoiceField(
        queryset=Student.objects.filter(
            student_type=Student.StudentType.OCCASIONAL,
            status=Student.Status.ACTIVE,
            is_approved=True,
        ).select_related("route"),
        label="Aluno esporadico",
    )
    route = forms.ModelChoiceField(
        queryset=Route.objects.filter(is_active=True),
        label="Rota",
    )
    date = forms.DateField(
        label="Data",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    seat = forms.ModelChoiceField(
        queryset=Seat.objects.none(),
        required=False,
        label="Assento",
        empty_label="Primeiro assento disponivel",
    )
    notes = forms.CharField(
        label="Observacoes",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-check-input" if isinstance(
                field.widget, forms.CheckboxInput
            ) else "form-control"
            field.widget.attrs.setdefault("class", css_class)

        route = None
        booking_date = None

        if self.is_bound:
            route = Route.objects.filter(pk=self.data.get("route")).first()
            try:
                booking_date = self.fields["date"].to_python(self.data.get("date"))
            except forms.ValidationError:
                booking_date = None
        else:
            initial_route = self.initial.get("route")
            initial_date = self.initial.get("date")
            route = initial_route if isinstance(initial_route, Route) else None
            booking_date = initial_date

        self.fields["seat"].help_text = (
            "Deixe em branco para escolher automaticamente o primeiro assento disponivel."
        )

        if route and booking_date:
            available_seats, _ = get_daily_available_seats(
                route=route,
                booking_date=booking_date,
            )
            self.fields["seat"].queryset = available_seats

    def clean(self):
        cleaned_data = super().clean()
        student = cleaned_data.get("student")
        route = cleaned_data.get("route")
        seat = cleaned_data.get("seat")
        booking_date = cleaned_data.get("date")

        if student and route and student.route_id != route.id:
            self.add_error(
                "route",
                "A rota selecionada precisa ser a mesma rota vinculada ao aluno.",
            )

        if route and booking_date and seat:
            available_seats, _ = get_daily_available_seats(
                route=route,
                booking_date=booking_date,
            )
            if not available_seats.filter(pk=seat.pk).exists():
                self.add_error(
                    "seat",
                    "O assento selecionado nao esta disponivel para esta data.",
                )

        return cleaned_data


class DailyRouteListFilterForm(forms.Form):
    route = forms.ModelChoiceField(
        queryset=Route.objects.filter(is_active=True),
        label="Rota",
    )
    date = forms.DateField(
        label="Data",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class AdminReportFilterForm(forms.Form):
    start_date = forms.DateField(
        label="Data inicial",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    end_date = forms.DateField(
        label="Data final",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    occupancy_route = forms.ModelChoiceField(
        queryset=Route.objects.filter(is_active=True),
        required=False,
        label="Rota para ocupacao",
    )
    occupancy_date = forms.DateField(
        required=False,
        label="Data da ocupacao",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        occupancy_route = cleaned_data.get("occupancy_route")
        occupancy_date = cleaned_data.get("occupancy_date")

        if start_date and end_date and end_date < start_date:
            self.add_error(
                "end_date",
                "A data final nao pode ser anterior a data inicial.",
            )

        if occupancy_route and not occupancy_date:
            self.add_error(
                "occupancy_date",
                "Informe a data para consultar a ocupacao da rota.",
            )

        return cleaned_data
