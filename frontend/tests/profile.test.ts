import assert from "node:assert/strict";
import test from "node:test";

import {
  DOCTOR_SPECIALIZATIONS,
  MAX_PROFILE_IMAGE_BYTES,
  formatFieldLabel,
  validateConsultationFee,
  validateExperienceYears,
  validateOptionalDateOfBirth,
  validateOptionalPhone,
  validateProfileImageFile,
  validateRegistrationNumber,
} from "../lib/profile-validation.ts";

test("patient profile field validations reject future DOB and malformed phone", () => {
  assert.equal(validateOptionalDateOfBirth("1995-03-10"), null);
  assert.equal(
    validateOptionalDateOfBirth("2999-01-01"),
    "Date of birth cannot be in the future."
  );

  assert.equal(validateOptionalPhone("+91 98765 43210"), null);
  assert.ok(validateOptionalPhone("abc-invalid")?.includes("7 to 20"));
});

test("doctor profile field validations enforce experience, fee, and registration format", () => {
  assert.ok(DOCTOR_SPECIALIZATIONS.includes("Retina Specialist"));
  assert.ok(DOCTOR_SPECIALIZATIONS.includes("Optometry"));

  assert.equal(validateExperienceYears("10"), null);
  assert.ok(validateExperienceYears("-1")?.includes("between 0 and 80"));

  assert.equal(validateConsultationFee("500.50"), null);
  assert.ok(validateConsultationFee("-50")?.includes("between 0 and 100000"));

  assert.equal(validateRegistrationNumber("MCI-2020-1234"), null);
  assert.ok(validateRegistrationNumber("x")?.includes("4 to 40"));
});

test("profile image validation enforces allowed types and 2 MB limit", () => {
  assert.equal(
    validateProfileImageFile({
      name: "avatar.png",
      type: "image/png",
      size: 1024,
    }),
    null
  );
  assert.equal(
    validateProfileImageFile({
      name: "malware.exe",
      type: "application/octet-stream",
      size: 1024,
    }),
    "Only JPG, JPEG, PNG, and WebP images are supported."
  );
  assert.equal(
    validateProfileImageFile({
      name: "large.jpg",
      type: "image/jpeg",
      size: MAX_PROFILE_IMAGE_BYTES + 1,
    }),
    "Profile image must not exceed 2 MB."
  );
});

test("field label formatting produces readable labels", () => {
  assert.equal(formatFieldLabel("date_of_birth"), "Date Of Birth");
  assert.equal(formatFieldLabel("profile_picture"), "Profile Picture");
});
