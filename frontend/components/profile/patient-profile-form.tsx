"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2, Save, X } from "lucide-react";

import { ProfileAvatarUpload } from "@/components/profile/profile-avatar-upload";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { validateFullName } from "@/lib/auth-validation";
import {
  validateOptionalDateOfBirth,
  validateOptionalPhone,
} from "@/lib/profile-validation";
import { createPatientProfile, updateMyPatientProfile } from "@/services/patient";
import type {
  GenderOption,
  PatientProfile,
  PatientProfileUpsertPayload,
} from "@/types/profile";

interface PatientProfileFormProps {
  initialProfile: PatientProfile | null;
  defaultFullName: string;
  email: string;
  onSaved: (profile: PatientProfile) => Promise<void>;
  onCancel: () => void;
  onImageChanged: () => Promise<void>;
}

const INPUT_CLASS =
  "h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20 disabled:opacity-60";

export function PatientProfileForm({
  initialProfile,
  defaultFullName,
  email,
  onSaved,
  onCancel,
  onImageChanged,
}: PatientProfileFormProps) {
  const { authorizedRequest } = useAuth();

  const [fullName, setFullName] = useState(initialProfile?.full_name ?? defaultFullName);
  const [dateOfBirth, setDateOfBirth] = useState(initialProfile?.date_of_birth ?? "");
  const [gender, setGender] = useState<string>(initialProfile?.gender ?? "");
  const [phoneNumber, setPhoneNumber] = useState(initialProfile?.phone_number ?? "");
  const [alternatePhone, setAlternatePhone] = useState(initialProfile?.alternate_phone ?? "");
  const [addressLine1, setAddressLine1] = useState(initialProfile?.address_line_1 ?? "");
  const [addressLine2, setAddressLine2] = useState(initialProfile?.address_line_2 ?? "");
  const [city, setCity] = useState(initialProfile?.city ?? "");
  const [stateRegion, setStateRegion] = useState(initialProfile?.state ?? "");
  const [postalCode, setPostalCode] = useState(initialProfile?.postal_code ?? "");
  const [country, setCountry] = useState(initialProfile?.country ?? "");
  const [emergencyContactName, setEmergencyContactName] = useState(
    initialProfile?.emergency_contact_name ?? ""
  );
  const [emergencyContactPhone, setEmergencyContactPhone] = useState(
    initialProfile?.emergency_contact_phone ?? ""
  );
  const [preferredLanguage, setPreferredLanguage] = useState(
    initialProfile?.preferred_language ?? ""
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
    const dobErr = validateOptionalDateOfBirth(dateOfBirth);
    if (dobErr) {
      setErrorMsg(dobErr);
      return;
    }
    const phoneErr = validateOptionalPhone(phoneNumber, "Phone number");
    if (phoneErr) {
      setErrorMsg(phoneErr);
      return;
    }
    const altPhoneErr = validateOptionalPhone(alternatePhone, "Alternate phone");
    if (altPhoneErr) {
      setErrorMsg(altPhoneErr);
      return;
    }
    const emergPhoneErr = validateOptionalPhone(
      emergencyContactPhone,
      "Emergency contact phone"
    );
    if (emergPhoneErr) {
      setErrorMsg(emergPhoneErr);
      return;
    }

    const payload: PatientProfileUpsertPayload = {
      full_name: fullName.trim(),
      date_of_birth: dateOfBirth.trim() || null,
      gender: (gender || null) as GenderOption | null,
      phone_number: phoneNumber.trim() || null,
      alternate_phone: alternatePhone.trim() || null,
      address_line_1: addressLine1.trim() || null,
      address_line_2: addressLine2.trim() || null,
      city: city.trim() || null,
      state: stateRegion.trim() || null,
      postal_code: postalCode.trim() || null,
      country: country.trim() || null,
      emergency_contact_name: emergencyContactName.trim() || null,
      emergency_contact_phone: emergencyContactPhone.trim() || null,
      preferred_language: preferredLanguage.trim() || null,
    };

    setSaving(true);
    try {
      const res = initialProfile
        ? await updateMyPatientProfile(authorizedRequest, payload)
        : await createPatientProfile(authorizedRequest, payload);

      if (res.ok && res.data) {
        setIsDirty(false);
        setSuccessMsg("Patient profile saved successfully.");
        await onSaved(res.data);
        return;
      }

      setErrorMsg(res.errorMessage || "Unable to save patient profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="border-sky-100">
      <CardHeader>
        <CardTitle>{initialProfile ? "Edit Patient Profile" : "Create Patient Profile"}</CardTitle>
        <CardDescription>
          Keep your demographic, contact, and emergency details up to date. Email updates
          are managed separately.
        </CardDescription>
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
              <label htmlFor="pt-full-name" className="text-xs font-semibold text-slate-700">
                Full Name *
              </label>
              <input
                id="pt-full-name"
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
              <label htmlFor="pt-email" className="text-xs font-semibold text-slate-700">
                Email (Read-only)
              </label>
              <input
                id="pt-email"
                type="email"
                value={email}
                readOnly
                disabled
                className="h-10 w-full rounded-lg border border-slate-200 bg-slate-100 px-3 text-sm text-slate-500"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-dob" className="text-xs font-semibold text-slate-700">
                Date of Birth
              </label>
              <input
                id="pt-dob"
                type="date"
                value={dateOfBirth}
                onChange={(e) => {
                  setDateOfBirth(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-gender" className="text-xs font-semibold text-slate-700">
                Gender
              </label>
              <select
                id="pt-gender"
                value={gender}
                onChange={(e) => {
                  setGender(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              >
                <option value="">Select gender</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="non_binary">Non-binary</option>
                <option value="other">Other</option>
                <option value="prefer_not_to_say">Prefer not to say</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-phone" className="text-xs font-semibold text-slate-700">
                Phone Number
              </label>
              <input
                id="pt-phone"
                type="tel"
                placeholder="+91 98765 43210"
                value={phoneNumber}
                onChange={(e) => {
                  setPhoneNumber(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-alt-phone" className="text-xs font-semibold text-slate-700">
                Alternate Phone
              </label>
              <input
                id="pt-alt-phone"
                type="tel"
                value={alternatePhone}
                onChange={(e) => {
                  setAlternatePhone(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="pt-addr1" className="text-xs font-semibold text-slate-700">
                Address Line 1
              </label>
              <input
                id="pt-addr1"
                type="text"
                value={addressLine1}
                onChange={(e) => {
                  setAddressLine1(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="pt-addr2" className="text-xs font-semibold text-slate-700">
                Address Line 2
              </label>
              <input
                id="pt-addr2"
                type="text"
                value={addressLine2}
                onChange={(e) => {
                  setAddressLine2(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-city" className="text-xs font-semibold text-slate-700">
                City
              </label>
              <input
                id="pt-city"
                type="text"
                value={city}
                onChange={(e) => {
                  setCity(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-state" className="text-xs font-semibold text-slate-700">
                State / Province
              </label>
              <input
                id="pt-state"
                type="text"
                value={stateRegion}
                onChange={(e) => {
                  setStateRegion(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-postal" className="text-xs font-semibold text-slate-700">
                Postal Code
              </label>
              <input
                id="pt-postal"
                type="text"
                value={postalCode}
                onChange={(e) => {
                  setPostalCode(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-country" className="text-xs font-semibold text-slate-700">
                Country
              </label>
              <input
                id="pt-country"
                type="text"
                value={country}
                onChange={(e) => {
                  setCountry(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-emerg-name" className="text-xs font-semibold text-slate-700">
                Emergency Contact Name
              </label>
              <input
                id="pt-emerg-name"
                type="text"
                value={emergencyContactName}
                onChange={(e) => {
                  setEmergencyContactName(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-emerg-phone" className="text-xs font-semibold text-slate-700">
                Emergency Contact Phone
              </label>
              <input
                id="pt-emerg-phone"
                type="tel"
                value={emergencyContactPhone}
                onChange={(e) => {
                  setEmergencyContactPhone(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pt-language" className="text-xs font-semibold text-slate-700">
                Preferred Language
              </label>
              <input
                id="pt-language"
                type="text"
                placeholder="English"
                value={preferredLanguage}
                onChange={(e) => {
                  setPreferredLanguage(e.target.value);
                  markDirty();
                }}
                disabled={saving}
                className={INPUT_CLASS}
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
