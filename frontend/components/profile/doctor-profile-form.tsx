"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Clock, Loader2, Save, X } from "lucide-react";

import { ProfileAvatarUpload } from "@/components/profile/profile-avatar-upload";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { validateFullName } from "@/lib/auth-validation";
import {
  DOCTOR_SPECIALIZATIONS,
  validateConsultationFee,
  validateExperienceYears,
  validateOptionalPhone,
  validateRegistrationNumber,
} from "@/lib/profile-validation";
import { createDoctorProfile, updateMyDoctorProfile } from "@/services/doctor";
import type { DoctorVerificationStatus } from "@/types/auth";
import type {
  ConsultationMode,
  DoctorProfile,
  DoctorProfileUpsertPayload,
} from "@/types/profile";

interface DoctorProfileFormProps {
  initialProfile: DoctorProfile | null;
  defaultFullName: string;
  email: string;
  verificationStatus: DoctorVerificationStatus;
  onSaved: (profile: DoctorProfile) => Promise<void>;
  onCancel: () => void;
  onImageChanged: () => Promise<void>;
}

const INPUT_CLASS =
  "h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60";

export function DoctorProfileForm({
  initialProfile,
  defaultFullName,
  email,
  verificationStatus,
  onSaved,
  onCancel,
  onImageChanged,
}: DoctorProfileFormProps) {
  const { authorizedRequest } = useAuth();

  const [fullName, setFullName] = useState(initialProfile?.full_name ?? defaultFullName);
  const [professionalTitle, setProfessionalTitle] = useState(
    initialProfile?.professional_title ?? ""
  );
  const [specialization, setSpecialization] = useState(
    initialProfile?.specialization ?? ""
  );
  const [subSpecialization, setSubSpecialization] = useState(
    initialProfile?.sub_specialization ?? ""
  );
  const [qualification, setQualification] = useState(
    initialProfile?.qualification ?? ""
  );
  const [experienceYears, setExperienceYears] = useState(
    initialProfile?.experience_years !== null &&
      initialProfile?.experience_years !== undefined
      ? String(initialProfile.experience_years)
      : ""
  );
  const [registrationNumber, setRegistrationNumber] = useState(
    initialProfile?.medical_registration_number ?? ""
  );
  const [clinicName, setClinicName] = useState(initialProfile?.clinic_name ?? "");
  const [clinicAddress, setClinicAddress] = useState(
    initialProfile?.clinic_address ?? ""
  );
  const [phoneNumber, setPhoneNumber] = useState(initialProfile?.phone_number ?? "");
  const [consultationFee, setConsultationFee] = useState(
    initialProfile?.consultation_fee !== null &&
      initialProfile?.consultation_fee !== undefined
      ? String(initialProfile.consultation_fee)
      : ""
  );
  const [consultationMode, setConsultationMode] = useState<string>(
    initialProfile?.consultation_mode ?? ""
  );
  const [languagesText, setLanguagesText] = useState(
    initialProfile?.languages_spoken?.join(", ") ?? ""
  );
  const [professionalBio, setProfessionalBio] = useState(
    initialProfile?.professional_bio ?? ""
  );

  const [isDirty, setIsDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      if (isDirty) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [isDirty]);

  const markDirty = () => {
    setIsDirty(true);
    setSuccessMsg(null);
  };

  const handleCancelClick = () => {
    if (isDirty && !window.confirm("Discard unsaved profile changes?")) {
      return;
    }
    onCancel();
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    const nameErr = validateFullName(fullName);
    if (nameErr) {
      setErrorMsg(nameErr);
      return;
    }
    const expErr = validateExperienceYears(experienceYears);
    if (expErr) {
      setErrorMsg(expErr);
      return;
    }
    const feeErr = validateConsultationFee(consultationFee);
    if (feeErr) {
      setErrorMsg(feeErr);
      return;
    }
    const regErr = validateRegistrationNumber(registrationNumber);
    if (regErr) {
      setErrorMsg(regErr);
      return;
    }
    const phoneErr = validateOptionalPhone(phoneNumber, "Phone number");
    if (phoneErr) {
      setErrorMsg(phoneErr);
      return;
    }

    const languages = languagesText
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    const payload: DoctorProfileUpsertPayload = {
      full_name: fullName.trim(),
      professional_title: professionalTitle.trim() || null,
      specialization: specialization.trim() || null,
      sub_specialization: subSpecialization.trim() || null,
      qualification: qualification.trim() || null,
      experience_years: experienceYears.trim() ? Number(experienceYears.trim()) : null,
      medical_registration_number: registrationNumber.trim() || null,
      clinic_name: clinicName.trim() || null,
      clinic_address: clinicAddress.trim() || null,
      phone_number: phoneNumber.trim() || null,
      consultation_fee: consultationFee.trim()
        ? Number(consultationFee.trim())
        : null,
      consultation_mode: (consultationMode || null) as ConsultationMode | null,
      languages_spoken: languages.length > 0 ? languages : null,
      professional_bio: professionalBio.trim() || null,
    };

    setSaving(true);
    try {
      const res = initialProfile
        ? await updateMyDoctorProfile(authorizedRequest, payload)
        : await createDoctorProfile(authorizedRequest, payload);

      if (res.ok && res.data) {
        setIsDirty(false);
        setSuccessMsg("Doctor profile saved successfully.");
        await onSaved(res.data);
        return;
      }

      setErrorMsg(res.errorMessage || "Unable to save doctor profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="border-sky-100">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>
              {initialProfile ? "Edit Clinician Profile" : "Create Clinician Profile"}
            </CardTitle>
            <CardDescription>
              Manage your ophthalmology or optometry practice profile. Credential
              verification remains separate and read-only.
            </CardDescription>
          </div>
          <Badge
            tone={
              verificationStatus === "verified"
                ? "green"
                : verificationStatus === "rejected"
                  ? "red"
                  : "amber"
            }
          >
            <Clock className="h-3 w-3" aria-hidden="true" />
            Verification: {verificationStatus}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="space-y-6">
        <ProfileAvatarUpload
          fullName={fullName || defaultFullName}
          imageUrl={initialProfile?.profile_image_url ?? null}
          hasImage={initialProfile?.has_profile_image ?? false}
          onImageChanged={onImageChanged}
        />

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5" noValidate>
          {errorMsg ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          ) : null}

          {successMsg ? (
            <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
              <span>{successMsg}</span>
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="dr-full-name" className="text-xs font-semibold text-slate-700">
                Full Name *
              </label>
              <input
                id="dr-full-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-email" className="text-xs font-semibold text-slate-700">
                Email (Read-only)
              </label>
              <input
                id="dr-email"
                type="email"
                value={email}
                readOnly
                disabled
                className="h-10 w-full rounded-lg border border-slate-200 bg-slate-100 px-3 text-sm text-slate-500"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-title" className="text-xs font-semibold text-slate-700">
                Professional Title
              </label>
              <input
                id="dr-title"
                type="text"
                placeholder="Senior Consultant Ophthalmologist"
                value={professionalTitle}
                onChange={(e) => {
                  setProfessionalTitle(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-spec" className="text-xs font-semibold text-slate-700">
                Specialization
              </label>
              <select
                id="dr-spec"
                value={specialization}
                onChange={(e) => {
                  setSpecialization(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              >
                <option value="">Select specialization</option>
                {DOCTOR_SPECIALIZATIONS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-subspec" className="text-xs font-semibold text-slate-700">
                Sub-specialization
              </label>
              <input
                id="dr-subspec"
                type="text"
                placeholder="Vitreoretinal Surgery"
                value={subSpecialization}
                onChange={(e) => {
                  setSubSpecialization(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-qual" className="text-xs font-semibold text-slate-700">
                Qualification
              </label>
              <input
                id="dr-qual"
                type="text"
                placeholder="MBBS, MS (Ophthalmology)"
                value={qualification}
                onChange={(e) => {
                  setQualification(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-exp" className="text-xs font-semibold text-slate-700">
                Experience (Years)
              </label>
              <input
                id="dr-exp"
                type="number"
                min={0}
                max={80}
                value={experienceYears}
                onChange={(e) => {
                  setExperienceYears(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-reg" className="text-xs font-semibold text-slate-700">
                Medical Registration Number
              </label>
              <input
                id="dr-reg"
                type="text"
                placeholder="MCI-2019-48210"
                value={registrationNumber}
                onChange={(e) => {
                  setRegistrationNumber(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-clinic" className="text-xs font-semibold text-slate-700">
                Clinic Name
              </label>
              <input
                id="dr-clinic"
                type="text"
                value={clinicName}
                onChange={(e) => {
                  setClinicName(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-phone" className="text-xs font-semibold text-slate-700">
                Clinic Phone Number
              </label>
              <input
                id="dr-phone"
                type="tel"
                value={phoneNumber}
                onChange={(e) => {
                  setPhoneNumber(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="dr-clinic-addr" className="text-xs font-semibold text-slate-700">
                Clinic Address
              </label>
              <input
                id="dr-clinic-addr"
                type="text"
                value={clinicAddress}
                onChange={(e) => {
                  setClinicAddress(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-fee" className="text-xs font-semibold text-slate-700">
                Consultation Fee
              </label>
              <input
                id="dr-fee"
                type="number"
                min={0}
                step="0.01"
                value={consultationFee}
                onChange={(e) => {
                  setConsultationFee(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dr-mode" className="text-xs font-semibold text-slate-700">
                Consultation Mode
              </label>
              <select
                id="dr-mode"
                value={consultationMode}
                onChange={(e) => {
                  setConsultationMode(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              >
                <option value="">Select consultation mode</option>
                <option value="in_person">In-Person</option>
                <option value="teleconsultation">Teleconsultation</option>
                <option value="hybrid">Hybrid</option>
              </select>
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="dr-langs" className="text-xs font-semibold text-slate-700">
                Languages Spoken (comma-separated)
              </label>
              <input
                id="dr-langs"
                type="text"
                placeholder="English, Hindi"
                value={languagesText}
                onChange={(e) => {
                  setLanguagesText(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="dr-bio" className="text-xs font-semibold text-slate-700">
                Professional Biography
              </label>
              <textarea
                id="dr-bio"
                rows={4}
                placeholder="Summarize your clinical experience, surgical focus, and patient care approach..."
                value={professionalBio}
                onChange={(e) => {
                  setProfessionalBio(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className="w-full rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-100 pt-4">
            <Button type="button" variant="outline" onClick={handleCancelClick} disabled={saving}>
              <X className="h-4 w-4" aria-hidden="true" />
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Saving...
                </>
              ) : (
                <>
                  <Save className="h-4 w-4" aria-hidden="true" />
                  Save Profile
                </>
              )}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
