import assert from "node:assert/strict";
import test from "node:test";

import {
  getDashboardPathForRole,
  validateConfirmPassword,
  validateEmail,
  validateFullName,
  validatePassword,
} from "../lib/auth-validation.ts";

test("login and registration email validation rejects invalid addresses", () => {
  assert.equal(validateEmail(""), "Email address is required.");
  assert.equal(validateEmail("invalid-email"), "Enter a valid email address.");
  assert.equal(validateEmail("doctor@clinic.org"), null);
});

test("registration full name validation enforces min and max bounds", () => {
  assert.equal(validateFullName("A"), "Full name must be at least 2 characters.");
  assert.equal(validateFullName("  Asha Verma  "), null);
  assert.equal(
    validateFullName("x".repeat(151)),
    "Full name must not exceed 150 characters."
  );
});

test("password validation enforces minimum 10 chars and confirmation match", () => {
  assert.equal(validatePassword(""), "Password is required.");
  assert.equal(
    validatePassword("short123"),
    "Password must be at least 10 characters long."
  );
  assert.equal(
    validatePassword("a".repeat(129)),
    "Password must not exceed 128 characters."
  );
  assert.equal(validatePassword("StrongEyePass1!"), null);

  assert.equal(
    validateConfirmPassword("StrongEyePass1!", "Mismatch123!"),
    "Passwords do not match."
  );
  assert.equal(
    validateConfirmPassword("StrongEyePass1!", "StrongEyePass1!"),
    null
  );
});

test("role-based redirects map each role to its dedicated dashboard", () => {
  assert.equal(getDashboardPathForRole("patient"), "/patient/dashboard");
  assert.equal(getDashboardPathForRole("doctor"), "/doctor/dashboard");
  assert.equal(getDashboardPathForRole("admin"), "/admin/dashboard");
});
