"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  ClipboardList,
  LayoutDashboard,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useRouter } from "next/navigation";

import { AuditLogViewer } from "@/components/admin/audit-log-viewer";
import { AdminAppointmentsOverview } from "@/components/appointments/admin-appointments-overview";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { AccountSettingsPanel } from "@/components/dashboard/account-settings-panel";
import {
  DashboardShell,
  type SidebarNavItem,
} from "@/components/dashboard/dashboard-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { AdminVerificationCenter } from "@/components/verification/admin-verification-center";
import { useAuth } from "@/hooks/use-auth";
import { getVerificationStatusMeta } from "@/lib/phase4-validation";
import { getAdminUserDetail, listAdminUsers } from "@/services/admin";
import type { UserRole } from "@/types/auth";
import type { AdminUserDetailData, AdminUserSummary } from "@/types/profile";

const ADMIN_SIDEBAR_ITEMS: SidebarNavItem[] = [
  { id: "dashboard", label: "Users & Profiles", icon: LayoutDashboard },
  { id: "verifications", label: "Doctor Verifications", icon: ShieldCheck },
  { id: "appointments", label: "Appointments Overview", icon: CalendarClock },
  { id: "audit-logs", label: "Audit Logs", icon: ClipboardList },
  { id: "settings", label: "Settings", icon: Settings },
];

function AdminDashboardContent() {
  const router = useRouter();
  const { user, authorizedRequest, logout } = useAuth();

  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [selectedDetail, setSelectedDetail] = useState<AdminUserDetailData | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const loadUsers = useCallback(
    async (search = searchQuery, role = roleFilter) => {
      setLoading(true);
      setErrorMsg(null);
      const res = await listAdminUsers(authorizedRequest, {
        search,
        role,
        limit: 50,
      });
      if (res.ok && res.data) {
        setUsers(res.data.users);
        setTotal(res.data.total);
      } else {
        setErrorMsg(res.errorMessage || "Unable to load user directory.");
      }
      setLoading(false);
    },
    [authorizedRequest, roleFilter, searchQuery]
  );

  useEffect(() => {
    void loadUsers("", "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSearchSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await loadUsers(searchQuery, roleFilter);
  };

  const handleInspectUser = async (userId: string) => {
    setLoadingDetail(true);
    const res = await getAdminUserDetail(authorizedRequest, userId);
    if (res.ok && res.data) {
      setSelectedDetail(res.data);
    }
    setLoadingDetail(false);
  };

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  return (
    <DashboardShell
      role="admin"
      userName={user?.full_name ?? "Administrator"}
      userEmail={user?.email ?? ""}
      accountStatus={user?.account_status ?? "active"}
      navItems={ADMIN_SIDEBAR_ITEMS}
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      onLogout={handleLogout}
    >
      {activeTab === "settings" ? (
        <AccountSettingsPanel />
      ) : activeTab === "verifications" ? (
        <AdminVerificationCenter />
      ) : activeTab === "appointments" ? (
        <AdminAppointmentsOverview />
      ) : activeTab === "audit-logs" ? (
        <AuditLogViewer />
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Badge tone="darkBlue">Admin Directory</Badge>
                <Badge tone="green">Phase 3 User &amp; Profile Oversight</Badge>
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
                User &amp; Profile Management
              </h1>
              <p className="text-sm text-slate-600">
                Search accounts by name or email and review patient and doctor profile
                completion summaries. Doctor credential verification arrives in Phase 4.
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void loadUsers(searchQuery, roleFilter)}
              disabled={loading}
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              Refresh
            </Button>
          </div>

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Users className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                    Registered Accounts ({total})
                  </CardTitle>
                  <CardDescription>
                    Click any row to view account metadata and profile completion details.
                  </CardDescription>
                </div>

                <form
                  onSubmit={(e) => void handleSearchSubmit(e)}
                  className="flex flex-wrap items-center gap-2"
                >
                  <div className="relative">
                    <Search
                      className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                      aria-hidden="true"
                    />
                    <input
                      type="search"
                      placeholder="Search name or email..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="h-9 w-56 rounded-lg border border-slate-200 pl-9 pr-3 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </div>
                  <select
                    value={roleFilter}
                    onChange={(e) => {
                      const nextRole = e.target.value as UserRole | "";
                      setRoleFilter(nextRole);
                      void loadUsers(searchQuery, nextRole);
                    }}
                    aria-label="Filter by role"
                    className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm"
                  >
                    <option value="">All roles</option>
                    <option value="patient">Patients</option>
                    <option value="doctor">Doctors</option>
                    <option value="admin">Admins</option>
                  </select>
                  <Button type="submit" size="sm">
                    Search
                  </Button>
                </form>
              </div>
            </CardHeader>

            <CardContent>
              {errorMsg ? (
                <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
                  <AlertCircle className="h-4 w-4 text-rose-600" aria-hidden="true" />
                  <span>{errorMsg}</span>
                </div>
              ) : loading ? (
                <div className="h-36 animate-pulse rounded-xl bg-slate-100" />
              ) : users.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  No users matched your search filter.
                </p>
              ) : (
                <div className="overflow-x-auto rounded-xl border border-slate-200/80">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                      <tr>
                        <th className="px-4 py-3">User</th>
                        <th className="px-4 py-3">Role</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Completion</th>
                        <th className="px-4 py-3">Verification</th>
                        <th className="px-4 py-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {users.map((entry) => (
                        <tr key={entry.id} className="hover:bg-sky-50/40">
                          <td className="px-4 py-3">
                            <p className="font-semibold text-slate-900">{entry.full_name}</p>
                            <p className="text-xs text-slate-500">{entry.email}</p>
                          </td>
                          <td className="px-4 py-3 capitalize">
                            <Badge tone="blue">{entry.role}</Badge>
                          </td>
                          <td className="px-4 py-3 capitalize">
                            <Badge tone={entry.account_status === "active" ? "green" : "red"}>
                              {entry.account_status}
                            </Badge>
                          </td>
                          <td className="px-4 py-3 text-xs font-medium text-slate-700">
                            {entry.profile_completion_percentage}%
                            {!entry.profile_exists && entry.role !== "admin" ? (
                              <span className="ml-1.5 text-slate-400">(No profile)</span>
                            ) : null}
                          </td>
                          <td className="px-4 py-3 text-xs capitalize">
                            {entry.verification_status ? (
                              <Badge tone={getVerificationStatusMeta(entry.verification_status).tone}>
                                {getVerificationStatusMeta(entry.verification_status).label}
                              </Badge>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => void handleInspectUser(entry.id)}
                            >
                              View Summary
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {loadingDetail ? (
            <div className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ) : selectedDetail ? (
            <Card className="border-sky-100">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">
                      Account &amp; Profile Summary: {selectedDetail.user.full_name}
                    </CardTitle>
                    <CardDescription>{selectedDetail.user.email}</CardDescription>
                  </div>
                  <Badge tone="blue" className="capitalize">
                    {selectedDetail.user.role}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
                <div>
                  <span className="text-xs text-slate-500">Account Status</span>
                  <p className="font-medium capitalize text-slate-900">
                    {selectedDetail.user.account_status}
                  </p>
                </div>
                <div>
                  <span className="text-xs text-slate-500">Profile Completion</span>
                  <p className="font-medium text-slate-900">
                    {selectedDetail.user.profile_completion_percentage}%
                  </p>
                </div>
                <div>
                  <span className="text-xs text-slate-500">Created At</span>
                  <p className="font-medium text-slate-900">
                    {new Date(selectedDetail.user.created_at).toLocaleDateString()}
                  </p>
                </div>

                {selectedDetail.patient_profile ? (
                  <div className="col-span-full rounded-xl border border-slate-100 bg-slate-50/70 p-4 text-xs text-slate-700 space-y-1">
                    <p className="font-semibold text-[#0f2b4c]">Patient Profile Summary</p>
                    <p>
                      Phone: {selectedDetail.patient_profile.phone_number || "Not provided"} ·
                      Location:{" "}
                      {[
                        selectedDetail.patient_profile.city,
                        selectedDetail.patient_profile.state,
                        selectedDetail.patient_profile.country,
                      ]
                        .filter(Boolean)
                        .join(", ") || "Not provided"}
                    </p>
                  </div>
                ) : null}

                {selectedDetail.doctor_profile ? (
                  <div className="col-span-full rounded-xl border border-slate-100 bg-slate-50/70 p-4 text-xs text-slate-700 space-y-1">
                    <p className="font-semibold text-[#0f2b4c]">Doctor Profile Summary</p>
                    <p>
                      Specialization:{" "}
                      {selectedDetail.doctor_profile.specialization || "Not provided"} ·
                      Qualification:{" "}
                      {selectedDetail.doctor_profile.qualification || "Not provided"} ·
                      Clinic: {selectedDetail.doctor_profile.clinic_name || "Not provided"}
                    </p>
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ) : null}
        </div>
      )}
    </DashboardShell>
  );
}

export default function AdminDashboardPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminDashboardContent />
    </ProtectedRoute>
  );
}
