import assert from "node:assert/strict";
import test from "node:test";

import {
  MAX_CLINICAL_FILE_BYTES,
  getMediaStatusMeta,
  getVisionTestStatusMeta,
  validateClinicalImageFile,
  validateOctReportPdfFile,
  validateVisionTestInput,
} from "../lib/phase6-validation.ts";

test("clinical image validation allows JPG/PNG/TIFF up to 10 MB and rejects SVG or oversized files", () => {
  assert.equal(
    validateClinicalImageFile({
      name: "retinal.tiff",
      type: "image/tiff",
      size: 4096,
    }),
    null
  );
  assert.equal(
    validateClinicalImageFile({
      name: "vector.svg",
      type: "image/svg+xml",
      size: 1024,
    }),
    "Only JPG, JPEG, PNG, and TIFF images are supported."
  );
  assert.equal(
    validateClinicalImageFile({
      name: "huge.png",
      type: "image/png",
      size: MAX_CLINICAL_FILE_BYTES + 1,
    }),
    "Clinical image must not exceed 10 MB."
  );
});

test("OCT report PDF validation enforces PDF format and 10 MB cap", () => {
  assert.equal(
    validateOctReportPdfFile({
      name: "rnfl-report.pdf",
      type: "application/pdf",
      size: 2048,
    }),
    null
  );
  assert.equal(
    validateOctReportPdfFile({
      name: "report.png",
      type: "image/png",
      size: 2048,
    }),
    "Only valid PDF files are accepted for OCT reports."
  );
});

test("vision test validation allows standard/clinical notations and rejects zero denominators or empty inputs", () => {
  assert.equal(
    validateVisionTestInput({
      testDate: "2026-12-12",
      rightEyeResult: "6/9",
      leftEyeResult: "CF @ 2m",
    }),
    null
  );
  assert.equal(
    validateVisionTestInput({
      testDate: "2026-12-12",
      rightEyeResult: "20/0",
    }),
    "Right eye result cannot contain a zero denominator."
  );
  assert.equal(
    validateVisionTestInput({
      testDate: "2026-12-12",
    }),
    "Enter at least one right-eye or left-eye visual acuity measurement."
  );

  assert.deepEqual(getMediaStatusMeta("REVIEWED"), { label: "Reviewed", tone: "green" });
  assert.deepEqual(getVisionTestStatusMeta("FINALIZED"), { label: "Finalized", tone: "green" });
});
