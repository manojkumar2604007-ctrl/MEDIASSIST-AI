import assert from "node:assert/strict";
import test from "node:test";

import {
  APPOINTMENT_TYPE_LABELS,
  SLOT_DURATION_OPTIONS,
  getAppointmentStatusMeta,
  validateAppointmentBookingInput,
  validateAvailabilityWindowInput,
  validateConsultationCompletionInput,
  validateReasonInput,
} from "../lib/phase10-validation.ts";

test("Phase 10 appointment validation, status badges, and slot durations enforce rules", () => {
  assert.deepEqual(SLOT_DURATION_OPTIONS, [15, 20, 30, 45, 60]);
  assert.equal(APPOINTMENT_TYPE_LABELS.EYE_EXAMINATION, "Eye Examination");

  assert.equal(validateAvailabilityWindowInput("09:00", "13:00", 30), null);
  assert.notEqual(validateAvailabilityWindowInput("14:00", "13:00", 30), null);
  assert.notEqual(validateAvailabilityWindowInput("09:00", "12:00", 25), null);

  assert.equal(
    validateAppointmentBookingInput("doc-1", "2026-12-15T04:00:00Z", "Blurred distance"),
    null
  );
  assert.notEqual(validateAppointmentBookingInput("", "2026-12-15T04:00:00Z", "Check"), null);
  assert.notEqual(validateAppointmentBookingInput("doc-1", "2026-12-15T04:00:00Z", "ab"), null);

  assert.notEqual(validateReasonInput(" "), null);
  assert.notEqual(validateConsultationCompletionInput("ok"), null);
  assert.equal(
    validateConsultationCompletionInput("Completed initial evaluation cleanly."),
    null
  );

  assert.equal(getAppointmentStatusMeta("PENDING").tone, "amber");
  assert.equal(getAppointmentStatusMeta("CONFIRMED").tone, "blue");
  assert.equal(getAppointmentStatusMeta("COMPLETED").tone, "green");
  assert.equal(getAppointmentStatusMeta("REJECTED").tone, "red");
});
