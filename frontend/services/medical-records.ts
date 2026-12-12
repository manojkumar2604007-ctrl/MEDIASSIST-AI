import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  AuthorizedPatientListData,
  DiagnosisListData,
  DoctorPatientRecordOverviewData,
  EncounterAmendPayload,
  EncounterCreatePayload,
  EncounterDetail,
  EncounterListData,
  EncounterUpdatePayload,
  ExaminationListData,
  EyeDiagnosisCreatePayload,
  EyeDiagnosisRecord,
  EyeExaminationCreatePayload,
  EyeExaminationRecord,
  EyeMedicalRecordVersionListData,
  PatientEyeMedicalHistory,
  PatientEyeMedicalHistoryPayload,
  PatientTimelineData,
} from "@/types/medical-record";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

// Patient eye history
export async function getMyEyeHistory(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<PatientEyeMedicalHistory>> {
  return authorizedRequest<PatientEyeMedicalHistory>("/medical-records/patient/history", {
    method: "GET",
  });
}

export async function createMyEyeHistory(
  authorizedRequest: AuthorizedRequestFn,
  payload: PatientEyeMedicalHistoryPayload
): Promise<ApiResult<PatientEyeMedicalHistory>> {
  return authorizedRequest<PatientEyeMedicalHistory>("/medical-records/patient/history", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateMyEyeHistory(
  authorizedRequest: AuthorizedRequestFn,
  payload: PatientEyeMedicalHistoryPayload
): Promise<ApiResult<PatientEyeMedicalHistory>> {
  return authorizedRequest<PatientEyeMedicalHistory>("/medical-records/patient/history", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

// Patient encounters & timeline
export async function listMyEncounters(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<EncounterListData>> {
  return authorizedRequest<EncounterListData>("/medical-records/patient/encounters", {
    method: "GET",
  });
}

export async function getMyEncounterDetail(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>(
    `/medical-records/patient/encounters/${encounterId}`,
    { method: "GET" }
  );
}

export async function getMyMedicalTimeline(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<PatientTimelineData>> {
  return authorizedRequest<PatientTimelineData>("/medical-records/patient/timeline", {
    method: "GET",
  });
}

// Doctor consented patients & encounters
export async function listAuthorizedPatients(
  authorizedRequest: AuthorizedRequestFn,
  search?: string
): Promise<ApiResult<AuthorizedPatientListData>> {
  const query = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return authorizedRequest<AuthorizedPatientListData>(
    `/medical-records/doctor/patients${query}`,
    { method: "GET" }
  );
}

export async function getDoctorPatientRecordOverview(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<DoctorPatientRecordOverviewData>> {
  return authorizedRequest<DoctorPatientRecordOverviewData>(
    `/medical-records/doctor/patients/${patientUserId}`,
    { method: "GET" }
  );
}

export async function createDoctorEncounter(
  authorizedRequest: AuthorizedRequestFn,
  payload: EncounterCreatePayload
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>("/medical-records/doctor/encounters", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getDoctorEncounterDetail(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>(
    `/medical-records/doctor/encounters/${encounterId}`,
    { method: "GET" }
  );
}

export async function updateDoctorDraftEncounter(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string,
  payload: EncounterUpdatePayload
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>(
    `/medical-records/doctor/encounters/${encounterId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function finalizeDoctorEncounter(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string,
  finalizationNote?: string | null
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>(
    `/medical-records/doctor/encounters/${encounterId}/finalize`,
    {
      method: "POST",
      body: JSON.stringify(
        finalizationNote ? { finalization_note: finalizationNote } : {}
      ),
    }
  );
}

export async function amendDoctorEncounter(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string,
  payload: EncounterAmendPayload
): Promise<ApiResult<EncounterDetail>> {
  return authorizedRequest<EncounterDetail>(
    `/medical-records/doctor/encounters/${encounterId}/amend`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

// Examinations, diagnoses, and versions
export async function createEncounterExamination(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string,
  payload: EyeExaminationCreatePayload
): Promise<ApiResult<EyeExaminationRecord>> {
  return authorizedRequest<EyeExaminationRecord>(
    `/medical-records/doctor/encounters/${encounterId}/examination`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function listEncounterExaminations(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string
): Promise<ApiResult<ExaminationListData>> {
  return authorizedRequest<ExaminationListData>(
    `/medical-records/encounters/${encounterId}/examination`,
    { method: "GET" }
  );
}

export async function createEncounterDiagnosis(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string,
  payload: EyeDiagnosisCreatePayload
): Promise<ApiResult<EyeDiagnosisRecord>> {
  return authorizedRequest<EyeDiagnosisRecord>(
    `/medical-records/doctor/encounters/${encounterId}/diagnoses`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function listEncounterDiagnoses(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string
): Promise<ApiResult<DiagnosisListData>> {
  return authorizedRequest<DiagnosisListData>(
    `/medical-records/encounters/${encounterId}/diagnoses`,
    { method: "GET" }
  );
}

export async function listEncounterVersions(
  authorizedRequest: AuthorizedRequestFn,
  encounterId: string
): Promise<ApiResult<EyeMedicalRecordVersionListData>> {
  return authorizedRequest<EyeMedicalRecordVersionListData>(
    `/medical-records/encounters/${encounterId}/versions`,
    { method: "GET" }
  );
}
