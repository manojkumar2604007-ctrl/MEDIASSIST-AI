"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import {
  Activity,
  AlertCircle,
  BrainCircuit,
  CalendarClock,
  Edit3,
  Eye,
  FileCheck2,
  FileText,
  LayoutDashboard,
  MapPin,
  Phone,
  RefreshCw,
  ScanEye,
  Settings,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  User,
} from "lucide-react";
import { useRouter } from "next/navigation";

import { ProtectedRoute } from "@/components/auth/protected-route";
import { AiAssistantPanel } from "@/components/ai/ai-assistant-panel";
import { PatientAppointmentsPanel } from "@/components/appointments/patient-appointments-panel";
import { PatientConsentManager } from "@/components/consent/patient-consent-manager";
import { AccountSettingsPanel } from "@/components/dashboard/account-settings-panel";
import {
  DashboardShell,
  type SidebarNavItem,
} from "@/components/dashboard/dashboard-shell";
import { PatientFundusOctPanel } from "@/components/diagnostics/patient-fundus-oct-panel";
import { FundusAiPanel } from "@/components/diagnostics/fundus-ai-panel";
import { VisionTestPanel } from "@/components/diagnostics/vision-test-panel";
import { PatientMedicalDocuments } from "@/components/documents/patient-medical-documents";
import { PatientMedicalRecords } from "@/components/medical-records/patient-medical-records";
import { PatientProfileForm } from "@/components/profile/patient-profile-form";
import { ProfileCompletionCard } from "@/components/profile/profile-completion-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import {
  getMyPatientCompletion,
  getMyPatientProfile,
} from "@/services/patient";
import type { PatientProfile, ProfileCompletionSummary } from "@/types/profile";

const PATIENT_SIDEBAR_ITEMS: SidebarNavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "profile", label: "My Profile", icon: User },
  { id: "consents", label: "Consent Management", icon: ShieldCheck },
  { id: "eye-records", label: "Eye Records", icon: FileText },
  { id: "fundus-oct", label: "Fundus & OCT", icon: ScanEye },
  { id: "fundus-ai", label: "Fundus AI Analysis", icon: Sparkles },
  { id: "vision-tests", label: "Vision Tests", icon: Activity },
  { id: "documents", label: "Medical Documents", icon: FileCheck2 },
  { id: "prescriptions", label: "Prescriptions", icon: Stethoscope, comingSoon: true },
  { id: "appointments", label: "My Appointments", icon: CalendarClock },
  { id: "ai-assistant", label: "AI Eye Assistant", icon: BrainCircuit },
  { id: "settings", label: "Settings", icon: Settings },
];

function PatientDashboardContent() {
  const router = useRouter();
  const { user, authorizedRequest, logout, reloadUser } = useAuth();

  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [completion, setCompletion] = useState<ProfileCompletionSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState<boolean>(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);

    const [profileRes, completionRes] = await Promise.all([
      getMyPatientProfile(authorizedRequest),
      getMyPatientCompletion(authorizedRequest),
    ]);

    if (profileRes.ok && profileRes.data) {
      setProfile(profileRes.data);
    } else if (profileRes.statusCode === 404) {
      setProfile(null);
    } else {
      setErrorMsg(profileRes.errorMessage || "Unable to load your patient profile.");
    }

    if (completionRes.ok && completionRes.data) {
      setCompletion(completionRes.data);
    }

    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const handleProfileSaved = async (saved: PatientProfile) => {
    setProfile(saved);
    setCompletion(saved.completion);
    setIsEditing(false);
    await reloadUser();
  };

  const handleImageChanged = async () => {
    await loadData();
  };

  const displayName = profile?.full_name ?? user?.full_name ?? "Patient";
  const displayEmail = profile?.email ?? user?.email ?? "";
  const accountStatus = user?.account_status ?? "active";

  return (
    <DashboardShell
      role="patient"
      userName={displayName}
      userEmail={displayEmail}
      accountStatus={accountStatus}
      avatarUrl={profile?.profile_image_url ?? null}
      navItems={PATIENT_SIDEBAR_ITEMS}
      activeTab={activeTab}
      onSelectTab={(tab) => {
        setActiveTab(tab);
        setIsEditing(tab === "profile");
      }}
      onLogout={handleLogout}
    >
      {activeTab === "settings" ? (
        <AccountSettingsPanel />
      ) : activeTab === "consents" ? (
        <PatientConsentManager />
      ) : activeTab === "eye-records" ? (
        <PatientMedicalRecords />
      ) : activeTab === "fundus-oct" ? (
        <PatientFundusOctPanel />
      ) : activeTab === "fundus-ai" ? (
        <FundusAiPanel mode="patient" />
      ) : activeTab === "vision-tests" ? (
        <VisionTestPanel mode="patient" />
      ) : activeTab === "documents" ? (
        <PatientMedicalDocuments />
      ) : activeTab === "appointments" ? (
        <PatientAppointmentsPanel />
      ) : activeTab === "ai-assistant" ? (
        <AiAssistantPanel mode="patient" onNavigateTab={setActiveTab} />
      ) : activeTab === "profile" || isEditing ? (
        <div className="space-y-6">
          {completion ? <ProfileCompletionCard completion={completion} /> : null}
          <PatientProfileForm
            initialProfile={profile}
            defaultFullName={displayName}
            email={displayEmail}
            onSaved={handleProfileSaved}
            onCancel={() => {
              setIsEditing(false);
              setActiveTab("dashboard");
            }}
            onImageChanged={handleImageChanged}
          />
        </div>
      ) : (
        <div className="space-y-6">
          {/* Welcome Banner */}
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
            <div className="space-y-1.5">
              <div className="flex items-center gap-2">
                <Badge tone="blue">Patient Portal</Badge>
                <Badge tone="green">Consent &amp; Medical Records Active</Badge>
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0f2b4c] sm:text-3xl">
                Welcome back, {displayName}
              </h1>
              <p className="text-sm text-slate-600">
                Manage your eye medical history, review clinician consultations and
                timelines, control record-sharing consents, and update your profile.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void loadData()}
                disabled={loading}
              >
                <RefreshCw
                  className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                Refresh
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setActiveTab("eye-records")}
              >
                <FileText className="h-4 w-4" aria-hidden="true" />
                My Eye Records
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setActiveTab("consents")}
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Manage Consents
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  setIsEditing(true);
                  setActiveTab("profile");
                }}
              >
                <Edit3 className="h-4 w-4" aria-hidden="true" />
                {profile ? "Edit Profile" : "Complete Profile"}
              </Button>
            </div>
          </div>

          {errorMsg ? (
            <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
              <div className="flex-1">
                <p className="font-semibold">Unable to load profile data</p>
                <p className="mt-0.5 text-xs">{errorMsg}</p>
              </div>
              <Button variant="outline" size="sm" onClick={() => void loadData()}>
                Retry
              </Button>
            </div>
          ) : null}

          {loading ? (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="h-52 animate-pulse rounded-2xl border border-slate-200 bg-white" />
              <div className="h-52 animate-pulse rounded-2xl border border-slate-200 bg-white" />
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                {/* Patient Profile Card */}
                <Card className="border-sky-100 lg:col-span-5">
                  <CardHeader>
                    <CardTitle className="text-base">Patient Profile Card</CardTitle>
                    <CardDescription>Account identity and status</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="flex items-center gap-4">
                      {profile?.profile_image_url ? (
                        <Image
                          src={profile.profile_image_url}
                          alt={displayName}
                          width={64}
                          height={64}
                          unoptimized
                          className="h-16 w-16 rounded-2xl border border-sky-200 object-cover"
                        />
                      ) : (
                        <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-sky-50 text-lg font-bold text-[#0f3460] ring-1 ring-sky-200">
                          <Eye className="h-7 w-7 text-sky-700" aria-hidden="true" />
                        </span>
                      )}
                      <div>
                        <p className="text-lg font-bold text-[#0f2b4c]">{displayName}</p>
                        <p className="text-xs text-slate-500">{displayEmail}</p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          <Badge tone="green" className="capitalize">
                            {accountStatus}
                          </Badge>
                          {profile?.preferred_language ? (
                            <Badge tone="neutral">{profile.preferred_language}</Badge>
                          ) : null}
                        </div>
                      </div>
                    </div>

                    {!profile ? (
                      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
                        Your extended patient profile has not been created yet. Click{" "}
                        <strong>Complete Profile</strong> to add your demographics,
                        contact information, and profile photo.
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                {/* Completion Card */}
                <div className="lg:col-span-7">
                  {completion ? <ProfileCompletionCard completion={completion} /> : null}
                </div>
              </div>

              {/* Personal & Contact Summaries */}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <User className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                      <CardTitle className="text-base">Personal Information Summary</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-xs text-slate-500">Date of Birth</span>
                      <p className="font-medium text-slate-900">
                        {profile?.date_of_birth || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Gender</span>
                      <p className="font-medium capitalize text-slate-900">
                        {profile?.gender?.replace(/_/g, " ") || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Preferred Language</span>
                      <p className="font-medium text-slate-900">
                        {profile?.preferred_language || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Emergency Contact</span>
                      <p className="font-medium text-slate-900">
                        {profile?.emergency_contact_name || "Not provided"}
                      </p>
                      {profile?.emergency_contact_phone ? (
                        <p className="text-xs text-slate-500">
                          {profile.emergency_contact_phone}
                        </p>
                      ) : null}
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <Phone className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                      <CardTitle className="text-base">Contact &amp; Address Summary</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <span className="text-xs text-slate-500">Primary Phone</span>
                        <p className="font-medium text-slate-900">
                          {profile?.phone_number || "Not provided"}
                        </p>
                      </div>
                      <div>
                        <span className="text-xs text-slate-500">Alternate Phone</span>
                        <p className="font-medium text-slate-900">
                          {profile?.alternate_phone || "Not provided"}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-start gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                      <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" aria-hidden="true" />
                      <div className="text-xs leading-relaxed text-slate-700">
                        {profile?.address_line_1 || profile?.city || profile?.country ? (
                          <>
                            {[profile.address_line_1, profile.address_line_2]
                              .filter(Boolean)
                              .join(", ")}
                            <br />
                            {[profile.city, profile.state, profile.postal_code, profile.country]
                              .filter(Boolean)
                              .join(", ")}
                          </>
                        ) : (
                          "Address details not provided yet."
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </>
          )}
        </div>
      )}
    </DashboardShell>
  );
}

export default function PatientDashboardPage() {
  return (
    <ProtectedRoute allowedRoles={["patient"]}>
      <PatientDashboardContent />
    </ProtectedRoute>
  );
}
