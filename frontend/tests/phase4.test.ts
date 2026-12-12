import assert from "node:assert/strict";
import test from "node:test";

import {
  CONSENT_SCOPE_OPTIONS,
  MAX_VERIFICATION_DOC_BYTES,
  getVerificationStatusMeta,
  validateConsentGrantInput,
  validateVerificationDocumentFile,
} from "../lib/phase4-validation.ts";

test("verification document validation allows PDF/JPG/PNG up to 5 MB and rejects invalid files", () => {
  assert.equal(
    validateVerificationDocumentFile({
      name: "certificate.pdf",
      type: "application/pdf",
      size: 2048,
    }),
    null
  );
  assert.equal(
    validateVerificationDocumentFile({
      name: "malware.exe",
      type: "application/octet-stream",
      size: 1024,
    }),
    "Only PDF, JPG, JPEG, and PNG documents are supported."
  );
  assert.equal(
    validateVerificationDocumentFile({
      name: "oversized.pdf",
      type: "application/pdf",
      size: MAX_VERIFICATION_DOC_BYTES + 1,
    }),
    "Verification document must not exceed 5 MB."
  );
});

test("consent grant validation requires verified doctor, scopes, future expiry, and explicit confirmation", () => {
  assert.equal(CONSENT_SCOPE_OPTIONS.length, 5);

  assert.equal(
    validateConsentGrantInput({
      doctorUserId: "",
      scopes: ["EYE_MEDICAL_RECORDS"],
      expiresAt: "",
      confirmed: true,
    }),
    "Please select a verified doctor."
  );
  assert.equal(
    validateConsentGrantInput({
      doctorUserId: "doc-1",
      scopes: [],
      expiresAt: "",
      confirmed: true,
    }),
    "Select at least one record access scope."
  );
  assert.equal(
    validateConsentGrantInput({
      doctorUserId: "doc-1",
      scopes: ["EYE_MEDICAL_RECORDS"],
      expiresAt: "2020-01-01T00:00",
      confirmed: true,
    }),
    "Consent expiry date must be in the future."
  );
  assert.equal(
    validateConsentGrantInput({
      doctorUserId: "doc-1",
      scopes: ["EYE_MEDICAL_RECORDS", "OCT_REPORTS"],
      expiresAt: "2099-01-01T00:00",
      confirmed: false,
    }),
    "Please confirm explicit consent before granting access."
  );
  assert.equal(
    validateConsentGrantInput({
      doctorUserId: "doc-1",
      scopes: ["EYE_MEDICAL_RECORDS", "OCT_REPORTS"],
      expiresAt: "2099-01-01T00:00",
      confirmed: true,
    }),
    null
  );
});

test("verification status metadata maps all 5 Phase 4 statuses accurately", () => {
  assert.deepEqual(getVerificationStatusMeta("pending"), {
    label: "Pending",
    tone: "amber",
  });
  assert.deepEqual(getVerificationStatusMeta("under_review"), {
    label: "Under Review",
    tone: "blue",
  });
  assert.deepEqual(getVerificationStatusMeta("verified"), {
    label: "Verified",
    tone: "green",
  });
  assert.deepEqual(getVerificationStatusMeta("rejected"), {
    label: "Rejected",
    tone: "red",
  });
  assert.deepEqual(getVerificationStatusMeta("resubmission_required"), {
    label: "Resubmission Required",
    tone: "amber",
  });
});
