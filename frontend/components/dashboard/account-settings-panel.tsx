"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { KeyRound, ShieldCheck, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";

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
import { validateConfirmPassword, validatePassword } from "@/lib/auth-validation";
import type { SessionItem, SessionListData } from "@/types/auth";

export function AccountSettingsPanel() {
  const router = useRouter();
  const { user, authorizedRequest, clearSessionState } = useAuth();

  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(true);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [pwdMessage, setPwdMessage] = useState<string | null>(null);
  const [pwdError, setPwdError] = useState<string | null>(null);
  const [changingPwd, setChangingPwd] = useState(false);

  const loadSessions = useCallback(async () => {
    setLoadingSessions(true);
    const res = await authorizedRequest<SessionListData>("/auth/sessions", {
      method: "GET",
      credentials: "include",
    });
    if (res.ok && res.data) {
      setSessions(res.data.sessions);
    }
    setLoadingSessions(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  const handleRevokeSession = async (sessionId: string) => {
    const res = await authorizedRequest<{ revoked_session_id: string }>(
      `/auth/sessions/${encodeURIComponent(sessionId)}`,
      {
        method: "DELETE",
        credentials: "include",
      }
    );
    if (res.ok) {
      await loadSessions();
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
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
              <CardTitle>Account Security Overview</CardTitle>
            </div>
            <CardDescription>
              Email changes are managed separately in a future phase to protect clinical
              account identity.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 space-y-2">
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Registered Email</span>
                <span className="font-medium text-slate-900">{user?.email}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Role</span>
                <span className="font-medium capitalize text-[#0f3460]">{user?.role}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Account Status</span>
                <span className="font-medium capitalize text-emerald-700">
                  {user?.account_status}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
              <CardTitle>Change Password</CardTitle>
            </div>
            <CardDescription>
              Updating your password revokes all active refresh sessions and requires a new
              sign in.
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
                {changingPwd ? "Updating..." : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Active Refresh Sessions</CardTitle>
          <CardDescription>
            Manage active browser sessions stored via hashed refresh tokens.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loadingSessions ? (
            <p className="text-sm text-slate-500">Loading active sessions...</p>
          ) : sessions.length === 0 ? (
            <p className="text-sm text-slate-500">No active sessions found.</p>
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
    </div>
  );
}
