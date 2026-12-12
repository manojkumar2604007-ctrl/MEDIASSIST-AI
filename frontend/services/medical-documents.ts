import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type { ScopedConsentedPatientListData } from "@/types/clinical-diagnostics";
import type {
  DocumentDownloadUrlData,
  DocumentExtractedField,
  DocumentOcrCapabilityData,
  DocumentOcrJob,
  DocumentStatus,
  DocumentType,
  MedicalDocumentDetail,
  MedicalDocumentListData,
  MedicalDocumentSummary,
} from "@/types/medical-document";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getDocumentOcrCapabilities(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DocumentOcrCapabilityData>> {
  return authorizedRequest<DocumentOcrCapabilityData>("/documents/capabilities", {
    method: "GET",
  });
}

export async function uploadMedicalDocument(
  authorizedRequest: AuthorizedRequestFn,
  input: {
    file: File;
    documentType: DocumentType;
    documentTitle?: string;
    description?: string;
    patientUserId?: string;
    encounterId?: string;
  }
): Promise<ApiResult<MedicalDocumentDetail>> {
  const form = new FormData();
  form.append("file", input.file);
  form.append("document_type", input.documentType);
  if (input.documentTitle?.trim()) {
    form.append("document_title", input.documentTitle.trim());
  }
  if (input.description?.trim()) {
    form.append("description", input.description.trim());
  }
  if (input.patientUserId) {
    form.append("patient_user_id", input.patientUserId);
  }
  if (input.encounterId) {
    form.append("encounter_id", input.encounterId);
  }
  return authorizedRequest<MedicalDocumentDetail>("/documents", {
    method: "POST",
    body: form,
  });
}

export async function listMyMedicalDocuments(
  authorizedRequest: AuthorizedRequestFn,
  params: {
    documentType?: DocumentType;
    documentStatus?: DocumentStatus;
    includeArchived?: boolean;
  } = {}
): Promise<ApiResult<MedicalDocumentListData>> {
  const query = new URLSearchParams();
  if (params.documentType) query.set("document_type", params.documentType);
  if (params.documentStatus) query.set("document_status", params.documentStatus);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<MedicalDocumentListData>(
    `/documents/patient/me${suffix}`,
    { method: "GET" }
  );
}

export async function getMyMedicalDocumentDetail(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<MedicalDocumentDetail>> {
  return authorizedRequest<MedicalDocumentDetail>(
    `/documents/patient/me/${documentId}`,
    { method: "GET" }
  );
}

export async function listDocumentAuthorizedPatients(
  authorizedRequest: AuthorizedRequestFn,
  search?: string
): Promise<ApiResult<ScopedConsentedPatientListData>> {
  const query = search?.trim()
    ? `?search=${encodeURIComponent(search.trim())}`
    : "";
  return authorizedRequest<ScopedConsentedPatientListData>(
    `/documents/doctor/patients${query}`,
    { method: "GET" }
  );
}

export async function listDoctorPatientDocuments(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string,
  params: {
    documentType?: DocumentType;
    documentStatus?: DocumentStatus;
    includeArchived?: boolean;
  } = {}
): Promise<ApiResult<MedicalDocumentListData>> {
  const query = new URLSearchParams();
  if (params.documentType) query.set("document_type", params.documentType);
  if (params.documentStatus) query.set("document_status", params.documentStatus);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<MedicalDocumentListData>(
    `/documents/doctor/patients/${patientUserId}${suffix}`,
    { method: "GET" }
  );
}

export async function getDoctorMedicalDocumentDetail(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<MedicalDocumentDetail>> {
  return authorizedRequest<MedicalDocumentDetail>(
    `/documents/doctor/${documentId}`,
    { method: "GET" }
  );
}

export async function getMedicalDocumentDownloadUrl(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<DocumentDownloadUrlData>> {
  return authorizedRequest<DocumentDownloadUrlData>(
    `/documents/${documentId}/download-url`,
    { method: "GET" }
  );
}

export async function triggerDocumentOcrProcessing(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string,
  reprocess = false
): Promise<ApiResult<DocumentOcrJob>> {
  return authorizedRequest<DocumentOcrJob>(`/documents/${documentId}/process`, {
    method: "POST",
    body: JSON.stringify({ reprocess }),
  });
}

export async function retryDocumentOcrProcessing(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<DocumentOcrJob>> {
  return authorizedRequest<DocumentOcrJob>(`/documents/${documentId}/retry`, {
    method: "POST",
  });
}

export async function archiveMedicalDocument(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<MedicalDocumentSummary>> {
  return authorizedRequest<MedicalDocumentSummary>(
    `/documents/${documentId}/archive`,
    { method: "POST" }
  );
}

export async function acceptExtractedField(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string,
  fieldId: string
): Promise<ApiResult<DocumentExtractedField>> {
  return authorizedRequest<DocumentExtractedField>(
    `/documents/${documentId}/fields/${fieldId}/accept`,
    { method: "POST" }
  );
}

export async function correctExtractedField(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string,
  fieldId: string,
  correctedValue: string
): Promise<ApiResult<DocumentExtractedField>> {
  return authorizedRequest<DocumentExtractedField>(
    `/documents/${documentId}/fields/${fieldId}/correct`,
    {
      method: "POST",
      body: JSON.stringify({ corrected_value: correctedValue }),
    }
  );
}

export async function rejectExtractedField(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string,
  fieldId: string
): Promise<ApiResult<DocumentExtractedField>> {
  return authorizedRequest<DocumentExtractedField>(
    `/documents/${documentId}/fields/${fieldId}/reject`,
    { method: "POST" }
  );
}

export async function completeMedicalDocumentReview(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string,
  reviewNotes?: string
): Promise<ApiResult<MedicalDocumentDetail>> {
  return authorizedRequest<MedicalDocumentDetail>(
    `/documents/${documentId}/complete-review`,
    {
      method: "POST",
      body: JSON.stringify(
        reviewNotes?.trim() ? { review_notes: reviewNotes.trim() } : {}
      ),
    }
  );
}
