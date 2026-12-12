"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CalendarClock, RefreshCw, ShieldCheck } from "lucide-react";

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
import { getAdminAppointmentOverview } from "@/services/appointments";
import type { AdminAppointmentOverviewData } from "@/types/appointment";

export function AdminAppointmentsOverview() {
  const { authorizedRequest } = useAuth();
  const [overview, setOverview] = useState<AdminAppointmentOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    const res = await getAdminAppointmentOverview(authorizedRequest);
    if (res.ok && res.data) {
      setOverview(res.data);
    } else {
      setErrorMsg(res.errorMessage || "Unable to load operational appointment overview.");
    }
    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sky-100 bg-white p-5 shadow-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge tone="darkBlue">Operational Overview</Badge>
            <Badge tone="green">
              Privacy Enforced — Zero Private Clinical Notes
            </Badge>
          </div>
          <h2 className="text-xl font-bold text-[#0f2b4c]">
            Appointment Operations Monitor
          </h2>
          <p className="text-xs text-slate-600">
            Aggregated appointment counts and doctor workload metrics ({overview?.app_timezone ?? "Asia/Kolkata"}).
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
          <RefreshCw
            className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh
        </Button>
      </div>

      {errorMsg ? (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      {overview ? (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <Card className="border-sky-100">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Total Appointments</p>
                <p className="mt-1 text-2xl font-bold text-[#0f2b4c]">
                  {overview.total_appointments}
                </p>
              </CardContent>
            </Card>
            <Card className="border-amber-100">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Pending</p>
                <p className="mt-1 text-2xl font-bold text-amber-700">
                  {overview.pending_count}
                </p>
              </CardContent>
            </Card>
            <Card className="border-sky-100">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Confirmed</p>
                <p className="mt-1 text-2xl font-bold text-sky-700">
                  {overview.confirmed_count}
                </p>
              </CardContent>
            </Card>
            <Card className="border-emerald-100">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Completed</p>
                <p className="mt-1 text-2xl font-bold text-emerald-700">
                  {overview.completed_count}
                </p>
              </CardContent>
            </Card>
            <Card className="border-slate-200">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Cancelled</p>
                <p className="mt-1 text-2xl font-bold text-slate-700">
                  {overview.cancelled_count}
                </p>
              </CardContent>
            </Card>
            <Card className="border-sky-100">
              <CardContent className="p-4">
                <p className="text-xs font-medium text-slate-500">Today ({overview.today_date})</p>
                <p className="mt-1 text-2xl font-bold text-[#0f2b4c]">
                  {overview.today_appointments_count}
                </p>
              </CardContent>
            </Card>
          </div>

          <Card className="border-sky-100">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <CalendarClock className="h-4 w-4 text-sky-600" aria-hidden="true" />
                Doctor Operational Statistics
              </CardTitle>
              <CardDescription>
                Aggregated appointment counts per specialist without exposing consultation notes.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {overview.doctor_statistics.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-600">
                  No appointments recorded yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500">
                      <tr>
                        <th className="py-2 pr-4 font-semibold">Doctor</th>
                        <th className="py-2 pr-4 font-semibold">Specialization</th>
                        <th className="py-2 pr-4 font-semibold">Total</th>
                        <th className="py-2 pr-4 font-semibold">Pending</th>
                        <th className="py-2 pr-4 font-semibold">Confirmed</th>
                        <th className="py-2 pr-4 font-semibold">Completed</th>
                        <th className="py-2 font-semibold">Cancelled</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {overview.doctor_statistics.map((doc) => (
                        <tr key={doc.doctor_user_id}>
                          <td className="py-2.5 pr-4 font-semibold text-[#0f2b4c]">
                            {doc.doctor_name}
                          </td>
                          <td className="py-2.5 pr-4 text-slate-600">
                            {doc.specialization || "Ophthalmology"}
                          </td>
                          <td className="py-2.5 pr-4 font-medium">{doc.total_appointments}</td>
                          <td className="py-2.5 pr-4">{doc.pending_count}</td>
                          <td className="py-2.5 pr-4">{doc.confirmed_count}</td>
                          <td className="py-2.5 pr-4">{doc.completed_count}</td>
                          <td className="py-2.5">{doc.cancelled_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <div className="mt-4 flex items-center gap-2 text-[11px] text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                <span>
                  Administrators do not receive automatic access to private consultation notes or medical records.
                </span>
              </div>
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}
