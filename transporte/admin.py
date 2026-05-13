from django.contrib import admin

from .models import (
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


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "city", "is_active")
    list_filter = ("is_active", "city")
    search_fields = ("name", "short_name")


class StopInline(admin.TabularInline):
    model = Stop
    extra = 0


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "shift", "origin", "destination", "is_active")
    list_filter = ("shift", "is_active")
    search_fields = ("name", "code", "origin", "destination")
    inlines = [StopInline]


@admin.register(Stop)
class StopAdmin(admin.ModelAdmin):
    list_display = ("name", "route", "sequence", "is_active")
    list_filter = ("route", "is_active")
    search_fields = ("name", "address", "reference")
    ordering = ("route", "sequence")


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ("code", "pair_number", "side", "position", "is_active")
    list_filter = ("side", "position", "is_active")
    search_fields = ("code",)
    ordering = ("pair_number", "side")


class StudentDocumentInline(admin.TabularInline):
    model = StudentDocument
    extra = 0


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "registration_number",
        "student_type",
        "institution",
        "route",
        "primary_stop",
        "status",
    )
    list_filter = ("student_type", "status", "institution", "route")
    search_fields = ("full_name", "registration_number", "email", "phone")
    autocomplete_fields = ("institution", "route", "primary_stop")
    inlines = [StudentDocumentInline]


@admin.register(StudentDocument)
class StudentDocumentAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "document_type",
        "document_number",
        "issued_on",
        "expires_on",
    )
    list_filter = ("document_type",)
    search_fields = ("student__full_name", "document_number")
    autocomplete_fields = ("student",)


@admin.register(FixedSeatAssignment)
class FixedSeatAssignmentAdmin(admin.ModelAdmin):
    list_display = ("student", "seat", "start_date", "end_date", "is_active")
    list_filter = ("is_active", "seat")
    search_fields = ("student__full_name", "seat__code")
    autocomplete_fields = ("student", "seat")


@admin.register(Absence)
class AbsenceAdmin(admin.ModelAdmin):
    list_display = ("student", "date", "status", "release_seat")
    list_filter = ("status", "release_seat", "date")
    search_fields = ("student__full_name", "reason")
    autocomplete_fields = ("student",)
    date_hierarchy = "date"


@admin.register(DailyBooking)
class DailyBookingAdmin(admin.ModelAdmin):
    list_display = ("student", "seat", "route", "date", "booking_type", "status")
    list_filter = ("booking_type", "status", "route", "date")
    search_fields = ("student__full_name", "seat__code", "notes")
    autocomplete_fields = ("student", "seat", "route")
    date_hierarchy = "date"


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("entity", "object_id", "action", "performed_by", "performed_at")
    list_filter = ("action", "entity", "performed_at")
    search_fields = ("entity", "object_id", "description", "performed_by")
    readonly_fields = (
        "entity",
        "object_id",
        "action",
        "description",
        "performed_by",
        "performed_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
