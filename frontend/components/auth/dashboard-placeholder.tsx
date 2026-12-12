"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Clock,
  KeyRound,
  LogOut,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useRouter } from "next/navigation";

import { Footer } from "@/components/layout/footer";
import { Navbar } from "@/components/layout/navbar";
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
  validateConfirmPassword,
  validatePassword,
} from "@/lib/auth-validation";
import type {
  RoleAccessTestData,
  SessionItem,
  SessionListData,
  UserRole,
} from "@/types/auth";

interface DashboardPlaceholderProps {
  expectedRole: UserRole;
  title: string;
  subtitle: string;
}

export function DashboardPlaceholder({
  expectedRole,
  title,
  subtitle,
}: DashboardPlaceholderProps) {
  const router = useRouter();
  const { user, authorizedRequest, logout, clearSessionState } = useAuth();

  const [rbacStatus, setRbacStatus] = useState<RoleAccessTestData | null>(null);
  const [rbacError, setRbacError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [loadingChecks, setLoadingChecks] = useState(true);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [pwdMessage, setPwdMessage] = useState<string | null>(null);
  const [pwdError, setPwdError] = useState<string | null>(null);
  const [changingPwd, setChangingPwd] = useState(false);

  const loadVerificationData = useCallback(async () => {
    setLoadingChecks(true);
    setRbacError(null);

    const [rbacRes, sessionsRes] = await Promise.all([
      authorizedRequest<RoleAccessTestData>(`/${expectedRole}/test-access`, {
        method: "GET",
      }),
      authorizedRequest<SessionListData>("/auth/sessions", {
        method: "GET",
        credentials: "include",
      }),
    ]);

    if (rbacRes.ok && rbacRes.data) {
      setRbacStatus(rbacRes.data);
    } else {
      setRbacError(rbacRes.errorMessage || "Unable to verify role access.");
    }

    if (sessionsRes.ok && sessionsRes.data) {
      setSessions(sessionsRes.data.sessions);
    }

    setLoadingChecks(false);
  }, [authorizedRequest, expectedRole]);

  useEffect(() => {
    void loadVerificationData();
  }, [loadVerificationData]);

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const handleRevokeSession = async (sessionId: string) => {
    const res = await authorizedRequest<{ revoked_session_id: string }>(
      `/auth/sessions/${encodeURIComponent(sessionId)}`,
      {
        method: "DELETE",
        credentials: "include",
      }
    );
    if (res.ok) {
      await loadVerificationData();
    }
  };

  const handleChangePassword = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPwdError(null);
    setPwdMessage(null);

    if (!currentPassword) {
      setPwdError("Current password is required.");
      return;
    }
    const newErr = validatePassword(newPassword);
    if (newErr) {
      setPwdError(newErr);
      return;
    }
    const confirmErr = validateConfirmPassword(newPassword, confirmNewPassword);
    if (confirmErr) {
      setPwdError(confirmErr);
      return;
    }

    setChangingPwd(true);
    try {
      const res = await authorizedRequest<{ relogin_required: boolean }>(
        "/auth/change-password",
        {
          method: "POST",
          credentials: "include",
          body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
            confirm_new_password: confirmNewPassword,
          }),
        }
      );

      if (res.ok) {
        setPwdMessage("Password updated. Redirecting to sign in...");
        clearSessionState();
        router.replace("/login");
        return;
      }

      setPwdError(res.errorMessage || "Failed to update password.");
    } finally {
      setChangingPwd(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50/40">
      <Navbar />

      <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="blue">Phase 2 Protected Workspace</Badge>
              <Badge tone="green">{expectedRole.toUpperCase()}</Badge>
              {user?.verification_status ? (
                <Badge tone="amber">Verification: {user.verification_status}</Badge>
              ) : null}
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0f2b4c] sm:text-3xl">
              {title}
            </h1>
            <p className="max-w-2xl text-sm text-slate-600">{subtitle}</p>
          </div>

          <div className="flex items-center gap-2.5">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void loadVerificationData()}
              disabled={loadingChecks}
            >
              <RefreshCw
                className={`h-4 w-4 ${loadingChecks ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              Re-verify Access
            </Button>
            <Button variant="outline" size="sm" onClick={() => void handleLogout()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign Out
            </Button>
          </div>
        </div>

        {expectedRole === "doctor" && user?.verification_status === "pending" ? (
          <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-sm text-amber-950">
            <Clock className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">Credential Verification Pending</p>
              <p className="mt-0.5 text-xs text-amber-900">
                Your doctor account will remain pending until credential verification is
                completed in a later phase. Patient clinical records are not yet accessible.
              </p>
            </div>
          </div>
        ) : null}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
                <CardTitle>Authenticated Account &amp; RBAC Check</CardTitle>
              </div>
              <CardDescription>
                Authoritative user identity and backend role verification from{" "}
                <code>/api/v1/{expectedRole}/test-access</code>.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 text-sm sm:grid-cols-2">
                <div>
                  <span className="text-xs text-slate-500">Full Name</span>
                  <p className="font-semibold text-slate-900">{user?.full_name}</p>
                </div>
                <div>
                  <span className="text-xs text-slate-500">Email</span>
                  <p className="font-semibold text-slate-900">{user?.email}</p>
                </div>
                <div>
                  <span className="text-xs text-slate-500">Role</span>
                  <p className="font-semibold capitalize text-[#0f3460]">{user?.role}</p>
                </div>
                <div>
                  <span className="text-xs text-slate-500">Account Status</span>
                  <p className="font-semibold capitalize text-emerald-700">
                    {user?.account_status}
                  </p>
                </div>
              </div>

              {rbacStatus ? (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-sm text-emerald-950">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  <span>
                    Backend RBAC verified scope: <strong>{rbacStatus.access_scope}</strong>
                  </span>
                </div>
              ) : rbacError ? (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
                  {rbacError}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <KeyRound className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
                <CardTitle>Update Password</CardTitle>
              </div>
              <CardDescription>
                Changing your password revokes all active sessions and requires a fresh sign
                in.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={(e) => void handleChangePassword(e)} className="space-y-3">
                {pwdError ? (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-900">
                    {pwdError}
                  </div>
                ) : null}
                {pwdMessage ? (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
                    {pwdMessage}
                  </div>
                ) : null}

                <input
                  type="password"
                  placeholder="Current password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  disabled={changingPwd}
                  className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm"
                />
                <input
                  type="password"
                  placeholder="New password (min 10 characters)"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  disabled={changingPwd}
                  className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm"
                />
                <input
                  type="password"
                  placeholder="Confirm new password"
                  value={confirmNewPassword}
                  onChange={(e) => setConfirmNewPassword(e.target.value)}
                  disabled={changingPwd}
                  className="h-10 w-full rounded-lg border border-slate-200 px-3 text-sm"
                />
                <Button type="submit" size="sm" disabled={changingPwd}>
                  {changingPwd ? "Updating..." : "Change Password"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Active Refresh Sessions</CardTitle>
            <CardDescription>
              Session metadata stored in PostgreSQL using hashed refresh tokens.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {sessions.length === 0 ? (
              <p className="text-sm text-slate-500">No active sessions returned.</p>
            ) : (
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80">
                {sessions.map((session) => (
                  <div
                    key={session.id}
                    className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-slate-700">{session.id}</span>
                        {session.is_current ? <Badge tone="green">Current</Badge> : null}
                      </div>
                      <p className="text-xs text-slate-500">
                        Created {new Date(session.created_at).toLocaleString()} · Expires{" "}
                        {new Date(session.expires_at).toLocaleString()}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleRevokeSession(session.id)}
                    >
                      <Trash2 className="h-4 w-4 text-rose-600" aria-hidden="true" />
                      Revoke
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </main>

      <Footer />
    </div>
  );
}
