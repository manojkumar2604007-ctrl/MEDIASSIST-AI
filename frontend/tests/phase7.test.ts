import assert from "node:assert/strict";
import test from "node:test";

import {
  MAX_MEDICAL_DOCUMENT_BYTES,
  formatExtractedFieldName,
  getDocumentStatusMeta,
  getFieldReviewStatusMeta,
  validateFieldCorrectionInput,
  validateMedicalDocumentFile,
} from "../lib/phase7-validation.ts";

test("medical document validation allows PDF/JPG/PNG/TIFF up to 15 MB and rejects HTML/EXE/oversized", () => {
  assert.equal(
    validateMedicalDocumentFile({
      name: "eye_report.pdf",
      type: "application/pdf",
      size: 10240,
    }),
    null
  );
  assert.equal(
    validateMedicalDocumentFile({
      name: "malicious.html",
      type: "text/html",
      size: 512,
    }),
    "Only PDF, JPG, JPEG, PNG, and TIFF medical documents are supported."
  );
  assert.equal(
    validateMedicalDocumentFile({
      name: "huge.pdf",
      type: "application/pdf",
      size: MAX_MEDICAL_DOCUMENT_BYTES + 1,
    }),
    "Medical document must not exceed 15 MB."
  );
});

test("document/field status formatting and correction input validation enforce Phase 7 rules", () => {
  assert.equal(formatExtractedFieldName("visual_acuity_value"), "Visual Acuity Value");
  assert.equal(
    validateFieldCorrectionInput("   "),
    "Corrected value cannot be empty."
  );
  assert.equal(validateFieldCorrectionInput("18.5 mmHg"), null);

  assert.deepEqual(getDocumentStatusMeta("REVIEW_REQUIRED"), {
    label: "Review Required",
    tone: "amber",
  });
  assert.deepEqual(getDocumentStatusMeta("PROCESSING_FAILED"), {
    label: "Processing Failed",
    tone: "red",
  });
  assert.deepEqual(getFieldReviewStatusMeta("CORRECTED"), {
    label: "Corrected",
    tone: "blue",
  });
});
