from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction

from transporte.models import AuditLog, Student, StudentDocument

from .results import OperationResult


def register_student(
    *,
    student_data: dict,
    documents_data: list[dict] | None = None,
    performed_by: str = "",
) -> OperationResult:
    documents_data = documents_data or []

    try:
        with transaction.atomic():
            student = Student(**student_data)
            student.full_clean()
            student.save()

            created_documents = []
            for document_data in documents_data:
                document = StudentDocument(student=student, **document_data)
                document.full_clean()
                document.save()
                created_documents.append(document)

            AuditLog.objects.create(
                entity="Student",
                object_id=str(student.pk),
                action=AuditLog.Action.CREATE,
                description=f"Aluno {student.full_name} cadastrado no sistema.",
                performed_by=performed_by,
            )

            return OperationResult.success(
                "Aluno cadastrado com sucesso.",
                status="created",
                data={
                    "student": student,
                    "documents": created_documents,
                },
            )
    except ValidationError as exc:
        return OperationResult.failure(
            "Nao foi possivel cadastrar o aluno.",
            status="validation_error",
            errors=_normalize_validation_error(exc),
        )


def _normalize_validation_error(exc: ValidationError) -> dict[str, list[str]]:
    if hasattr(exc, "message_dict"):
        return {
            field: [str(message) for message in messages]
            for field, messages in exc.message_dict.items()
        }

    errors = defaultdict(list)
    for message in exc.messages:
        errors["__all__"].append(str(message))
    return dict(errors)
