import type {
  AffectedEye,
  ClinicalStatus,
  DiagnosisType,
  EncounterStatus,
  EncounterType,
} from "@/types/medical-record";

export const ENCOUNTER_TYPE_LABELS: Record<EncounterType, string> = {
  INITIAL_CONSULTATION: "Initial Consultation",
  FOLLOW_UP: "Follow-up",
  ROUTINE_EYE_EXAMINATION: "Routine Eye Examination",
  EMERGENCY_CONSULTATION: "Emergency Consultation",
  OTHER: "Other",
};

export const AFFECTED_EYE_LABELS: Record<AffectedEye, string> = {
  RIGHT: "Right Eye (OD)",
  LEFT: "Left Eye (OS)",
  BOTH: "Both Eyes (OU)",
  NOT_SPECIFIED: "Not Specified",
};

export const DIAGNOSIS_TYPE_LABELS: Record<DiagnosisType, string> = {
  CONFIRMED: "Confirmed",
  SUSPECTED: "Suspected",
  DIFFERENTIAL: "Differential",
};

export const CLINICAL_STATUS_LABELS: Record<ClinicalStatus, string> = {
  ACTIVE: "Active",
  RESOLVED: "Resolved",
  UNDER_OBSERVATION: "Under Observation",
};

export function getEncounterStatusMeta(status: EncounterStatus): {
  label: string;
  tone: "amber" | "green" | "blue";
} {
  switch (status) {
    case "FINALIZED":
      return { label: "Finalized", tone: "green" };
    case "AMENDED":
      return { label: "Amended", tone: "blue" };
    default:
      return { label: "Draft", tone: "amber" };
  }
}

export function validateEncounterInput(input: {
  visitDate: string;
  chiefComplaint: string;
}): string | null {
  if (!input.visitDate.trim()) {
    return "Visit date is required.";
  }
  const visit = new Date(`${input.visitDate}T00:00:00Z`);
  if (Number.isNaN(visit.getTime())) {
    return "Enter a valid visit date.";
  }
  const maxDate = new Date();
  maxDate.setUTCDate(maxDate.getUTCDate() + 1);
  if (visit > maxDate) {
    return "Visit date cannot be in the future.";
  }
  if (input.chiefComplaint.trim().length < 2) {
    return "Chief complaint must be at least 2 characters.";
  }
  return null;
}

export function validateExaminationInput(input: {
  examinationDate: string;
  iopRight?: string;
  iopLeft?: string;
  hasAnyFinding: boolean;
}): string | null {
  if (!input.examinationDate.trim()) {
    return "Examination date is required.";
  }
  for (const [label, raw] of [
    ["Right eye IOP", input.iopRight],
    ["Left eye IOP", input.iopLeft],
  ] as const) {
    if (raw !== undefined && raw.trim() !== "") {
      const parsed = Number(raw);
      if (Number.isNaN(parsed) || parsed < 0 || parsed > 100) {
        return `${label} must be between 0 and 100 mmHg.`;
      }
    }
  }
  if (!input.hasAnyFinding) {
    return "Enter at least one examination measurement or clinical finding.";
  }
  return null;
}

export function validateDiagnosisInput(input: {
  conditionName: string;
}): string | null {
  if (input.conditionName.trim().length < 2) {
    return "Condition name must be at least 2 characters.";
  }
  return null;
}

export function validateAmendmentInput(input: {
  changeReason: string;
  hasClinicalChange: boolean;
}): string | null {
  if (input.changeReason.trim().length < 5) {
    return "Please provide an amendment reason of at least 5 characters.";
  }
  if (!input.hasClinicalChange) {
    return "Modify at least one clinical field before saving an amendment.";
  }
  return null;
}
