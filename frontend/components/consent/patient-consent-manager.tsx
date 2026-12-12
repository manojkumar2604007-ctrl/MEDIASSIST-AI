"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useAuth } from "@/hooks/use-auth";
import {
  CONSENT_SCOPE_OPTIONS,
  validateConsentGrantInput,
} from "@/lib/phase4-validation";
import {
  grantPatientConsent,
  listMyConsents,
  listVerifiedDoctorsDirectory,
  revokeMyConsent,
} from "@/services/consent";
import type {
  ConsentScope,
  PatientConsent,
  VerifiedDoctorDirectoryItem,
} from "@/types/consent";

export function PatientConsentManager() {
  const { authorizedRequest } = useAuth();

  const [doctors, setDoctors] = useState<VerifiedDoctorDirectoryItem[]>([]);
  const [doctorSearch, setDoctorSearch] = useState("");
  const [consents, setConsents] = useState<PatientConsent[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [selectedDoctorId, setSelectedDoctorId] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<ConsentScope[]>([
    "EYE_MEDICAL_RECORDS",
  ]);
  const [purpose, setPurpose] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [selectedConsentDetail, setSelectedConsentDetail] =
    useState<PatientConsent | null>(null);
  const [revokeTarget, setRevokeTarget] = useState<PatientConsent | null>(null);
  const [revokeReason, setRevokeReason] = useState("");
  const [revoking, setRevoking] = useState(false);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadConsentWorkspace = useCallback(
    async (search = doctorSearch) => {
      setLoading(true);
      setErrorMsg(null);
      const [dirRes, consentsRes] = await Promise.all([
        listVerifiedDoctorsDirectory(authorizedRequest, { search }),
        listMyConsents(authorizedRequest),
      ]);

      if (dirRes.ok && dirRes.data) {
        setDoctors(dirRes.data.doctors);
      } else {
        setErrorMsg(dirRes.errorMessage || "Unable to load verified doctors.");
      }

      if (consentsRes.ok && consentsRes.data) {
        setConsents(consentsRes.data.consents);
      } else if (!errorMsg) {
        setErrorMsg(consentsRes.errorMessage || "Unable to load your consent records.");
      }

      setLoading(false);
    },
    [authorizedRequest, doctorSearch, errorMsg]
  );

  useEffect(() => {
    void loadConsentWorkspace("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleScope = (scope: ConsentScope) => {
    setSelectedScopes((prev) =>
      prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]
    );
  };

  const handleGrantConsent = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setToast(null);

    const validationError = validateConsentGrantInput({
      doctorUserId: selectedDoctorId,
      scopes: selectedScopes,
      expiresAt,
      confirmed,
    });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setSubmitting(true);
    try {
      const res = await grantPatientConsent(authorizedRequest, {
        doctor_user_id: selectedDoctorId,
        access_scopes: selectedScopes,
        purpose: purpose.trim() || null,
        expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      });

      if (res.ok) {
        setToast({
          type: "success",
          text: "Record-sharing consent granted successfully.",
        });
        setPurpose("");
        setExpiresAt("");
        setConfirmed(false);
        setSelectedDoctorId("");
        await loadConsentWorkspace();
        return;
      }

      setToast({
        type: "error",
        text: res.errorMessage || "Unable to grant consent.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    setRevoking(true);
    setToast(null);
    try {
      const res = await revokeMyConsent(
        authorizedRequest,
        revokeTarget.id,
        revokeReason.trim() || undefined
      );
      if (res.ok) {
        setRevokeTarget(null);
        setRevokeReason("");
        setToast({
          type: "success",
          text: "Consent revoked immediately. Historical audit record preserved.",
        });
        await loadConsentWorkspace();
        return;
      }
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to revoke consent.",
      });
    } finally {
      setRevoking(false);
    }
  };

  const selectedDoctorObj = doctors.find(
    (doc) => doc.doctor_user_id === selectedDoctorId
  );

  const activeConsents = consents.filter((c) => c.consent_status === "active");
  const historicalConsents = consents.filter((c) => c.consent_status !== "active");

  return (
    <div className="space-y-6">
      {toast ? (
        <div
          role="status"
          className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm ${
            toast.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-rose-200 bg-rose-50 text-rose-950"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          )}
          <span>{toast.text}</span>
        </div>
      ) : null}

      {errorMsg ? (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          <span>{errorMsg}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadConsentWorkspace()}
          >
            Retry
          </Button>
        </div>
      ) : null}

      {/* Grant New Consent */}
      <Card className="border-sky-100">
        <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-4">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <PlusCircle className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
              Grant Record-Sharing Consent
            </CardTitle>
            <CardDescription>
              Only verified ophthalmologists and optometrists appear in this directory.
              You control which scopes are shared and can revoke access at any time.
            </CardDescription>
          </div>

          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void loadConsentWorkspace()}
            disabled={loading}
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Refresh
          </Button>
        </CardHeader>

        <CardContent>
          <form onSubmit={(e) => void handleGrantConsent(e)} className="space-y-5">
            <div className="space-y-2">
              <label
                htmlFor="doctor-directory-search"
                className="text-xs font-semibold text-slate-700"
              >
                1. Search &amp; Select Verified Doctor
              </label>
              <div className="flex flex-wrap gap-2">
                <div className="relative flex-1 min-w-[220px]">
                  <Search
                    className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="doctor-directory-search"
                    type="search"
                    placeholder="Filter verified doctors by name, clinic, or specialty..."
                    value={doctorSearch}
                    onChange={(e) => setDoctorSearch(e.target.value)}
                    className="h-9 w-full rounded-lg border border-slate-200 pl-9 pr-3 text-sm"
                  />
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void loadConsentWorkspace(doctorSearch)}
                >
                  Search Directory
                </Button>
              </div>

              <select
                value={selectedDoctorId}
                onChange={(e) => setSelectedDoctorId(e.target.value)}
                aria-label="Select verified doctor"
                className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm"
              >
                <option value="">
                  {doctors.length === 0
                    ? "No verified doctors currently available"
                    : "Select a verified doctor..."}
                </option>
                {doctors.map((doc) => (
                  <option key={doc.doctor_user_id} value={doc.doctor_user_id}>
                    {doc.full_name}
                    {doc.specialization ? ` — ${doc.specialization}` : ""}
                    {doc.clinic_name ? ` (${doc.clinic_name})` : ""}
                  </option>
                ))}
              </select>

              {selectedDoctorObj ? (
                <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-3 text-xs text-slate-700">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-[#0f2b4c]">
                      {selectedDoctorObj.full_name}
                    </span>
                    <Badge tone="green">Verified Clinician</Badge>
                  </div>
                  <p className="mt-1">
                    {selectedDoctorObj.specialization || "Ophthalmology"} ·{" "}
                    {selectedDoctorObj.qualification || "Qualified Clinician"} ·{" "}
                    {selectedDoctorObj.clinic_name || "Clinic details on file"}
                  </p>
                </div>
              ) : null}
            </div>

            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-700">
                2. Select Permitted Access Scopes
              </p>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {CONSENT_SCOPE_OPTIONS.map((opt) => {
                  const checked = selectedScopes.includes(opt.value);
                  return (
                    <label
                      key={opt.value}
                      className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-xs transition-colors ${
                        checked
                          ? "border-sky-300 bg-sky-50/60"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleScope(opt.value)}
                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#0f3460]"
                      />
                      <div>
                        <p className="font-semibold text-slate-900">{opt.label}</p>
                        <p className="text-slate-500">{opt.description}</p>
                      </div>
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="consent-purpose"
                  className="text-xs font-semibold text-slate-700"
                >
                  Purpose (optional)
                </label>
                <input
                  id="consent-purpose"
                  type="text"
                  placeholder="Retinal follow-up consultation"
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm"
                />
              </div>
              <div className="space-y-1.5">
                <label
                  htmlFor="consent-expiry"
                  className="text-xs font-semibold text-slate-700"
                >
                  Expiry Date (optional)
                </label>
                <input
                  id="consent-expiry"
                  type="datetime-local"
                  value={expiresAt}
                  onChange={(e) => setExpiresAt(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm"
                />
              </div>
            </div>

            <label className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-xs text-emerald-950">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-emerald-400 text-[#0f3460]"
              />
              <span>
                I explicitly authorize the selected verified doctor to access only the
                checked record scopes in future clinical record phases, subject to
                revocation at any time.
              </span>
            </label>

            <div className="flex justify-end">
              <Button type="submit" disabled={submitting}>
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                {submitting ? "Granting Consent..." : "Confirm & Grant Consent"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Active Consents */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Active Consents ({activeConsents.length})
          </CardTitle>
          <CardDescription>
            Currently active permissions granted to verified doctors.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {activeConsents.length === 0 ? (
            <p className="text-sm text-slate-500">
              You have no active doctor consent grants.
            </p>
          ) : (
            <div className="space-y-3">
              {activeConsents.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-emerald-200/80 bg-emerald-50/30 p-4"
                >
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-[#0f2b4c]">
                        {item.doctor_name}
                      </span>
                      <Badge tone="green">ACTIVE</Badge>
                      {item.doctor_specialization ? (
                        <Badge tone="blue">{item.doctor_specialization}</Badge>
                      ) : null}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {item.access_scopes.map((scope) => (
                        <span
                          key={scope}
                          className="rounded-md border border-sky-200 bg-white px-2 py-0.5 text-[11px] font-medium text-sky-900"
                        >
                          {scope}
                        </span>
                      ))}
                    </div>
                    <p className="text-xs text-slate-500">
                      Granted {new Date(item.granted_at).toLocaleString()}
                      {item.expires_at
                        ? ` · Expires ${new Date(item.expires_at).toLocaleString()}`
                        : " · No expiry"}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setSelectedConsentDetail(item)}
                    >
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      Details
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="border-rose-200 text-rose-700 hover:bg-rose-50"
                      onClick={() => setRevokeTarget(item)}
                    >
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Revoke
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Historical Consents */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Consent History ({historicalConsents.length})
          </CardTitle>
          <CardDescription>
            Revoked and expired consent records preserved for audit integrity.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {historicalConsents.length === 0 ? (
            <p className="text-sm text-slate-500">No historical consent records yet.</p>
          ) : (
            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80">
              {historicalConsents.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">
                        {item.doctor_name}
                      </span>
                      <Badge
                        tone={item.consent_status === "revoked" ? "red" : "amber"}
                      >
                        {item.consent_status.toUpperCase()}
                      </Badge>
                    </div>
                    <p className="text-slate-500">
                      Scopes: {item.access_scopes.join(", ")} · Granted{" "}
                      {new Date(item.granted_at).toLocaleDateString()}
                      {item.revoked_at
                        ? ` · Revoked ${new Date(item.revoked_at).toLocaleString()}`
                        : ""}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setSelectedConsentDetail(item)}
                  >
                    View
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Detail Modal */}
      <ConfirmDialog
        open={selectedConsentDetail !== null}
        title="Consent Record Details"
        description={
          selectedConsentDetail
            ? `Doctor: ${selectedConsentDetail.doctor_name} (${selectedConsentDetail.doctor_specialization || "Ophthalmology"})`
            : ""
        }
        confirmLabel="Close"
        cancelLabel="Dismiss"
        onConfirm={() => setSelectedConsentDetail(null)}
        onCancel={() => setSelectedConsentDetail(null)}
      >
        {selectedConsentDetail ? (
          <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <p>
              <strong>Status:</strong> {selectedConsentDetail.consent_status.toUpperCase()}
            </p>
            <p>
              <strong>Scopes:</strong> {selectedConsentDetail.access_scopes.join(", ")}
            </p>
            <p>
              <strong>Purpose:</strong> {selectedConsentDetail.purpose || "Not specified"}
            </p>
            <p>
              <strong>Granted:</strong>{" "}
              {new Date(selectedConsentDetail.granted_at).toLocaleString()}
            </p>
            <p>
              <strong>Expires:</strong>{" "}
              {selectedConsentDetail.expires_at
                ? new Date(selectedConsentDetail.expires_at).toLocaleString()
                : "No expiry"}
            </p>
            {selectedConsentDetail.revoked_at ? (
              <p>
                <strong>Revoked:</strong>{" "}
                {new Date(selectedConsentDetail.revoked_at).toLocaleString()}
                {selectedConsentDetail.revocation_reason
                  ? ` (${selectedConsentDetail.revocation_reason})`
                  : ""}
              </p>
            ) : null}
          </div>
        ) : null}
      </ConfirmDialog>

      {/* Revoke Confirmation Dialog */}
      <ConfirmDialog
        open={revokeTarget !== null}
        title="Revoke Doctor Consent?"
        description={
          revokeTarget
            ? `Revoking consent for ${revokeTarget.doctor_name} immediately stops future access to your eye-care scopes. This historical consent record will remain in your history.`
            : ""
        }
        confirmLabel="Confirm Revocation"
        destructive
        loading={revoking}
        onCancel={() => {
          setRevokeTarget(null);
          setRevokeReason("");
        }}
        onConfirm={handleConfirmRevoke}
      >
        <div>
          <label
            htmlFor="revoke-reason-input"
            className="block text-xs font-semibold text-slate-700"
          >
            Revocation Reason (optional)
          </label>
          <input
            id="revoke-reason-input"
            type="text"
            placeholder="Consultation completed"
            value={revokeReason}
            onChange={(e) => setRevokeReason(e.target.value)}
            className="mt-1 h-9 w-full rounded-lg border border-slate-200 px-3 text-sm"
          />
        </div>
      </ConfirmDialog>
    </div>
  );
}
