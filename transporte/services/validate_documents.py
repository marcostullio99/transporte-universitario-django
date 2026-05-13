from datetime import date

from transporte.models import Student, StudentDocument

from .results import OperationResult


def validate_documents(
    *,
    student: Student,
    reference_date: date | None = None,
) -> OperationResult:
    reference_date = reference_date or date.today()

    required_document_types = {
        StudentDocument.DocumentType.CPF,
        StudentDocument.DocumentType.PROOF_OF_ENROLLMENT,
    }

    documents = list(student.documents.all())
    existing_types = {document.document_type for document in documents}

    missing_types = sorted(required_document_types - existing_types)
    expired_documents = [
        document
        for document in documents
        if document.expires_on and document.expires_on < reference_date
    ]

    errors: dict[str, list[str]] = {}
    if missing_types:
        errors["documents"] = [
            f"Documento obrigatorio ausente: {StudentDocument.DocumentType(value).label}."
            for value in missing_types
        ]
    if expired_documents:
        errors["documents"] = errors.get("documents", []) + [
            f"Documento vencido: {document.get_document_type_display()}."
            for document in expired_documents
        ]

    data = {
        "student": student,
        "documents": documents,
        "missing_document_types": missing_types,
        "expired_documents": expired_documents,
        "reference_date": reference_date,
    }

    if errors:
        return OperationResult.failure(
            "Documentacao pendente ou vencida.",
            status="invalid",
            errors=errors,
            data=data,
        )

    return OperationResult.success(
        "Documentacao valida.",
        status="valid",
        data=data,
    )
