"use client";

import { useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Loader2,
  Stethoscope,
} from "lucide-react";
import Link from "next/link";

import { BrandLogo } from "@/components/common/brand-logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  MIN_PASSWORD_LENGTH,
  validateConfirmPassword,
  validateEmail,
  validateFullName,
  validatePassword,
} from "@/lib/auth-validation";
import { registerDoctorRequest } from "@/services/auth";

export function DoctorRegisterForm() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [registeredInfo, setRegisteredInfo] = useState<{
    email: string;
    verificationStatus: string;
  } | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const nameErr = validateFullName(fullName);
    if (nameErr) {
      setFormError(nameErr);
      return;
    }
    const emailErr = validateEmail(email);
    if (emailErr) {
      setFormError(emailErr);
      return;
    }
    const pwdErr = validatePassword(password);
    if (pwdErr) {
      setFormError(pwdErr);
      return;
    }
    const confirmErr = validateConfirmPassword(password, confirmPassword);
    if (confirmErr) {
      setFormError(confirmErr);
      return;
    }
    if (!acceptedTerms) {
      setFormError("Please acknowledge the terms and privacy notice before registering.");
      return;
    }

    setFormError(null);
    setSubmitting(true);

    try {
      const result = await registerDoctorRequest({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        confirm_password: confirmPassword,
      });

      if (result.ok && result.data) {
        setRegisteredInfo({
          email: result.data.user.email,
          verificationStatus: result.data.verification_status,
        });
        setPassword("");
        setConfirmPassword("");
        return;
      }

      setFormError(result.errorMessage || "Unable to complete clinician registration.");
    } finally {
      setSubmitting(false);
    }
  };

  if (registeredInfo) {
    return (
      <Card className="w-full max-w-md border-emerald-200 shadow-lg shadow-emerald-950/5">
        <CardHeader className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </div>
            <Badge tone="amber">Verification: {registeredInfo.verificationStatus}</Badge>
          </div>
          <CardTitle className="text-2xl">Doctor Account Created</CardTitle>
          <CardDescription>
            Clinician account created for{" "}
            <span className="font-medium text-slate-900">{registeredInfo.email}</span>.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs leading-relaxed text-amber-950">
            Your doctor account will remain pending until credential verification is
            completed.
          </div>
          <Link
            href="/login"
            className="inline-flex h-11 w-full items-center justify-center rounded-lg bg-[#0f3460] px-6 text-sm font-medium text-white transition-colors hover:bg-[#16447c]"
          >
            Continue to Sign In
          </Link>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="w-full max-w-md border-sky-100 shadow-lg shadow-sky-950/5">
      <CardHeader className="space-y-4 pb-4">
        <div className="flex items-center justify-between gap-2">
          <BrandLogo subtitle="Clinician Registration" />
          <Badge tone="darkBlue">Doctor</Badge>
        </div>
        <div className="space-y-1">
          <CardTitle className="text-2xl">Create Clinician Account</CardTitle>
          <CardDescription>
            Register as an ophthalmologist or optometrist collaborating on MediAssist AI.
          </CardDescription>
        </div>
      </CardHeader>

      <CardContent>
        <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-3 text-xs leading-relaxed text-amber-950">
          <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <span>
            Your doctor account will remain pending until credential verification is
            completed.
          </span>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
          {formError ? (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          ) : null}

          <div className="space-y-1.5">
            <label htmlFor="doctor-full-name" className="block text-sm font-medium text-slate-700">
              Full name
            </label>
            <input
              id="doctor-full-name"
              name="full_name"
              type="text"
              autoComplete="name"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Dr. Rohan Mehta"
              disabled={submitting}
              className="h-11 w-full rounded-lg border border-slate-200 bg-white px-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="doctor-email" className="block text-sm font-medium text-slate-700">
              Clinical email address
            </label>
            <input
              id="doctor-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="dr.mehta@eyeclinic.org"
              disabled={submitting}
              className="h-11 w-full rounded-lg border border-slate-200 bg-white px-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="doctor-password" className="block text-sm font-medium text-slate-700">
              Password (minimum {MIN_PASSWORD_LENGTH} characters)
            </label>
            <div className="relative">
              <input
                id="doctor-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 10 characters"
                disabled={submitting}
                className="h-11 w-full rounded-lg border border-slate-200 bg-white pl-3.5 pr-11 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-500 hover:text-slate-800"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="doctor-confirm-password"
              className="block text-sm font-medium text-slate-700"
            >
              Confirm password
            </label>
            <input
              id="doctor-confirm-password"
              name="confirm_password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your password"
              disabled={submitting}
              className="h-11 w-full rounded-lg border border-slate-200 bg-white px-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60"
            />
          </div>

          <label className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={acceptedTerms}
              onChange={(e) => setAcceptedTerms(e.target.checked)}
              disabled={submitting}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#0f3460] focus:ring-sky-500"
            />
            <span>
              I acknowledge the MediAssist AI Terms of Use and Privacy Notice, and
              understand that patient record access requires later verification phases.
            </span>
          </label>

          <Button type="submit" size="lg" className="w-full" disabled={submitting}>
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Creating account...
              </>
            ) : (
              <>
                <Stethoscope className="h-4 w-4" aria-hidden="true" />
                Register as Doctor
              </>
            )}
          </Button>
        </form>

        <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-600">
          <Link href="/register" className="font-medium text-slate-700 hover:text-[#0f3460]">
            Change role
          </Link>
          <Link href="/login" className="font-semibold text-[#0f3460] hover:underline">
            Already registered? Sign in
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
