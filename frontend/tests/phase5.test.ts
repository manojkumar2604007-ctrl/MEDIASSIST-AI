import assert from "node:assert/strict";
import test from "node:test";

import {
  getEncounterStatusMeta,
  validateAmendmentInput,
  validateDiagnosisInput,
  validateEncounterInput,
  validateExaminationInput,
} from "../lib/phase5-validation.ts";

test("encounter input validation checks visit date and chief complaint", () => {
  assert.equal(
    validateEncounterInput({ visitDate: "", chiefComplaint: "Blurred vision" }),
    "Visit date is required."
  );
  assert.equal(
    validateEncounterInput({ visitDate: "2099-01-01", chiefComplaint: "Blurred vision" }),
    "Visit date cannot be in the future."
  );
  assert.equal(
    validateEncounterInput({ visitDate: "2026-12-10", chiefComplaint: "A" }),
    "Chief complaint must be at least 2 characters."
  );
  assert.equal(
    validateEncounterInput({ visitDate: "2026-12-10", chiefComplaint: "Blurred near vision" }),
    null
  );
});

test("examination validation enforces valid optional IOP range and non-empty finding", () => {
  assert.equal(
    validateExaminationInput({
      examinationDate: "2026-12-10",
      iopRight: "140",
      hasAnyFinding: true,
    }),
    "Right eye IOP must be between 0 and 100 mmHg."
  );
  assert.equal(
    validateExaminationInput({
      examinationDate: "2026-12-10",
      iopRight: "",
      iopLeft: "",
      hasAnyFinding: false,
    }),
    "Enter at least one examination measurement or clinical finding."
  );
  assert.equal(
    validateExaminationInput({
      examinationDate: "2026-12-10",
      iopRight: "18.5",
      hasAnyFinding: true,
    }),
    null
  );
});

test("diagnosis, amendment validation, and encounter status metadata enforce Phase 5 rules", () => {
  assert.equal(
    validateDiagnosisInput({ conditionName: "X" }),
    "Condition name must be at least 2 characters."
  );
  assert.equal(
    validateDiagnosisInput({ conditionName: "Primary Open-Angle Glaucoma" }),
    null
  );

  assert.equal(
    validateAmendmentInput({ changeReason: "ok", hasClinicalChange: true }),
    "Please provide an amendment reason of at least 5 characters."
  );
  assert.equal(
    validateAmendmentInput({
      changeReason: "Added pachymetry clarification",
      hasClinicalChange: false,
    }),
    "Modify at least one clinical field before saving an amendment."
  );
  assert.equal(
    validateAmendmentInput({
      changeReason: "Added pachymetry clarification",
      hasClinicalChange: true,
    }),
    null
  );

  assert.deepEqual(getEncounterStatusMeta("DRAFT"), { label: "Draft", tone: "amber" });
  assert.deepEqual(getEncounterStatusMeta("FINALIZED"), { label: "Finalized", tone: "green" });
  assert.deepEqual(getEncounterStatusMeta("AMENDED"), { label: "Amended", tone: "blue" });
});
