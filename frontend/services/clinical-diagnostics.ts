import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  FundusImage,
  FundusImageListData,
  FundusImageType,
  OctRecord,
  OctRecordListData,
  OctScanType,
  ScopedConsentedPatientListData,
  SignedClinicalFileUrlData,
  VisionTestCreatePayload,
  VisionTestListData,
  VisionTestRecord,
  VisionTestUpdatePayload,
} from "@/types/clinical-diagnostics";
import type { AffectedEye } from "@/types/medical-record";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

// ------------------------------------------------------------------
// Fundus Imaging
// ------------------------------------------------------------------
export async function uploadFundusImage(
  authorizedRequest: AuthorizedRequestFn,
  input: {
    file: File;
    eyeSide: AffectedEye;
    imageType: FundusImageType;
    patientUserId?: string;
    encounterId?: string;
    capturedAt?: string;
    imageDescription?: string;
  }
): Promise<ApiResult<FundusImage>> {
  const form = new FormData();
  form.append("file", input.file);
  form.append("eye_side", input.eyeSide);
  form.append("image_type", input.imageType);
  if (input.patientUserId) form.append("patient_user_id", input.patientUserId);
  if (input.encounterId) form.append("encounter_id", input.encounterId);
  if (input.capturedAt) form.append("captured_at", input.capturedAt);
  if (input.imageDescription?.trim()) {
    form.append("image_description", input.imageDescription.trim());
  }
  return authorizedRequest<FundusImage>("/fundus", {
    method: "POST",
    body: form,
  });
}

export async function listMyFundusImages(
  authorizedRequest: AuthorizedRequestFn,
  params: { eyeSide?: AffectedEye; includeArchived?: boolean } = {}
): Promise<ApiResult<FundusImageListData>> {
  const query = new URLSearchParams();
  if (params.eyeSide) query.set("eye_side", params.eyeSide);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<FundusImageListData>(`/fundus/patient/me${suffix}`, {
    method: "GET",
  });
}

export async function listFundusAuthorizedPatients(
  authorizedRequest: AuthorizedRequestFn,
  search?: string
): Promise<ApiResult<ScopedConsentedPatientListData>> {
  const query = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return authorizedRequest<ScopedConsentedPatientListData>(
    `/fundus/doctor/patients${query}`,
    { method: "GET" }
  );
}

export async function listDoctorPatientFundusImages(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string,
  params: { eyeSide?: AffectedEye; includeArchived?: boolean } = {}
): Promise<ApiResult<FundusImageListData>> {
  const query = new URLSearchParams();
  if (params.eyeSide) query.set("eye_side", params.eyeSide);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<FundusImageListData>(
    `/fundus/doctor/patients/${patientUserId}${suffix}`,
    { method: "GET" }
  );
}

export async function getFundusSignedUrl(
  authorizedRequest: AuthorizedRequestFn,
  imageId: string
): Promise<ApiResult<SignedClinicalFileUrlData>> {
  return authorizedRequest<SignedClinicalFileUrlData>(`/fundus/${imageId}/url`, {
    method: "GET",
  });
}

export async function updateFundusClinicianNotes(
  authorizedRequest: AuthorizedRequestFn,
  imageId: string,
  clinicianNotes: string
): Promise<ApiResult<FundusImage>> {
  return authorizedRequest<FundusImage>(`/fundus/${imageId}/notes`, {
    method: "PATCH",
    body: JSON.stringify({ clinician_notes: clinicianNotes }),
  });
}

export async function archiveFundusImage(
  authorizedRequest: AuthorizedRequestFn,
  imageId: string
): Promise<ApiResult<FundusImage>> {
  return authorizedRequest<FundusImage>(`/fundus/${imageId}/archive`, {
    method: "POST",
  });
}

// ------------------------------------------------------------------
// OCT Management
// ------------------------------------------------------------------
export async function uploadOctRecord(
  authorizedRequest: AuthorizedRequestFn,
  input: {
    scanFile: File;
    eyeSide: AffectedEye;
    scanType: OctScanType;
    scanDate: string;
    patientUserId?: string;
    encounterId?: string;
    deviceManufacturer?: string;
    deviceModel?: string;
    reportFile?: File | null;
  }
): Promise<ApiResult<OctRecord>> {
  const form = new FormData();
  form.append("scan_file", input.scanFile);
  form.append("eye_side", input.eyeSide);
  form.append("scan_type", input.scanType);
  form.append("scan_date", input.scanDate);
  if (input.patientUserId) form.append("patient_user_id", input.patientUserId);
  if (input.encounterId) form.append("encounter_id", input.encounterId);
  if (input.deviceManufacturer?.trim()) {
    form.append("device_manufacturer", input.deviceManufacturer.trim());
  }
  if (input.deviceModel?.trim()) {
    form.append("device_model", input.deviceModel.trim());
  }
  if (input.reportFile) {
    form.append("report_file", input.reportFile);
  }
  return authorizedRequest<OctRecord>("/oct", {
    method: "POST",
    body: form,
  });
}

export async function listMyOctRecords(
  authorizedRequest: AuthorizedRequestFn,
  params: { eyeSide?: AffectedEye; includeArchived?: boolean } = {}
): Promise<ApiResult<OctRecordListData>> {
  const query = new URLSearchParams();
  if (params.eyeSide) query.set("eye_side", params.eyeSide);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<OctRecordListData>(`/oct/patient/me${suffix}`, {
    method: "GET",
  });
}

export async function listOctAuthorizedPatients(
  authorizedRequest: AuthorizedRequestFn,
  search?: string
): Promise<ApiResult<ScopedConsentedPatientListData>> {
  const query = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return authorizedRequest<ScopedConsentedPatientListData>(
    `/oct/doctor/patients${query}`,
    { method: "GET" }
  );
}

export async function listDoctorPatientOctRecords(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string,
  params: { eyeSide?: AffectedEye; includeArchived?: boolean } = {}
): Promise<ApiResult<OctRecordListData>> {
  const query = new URLSearchParams();
  if (params.eyeSide) query.set("eye_side", params.eyeSide);
  if (params.includeArchived) query.set("include_archived", "true");
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<OctRecordListData>(
    `/oct/doctor/patients/${patientUserId}${suffix}`,
    { method: "GET" }
  );
}

export async function getOctScanSignedUrl(
  authorizedRequest: AuthorizedRequestFn,
  recordId: string
): Promise<ApiResult<SignedClinicalFileUrlData>> {
  return authorizedRequest<SignedClinicalFileUrlData>(`/oct/${recordId}/scan-url`, {
    method: "GET",
  });
}

export async function getOctReportSignedUrl(
  authorizedRequest: AuthorizedRequestFn,
  recordId: string
): Promise<ApiResult<SignedClinicalFileUrlData>> {
  return authorizedRequest<SignedClinicalFileUrlData>(`/oct/${recordId}/report-url`, {
    method: "GET",
  });
}

export async function updateOctObservations(
  authorizedRequest: AuthorizedRequestFn,
  recordId: string,
  clinicianObservations: string
): Promise<ApiResult<OctRecord>> {
  return authorizedRequest<OctRecord>(`/oct/${recordId}/observations`, {
    method: "PATCH",
    body: JSON.stringify({ clinician_observations: clinicianObservations }),
  });
}

export async function archiveOctRecord(
  authorizedRequest: AuthorizedRequestFn,
  recordId: string
): Promise<ApiResult<OctRecord>> {
  return authorizedRequest<OctRecord>(`/oct/${recordId}/archive`, {
    method: "POST",
  });
}

// ------------------------------------------------------------------
// Vision Tests
// ------------------------------------------------------------------
export async function createVisionTest(
  authorizedRequest: AuthorizedRequestFn,
  payload: VisionTestCreatePayload
): Promise<ApiResult<VisionTestRecord>> {
  return authorizedRequest<VisionTestRecord>("/vision-tests", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listMyVisionTests(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<VisionTestListData>> {
  return authorizedRequest<VisionTestListData>("/vision-tests/patient/me", {
    method: "GET",
  });
}

export async function getMyVisionTestHistory(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<VisionTestListData>> {
  return authorizedRequest<VisionTestListData>("/vision-tests/patient/me/history", {
    method: "GET",
  });
}

export async function listVisionTestAuthorizedPatients(
  authorizedRequest: AuthorizedRequestFn,
  search?: string
): Promise<ApiResult<ScopedConsentedPatientListData>> {
  const query = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return authorizedRequest<ScopedConsentedPatientListData>(
    `/vision-tests/doctor/patients${query}`,
    { method: "GET" }
  );
}

export async function listDoctorPatientVisionTests(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<VisionTestListData>> {
  return authorizedRequest<VisionTestListData>(
    `/vision-tests/doctor/patients/${patientUserId}`,
    { method: "GET" }
  );
}

export async function updateVisionTest(
  authorizedRequest: AuthorizedRequestFn,
  testId: string,
  payload: VisionTestUpdatePayload
): Promise<ApiResult<VisionTestRecord>> {
  return authorizedRequest<VisionTestRecord>(`/vision-tests/${testId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function finalizeVisionTest(
  authorizedRequest: AuthorizedRequestFn,
  testId: string
): Promise<ApiResult<VisionTestRecord>> {
  return authorizedRequest<VisionTestRecord>(`/vision-tests/${testId}/finalize`, {
    method: "POST",
  });
}
