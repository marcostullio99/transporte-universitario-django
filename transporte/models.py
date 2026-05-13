from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Institution(TimeStampedModel):
    name = models.CharField("nome", max_length=150, unique=True)
    short_name = models.CharField("nome curto", max_length=50, blank=True)
    city = models.CharField("cidade", max_length=100, default="Montes Claros")
    is_active = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "instituicao"
        verbose_name_plural = "instituicoes"
        ordering = ["name"]

    def __str__(self):
        return self.short_name or self.name


class Route(TimeStampedModel):
    class Shift(models.TextChoices):
        MORNING = "morning", "Manha"
        AFTERNOON = "afternoon", "Tarde"
        NIGHT = "night", "Noite"
        FULL_DAY = "full_day", "Integral"

    name = models.CharField("nome", max_length=120)
    code = models.CharField("codigo", max_length=30, unique=True)
    shift = models.CharField("turno", max_length=20, choices=Shift.choices)
    origin = models.CharField("origem", max_length=120, default="Montes Claros")
    destination = models.CharField("destino", max_length=120)
    is_active = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "rota"
        verbose_name_plural = "rotas"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_shift_display()})"


class Stop(TimeStampedModel):
    route = models.ForeignKey(
        Route,
        on_delete=models.CASCADE,
        related_name="stops",
        verbose_name="rota",
    )
    name = models.CharField("nome", max_length=120)
    sequence = models.PositiveSmallIntegerField("ordem")
    address = models.CharField("endereco", max_length=200, blank=True)
    reference = models.CharField("referencia", max_length=200, blank=True)
    is_active = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "parada"
        verbose_name_plural = "paradas"
        ordering = ["route__name", "sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "sequence"],
                name="unique_stop_sequence_per_route",
            ),
            models.UniqueConstraint(
                fields=["route", "name"],
                name="unique_stop_name_per_route",
            ),
        ]

    def __str__(self):
        return f"{self.route.name} - {self.sequence}. {self.name}"


class Seat(TimeStampedModel):
    class Side(models.TextChoices):
        LEFT = "left", "Esquerdo"
        RIGHT = "right", "Direito"

    class Position(models.TextChoices):
        WINDOW = "window", "Janela"
        AISLE = "aisle", "Corredor"

    code = models.CharField("codigo", max_length=10, unique=True)
    pair_number = models.PositiveSmallIntegerField("dupla")
    side = models.CharField("lado", max_length=10, choices=Side.choices)
    position = models.CharField("posicao", max_length=10, choices=Position.choices)
    is_active = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "assento"
        verbose_name_plural = "assentos"
        ordering = ["pair_number", "side"]
        constraints = [
            models.UniqueConstraint(
                fields=["pair_number", "side"],
                name="unique_side_per_seat_pair",
            ),
            models.CheckConstraint(
                check=Q(pair_number__gte=1) & Q(pair_number__lte=21),
                name="seat_pair_number_between_1_and_21",
            ),
        ]

    def __str__(self):
        return f"{self.code} - dupla {self.pair_number} ({self.get_position_display()})"


class Student(TimeStampedModel):
    class StudentType(models.TextChoices):
        FIXED = "fixed", "Fixo"
        OCCASIONAL = "occasional", "Esporadico"

    class Status(models.TextChoices):
        ACTIVE = "active", "Ativo"
        INACTIVE = "inactive", "Inativo"

    full_name = models.CharField("nome completo", max_length=150)
    registration_number = models.CharField("matricula", max_length=30, unique=True)
    student_type = models.CharField(
        "tipo de aluno",
        max_length=20,
        choices=StudentType.choices,
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="students",
        verbose_name="instituicao",
    )
    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name="students",
        verbose_name="rota",
    )
    primary_stop = models.ForeignKey(
        Stop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
        verbose_name="parada principal",
    )
    phone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("email", blank=True)
    status = models.CharField(
        "status",
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    is_approved = models.BooleanField("aprovado", default=False)
    notes = models.TextField("observacoes", blank=True)

    class Meta:
        verbose_name = "aluno"
        verbose_name_plural = "alunos"
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.registration_number})"


class StudentDocument(TimeStampedModel):
    class DocumentType(models.TextChoices):
        CPF = "cpf", "CPF"
        RG = "rg", "RG"
        PROOF_OF_ENROLLMENT = "proof_enrollment", "Comprovante de matricula"
        MEDICAL_REPORT = "medical_report", "Laudo medico"
        OTHER = "other", "Outro"

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="documents",
        verbose_name="aluno",
    )
    document_type = models.CharField(
        "tipo de documento",
        max_length=30,
        choices=DocumentType.choices,
    )
    document_number = models.CharField("numero do documento", max_length=50, blank=True)
    issued_on = models.DateField("emitido em", null=True, blank=True)
    expires_on = models.DateField("vence em", null=True, blank=True)
    notes = models.CharField("observacoes", max_length=200, blank=True)

    class Meta:
        verbose_name = "documento do aluno"
        verbose_name_plural = "documentos dos alunos"
        ordering = ["student__full_name", "document_type"]

    def __str__(self):
        return f"{self.student.full_name} - {self.get_document_type_display()}"


class FixedSeatAssignment(TimeStampedModel):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="fixed_seat_assignments",
        verbose_name="aluno",
    )
    seat = models.ForeignKey(
        Seat,
        on_delete=models.PROTECT,
        related_name="fixed_assignments",
        verbose_name="assento",
    )
    start_date = models.DateField("data inicial")
    end_date = models.DateField("data final", null=True, blank=True)
    is_active = models.BooleanField("ativo", default=True)
    notes = models.CharField("observacoes", max_length=200, blank=True)

    class Meta:
        verbose_name = "assento fixo"
        verbose_name_plural = "assentos fixos"
        ordering = ["student__full_name", "-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["seat"],
                condition=Q(is_active=True),
                name="unique_active_fixed_seat_per_seat",
            ),
            models.UniqueConstraint(
                fields=["student"],
                condition=Q(is_active=True),
                name="unique_active_fixed_seat_per_student",
            ),
        ]

    def clean(self):
        if self.student_id and self.student.student_type != Student.StudentType.FIXED:
            raise ValidationError(
                {"student": "Somente alunos fixos podem ter assento fixo."}
            )

        if self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {"end_date": "A data final nao pode ser anterior a data inicial."}
            )

    def __str__(self):
        return f"{self.student.full_name} - {self.seat.code}"


class Absence(TimeStampedModel):
    class Status(models.TextChoices):
        REPORTED = "reported", "Informada"
        CONFIRMED = "confirmed", "Confirmada"
        CANCELLED = "cancelled", "Cancelada"

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="absences",
        verbose_name="aluno",
    )
    date = models.DateField("data")
    status = models.CharField(
        "status",
        max_length=15,
        choices=Status.choices,
        default=Status.REPORTED,
    )
    release_seat = models.BooleanField("liberar assento", default=True)
    reason = models.CharField("motivo", max_length=200, blank=True)

    class Meta:
        verbose_name = "ausencia"
        verbose_name_plural = "ausencias"
        ordering = ["-date", "student__full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "date"],
                name="unique_absence_per_student_and_date",
            )
        ]

    def clean(self):
        if self.student_id and self.student.student_type != Student.StudentType.FIXED:
            raise ValidationError(
                {"student": "A ausencia diaria se aplica apenas a alunos fixos."}
            )

    def __str__(self):
        return f"{self.student.full_name} - ausencia em {self.date:%d/%m/%Y}"


class DailyBooking(TimeStampedModel):
    class BookingType(models.TextChoices):
        REGULAR = "regular", "Regular"
        RELEASED = "released", "Vaga liberada"
        FREE = "free", "Vaga livre"

    class Status(models.TextChoices):
        BOOKED = "booked", "Reservada"
        CANCELLED = "cancelled", "Cancelada"
        USED = "used", "Utilizada"

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="daily_bookings",
        verbose_name="aluno",
    )
    seat = models.ForeignKey(
        Seat,
        on_delete=models.PROTECT,
        related_name="daily_bookings",
        verbose_name="assento",
    )
    route = models.ForeignKey(
        Route,
        on_delete=models.PROTECT,
        related_name="daily_bookings",
        verbose_name="rota",
    )
    date = models.DateField("data")
    booking_type = models.CharField(
        "tipo de reserva",
        max_length=20,
        choices=BookingType.choices,
    )
    status = models.CharField(
        "status",
        max_length=15,
        choices=Status.choices,
        default=Status.BOOKED,
    )
    notes = models.CharField("observacoes", max_length=200, blank=True)

    class Meta:
        verbose_name = "reserva diaria"
        verbose_name_plural = "reservas diarias"
        ordering = ["-date", "seat__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["seat", "date"],
                condition=Q(status__in=["booked", "used"]),
                name="unique_active_booking_per_seat_and_date",
            ),
            models.UniqueConstraint(
                fields=["student", "date"],
                condition=Q(status__in=["booked", "used"]),
                name="unique_active_booking_per_student_and_date",
            ),
        ]

    def clean(self):
        if self.student_id and self.route_id and self.student.route_id != self.route_id:
            raise ValidationError(
                {"route": "A rota da reserva deve ser a mesma rota do aluno."}
            )

    def __str__(self):
        return (
            f"{self.student.full_name} - {self.date:%d/%m/%Y} - {self.seat.code}"
        )


class AuditLog(TimeStampedModel):
    class Action(models.TextChoices):
        CREATE = "create", "Criacao"
        UPDATE = "update", "Atualizacao"
        DELETE = "delete", "Exclusao"
        BOOKING = "booking", "Reserva"
        CANCELLATION = "cancellation", "Cancelamento"

    entity = models.CharField("entidade", max_length=50)
    object_id = models.CharField("identificador do objeto", max_length=50)
    action = models.CharField("acao", max_length=20, choices=Action.choices)
    description = models.TextField("descricao")
    performed_by = models.CharField("responsavel", max_length=150, blank=True)
    performed_at = models.DateTimeField("executado em", auto_now_add=True)

    class Meta:
        verbose_name = "log de auditoria"
        verbose_name_plural = "logs de auditoria"
        ordering = ["-performed_at"]

    def __str__(self):
        return f"{self.get_action_display()} em {self.entity} ({self.object_id})"

