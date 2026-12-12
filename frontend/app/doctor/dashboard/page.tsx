"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import {
  Activity,
  AlertCircle,
  Award,
  BrainCircuit,
  Building2,
  CalendarClock,
  Clock,
  Edit3,
  FileCheck2,
  FileText,
  LayoutDashboard,
  MessageSquare,
  RefreshCw,
  ScanEye,
  Settings,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  User,
  Users,
} from "lucide-react";
import { useRouter } from "next/navigation";

import { ProtectedRoute } from "@/components/auth/protected-route";
import { AiAssistantPanel } from "@/components/ai/ai-assistant-panel";
import { DoctorAppointmentsPanel } from "@/components/appointments/doctor-appointments-panel";
import { DoctorPatientAccessPanel } from "@/components/consent/doctor-patient-access";
import { AccountSettingsPanel } from "@/components/dashboard/account-settings-panel";
import {
  DashboardShell,
  type SidebarNavItem,
} from "@/components/dashboard/dashboard-shell";
import { DoctorFundusOctPanel } from "@/components/diagnostics/doctor-fundus-oct-panel";
import { FundusAiPanel } from "@/components/diagnostics/fundus-ai-panel";
import { VisionTestPanel } from "@/components/diagnostics/vision-test-panel";
import { DoctorDocumentReviewCenter } from "@/components/documents/doctor-document-review-center";
import { DoctorPatientMedicalRecords } from "@/components/medical-records/doctor-patient-medical-records";
import { DoctorProfileForm } from "@/components/profile/doctor-profile-form";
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
import { DoctorVerificationCenter } from "@/components/verification/doctor-verification-center";
import { useAuth } from "@/hooks/use-auth";
import { getVerificationStatusMeta } from "@/lib/phase4-validation";
import { getMyDoctorCompletion, getMyDoctorProfile } from "@/services/doctor";
import type { DoctorVerificationStatus } from "@/types/auth";
import type { DoctorProfile, ProfileCompletionSummary } from "@/types/profile";

const DOCTOR_SIDEBAR_ITEMS: SidebarNavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "profile", label: "My Profile", icon: User },
  { id: "verification", label: "Verification Center", icon: ShieldCheck },
  { id: "patient-access", label: "Patient Access", icon: Users },
  { id: "eye-records", label: "Eye Records", icon: FileText },
  { id: "fundus-oct", label: "Fundus & OCT", icon: ScanEye },
  { id: "fundus-ai", label: "Fundus AI Analysis", icon: Sparkles },
  { id: "vision-tests", label: "Vision Tests", icon: Activity },
  { id: "documents", label: "Document Review", icon: FileCheck2 },
  { id: "ai-assistant", label: "AI Eye Assistant", icon: BrainCircuit },
  { id: "appointments", label: "Appointment Management", icon: CalendarClock },
  { id: "consultations", label: "Consultations", icon: MessageSquare, comingSoon: true },
  { id: "prescriptions", label: "Prescriptions", icon: Stethoscope, comingSoon: true },
  { id: "settings", label: "Settings", icon: Settings },
];

function DoctorDashboardContent() {
  const router = useRouter();
  const { user, authorizedRequest, logout, reloadUser } = useAuth();

  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [profile, setProfile] = useState<DoctorProfile | null>(null);
  const [completion, setCompletion] = useState<ProfileCompletionSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState<boolean>(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);

    const [profileRes, completionRes] = await Promise.all([
      getMyDoctorProfile(authorizedRequest),
      getMyDoctorCompletion(authorizedRequest),
    ]);

    if (profileRes.ok && profileRes.data) {
      setProfile(profileRes.data);
    } else if (profileRes.statusCode === 404) {
      setProfile(null);
    } else {
      setErrorMsg(profileRes.errorMessage || "Unable to load your clinician profile.");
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

  const handleProfileSaved = async (saved: DoctorProfile) => {
    setProfile(saved);
    setCompletion(saved.completion);
    setIsEditing(false);
    await reloadUser();
  };

  const displayName = profile?.full_name ?? user?.full_name ?? "Doctor";
  const displayEmail = profile?.email ?? user?.email ?? "";
  const accountStatus = user?.account_status ?? "active";
  const verificationStatus: DoctorVerificationStatus =
    profile?.verification_status ?? user?.verification_status ?? "pending";

  const verificationMeta = getVerificationStatusMeta(verificationStatus);
  const verificationTone = verificationMeta.tone;

  return (
    <DashboardShell
      role="doctor"
      userName={displayName}
      userEmail={displayEmail}
      accountStatus={accountStatus}
      avatarUrl={profile?.profile_image_url ?? null}
      navItems={DOCTOR_SIDEBAR_ITEMS}
      activeTab={activeTab}
      onSelectTab={(tab) => {
        setActiveTab(tab);
        setIsEditing(tab === "profile");
      }}
      onLogout={handleLogout}
      headerExtra={
        <Badge tone={verificationTone}>
          Verification: {verificationMeta.label}
        </Badge>
      }
    >
      {activeTab === "settings" ? (
        <AccountSettingsPanel />
      ) : activeTab === "verification" ? (
        <DoctorVerificationCenter
          onStatusUpdated={async () => {
            await Promise.all([loadData(), reloadUser()]);
          }}
        />
      ) : activeTab === "patient-access" ? (
        <DoctorPatientAccessPanel />
      ) : activeTab === "eye-records" ? (
        <DoctorPatientMedicalRecords />
      ) : activeTab === "fundus-oct" ? (
        <DoctorFundusOctPanel />
      ) : activeTab === "fundus-ai" ? (
        <FundusAiPanel mode="doctor" />
      ) : activeTab === "vision-tests" ? (
        <VisionTestPanel mode="doctor" />
      ) : activeTab === "documents" ? (
        <DoctorDocumentReviewCenter />
      ) : activeTab === "ai-assistant" ? (
        <AiAssistantPanel mode="doctor" onNavigateTab={setActiveTab} />
      ) : activeTab === "appointments" ? (
        <DoctorAppointmentsPanel />
      ) : activeTab === "profile" || isEditing ? (
        <div className="space-y-6">
          {completion ? <ProfileCompletionCard completion={completion} /> : null}
          <DoctorProfileForm
            initialProfile={profile}
            defaultFullName={displayName}
            email={displayEmail}
            verificationStatus={verificationStatus}
            onSaved={handleProfileSaved}
            onCancel={() => {
              setIsEditing(false);
              setActiveTab("dashboard");
            }}
            onImageChanged={loadData}
          />
        </div>
      ) : (
        <div className="space-y-6">
          {/* Welcome Header */}
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="darkBlue">Clinician Portal</Badge>
                <Badge tone={verificationTone}>
                  Verification: {verificationMeta.label}
                </Badge>
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0f2b4c] sm:text-3xl">
                Welcome, {displayName}
              </h1>
              <p className="text-sm text-slate-600">
                Manage your ophthalmology/optometry specialization, qualifications, clinic
                details, verification documents, and patient consent grants.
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
                Patient Medical Records
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setActiveTab("verification")}
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Verification Center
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

          {verificationStatus !== "verified" ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-sm text-amber-950">
              <div className="flex items-start gap-3">
                <Clock className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
                <div>
                  <p className="font-semibold">
                    Verification Status: {verificationMeta.label}
                  </p>
                  <p className="mt-0.5 text-xs text-amber-900">
                    Upload your verification credentials in the Verification Center. Patients
                    can only grant record-sharing consent after administrator approval.
                  </p>
                </div>
              </div>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setActiveTab("verification")}
              >
                Open Verification Center
              </Button>
            </div>
          ) : null}

          {errorMsg ? (
            <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
              <div className="flex-1">
                <p className="font-semibold">Unable to load clinician profile</p>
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
                {/* Doctor Profile Card */}
                <Card className="border-sky-100 lg:col-span-5">
                  <CardHeader>
                    <CardTitle className="text-base">Clinician Profile Card</CardTitle>
                    <CardDescription>Identity &amp; verification state</CardDescription>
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
                        <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-[#0f3460]/10 text-[#0f3460] ring-1 ring-[#0f3460]/20">
                          <Stethoscope className="h-7 w-7" aria-hidden="true" />
                        </span>
                      )}
                      <div>
                        <p className="text-lg font-bold text-[#0f2b4c]">{displayName}</p>
                        <p className="text-xs text-slate-500">
                          {profile?.professional_title || displayEmail}
                        </p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          <Badge tone="green" className="capitalize">
                            {accountStatus}
                          </Badge>
                          <Badge tone={verificationTone} className="capitalize">
                            {verificationStatus}
                          </Badge>
                        </div>
                      </div>
                    </div>

                    {!profile ? (
                      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-950">
                        Your professional profile has not been created yet. Click{" "}
                        <strong>Complete Profile</strong> to enter your specialization,
                        qualifications, and clinic details.
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                <div className="lg:col-span-7">
                  {completion ? (
                    <ProfileCompletionCard
                      completion={completion}
                      subtitle="Profile completion is independent of credential verification status."
                    />
                  ) : null}
                </div>
              </div>

              {/* Professional & Clinic Details */}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <Award className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                      <CardTitle className="text-base">Professional Information</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-xs text-slate-500">Specialization</span>
                      <p className="font-medium text-slate-900">
                        {profile?.specialization || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Sub-specialization</span>
                      <p className="font-medium text-slate-900">
                        {profile?.sub_specialization || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Qualification</span>
                      <p className="font-medium text-slate-900">
                        {profile?.qualification || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Experience</span>
                      <p className="font-medium text-slate-900">
                        {profile?.experience_years !== null &&
                        profile?.experience_years !== undefined
                          ? `${profile.experience_years} years`
                          : "Not provided"}
                      </p>
                    </div>
                    <div className="col-span-2">
                      <span className="text-xs text-slate-500">
                        Medical Registration Number
                      </span>
                      <p className="font-medium text-slate-900">
                        {profile?.medical_registration_number || "Not provided"}
                      </p>
                    </div>
                    {profile?.professional_bio ? (
                      <div className="col-span-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs leading-relaxed text-slate-700">
                        {profile.professional_bio}
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <Building2 className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                      <CardTitle className="text-base">Clinic &amp; Practice Information</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="grid grid-cols-2 gap-4 text-sm">
                    <div className="col-span-2">
                      <span className="text-xs text-slate-500">Clinic Name</span>
                      <p className="font-medium text-slate-900">
                        {profile?.clinic_name || "Not provided"}
                      </p>
                    </div>
                    <div className="col-span-2">
                      <span className="text-xs text-slate-500">Clinic Address</span>
                      <p className="font-medium text-slate-900">
                        {profile?.clinic_address || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Clinic Phone</span>
                      <p className="font-medium text-slate-900">
                        {profile?.phone_number || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Consultation Mode</span>
                      <p className="font-medium capitalize text-slate-900">
                        {profile?.consultation_mode?.replace(/_/g, " ") || "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Consultation Fee</span>
                      <p className="font-medium text-slate-900">
                        {profile?.consultation_fee !== null &&
                        profile?.consultation_fee !== undefined
                          ? `${profile.consultation_fee}`
                          : "Not provided"}
                      </p>
                    </div>
                    <div>
                      <span className="text-xs text-slate-500">Languages Spoken</span>
                      <p className="font-medium text-slate-900">
                        {profile?.languages_spoken?.length
                          ? profile.languages_spoken.join(", ")
                          : "Not provided"}
                      </p>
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

export default function DoctorDashboardPage() {
  return (
    <ProtectedRoute allowedRoles={["doctor"]}>
      <DoctorDashboardContent />
    </ProtectedRoute>
  );
}
