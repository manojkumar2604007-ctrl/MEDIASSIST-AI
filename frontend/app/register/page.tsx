import { ArrowRight, ShieldAlert, Stethoscope, Users } from "lucide-react";
import Link from "next/link";

import { Footer } from "@/components/layout/footer";
import { Navbar } from "@/components/layout/navbar";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function RegisterChoicePage() {
  return (
    <div className="flex min-h-screen flex-col bg-gradient-to-b from-sky-50/60 via-white to-white">
      <Navbar />

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-4 py-14 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <Badge tone="blue">Account Registration</Badge>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-[#0f2b4c] sm:text-4xl">
            Choose Your MediAssist AI Role
          </h1>
          <p className="mt-3 text-base text-slate-600">
            Select how you will collaborate on eye-care records. Administrator accounts are
            provisioned securely by system operators and cannot be self-registered.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2">
          <Card className="flex flex-col justify-between border-sky-100 transition-shadow hover:shadow-md">
            <CardHeader className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-sky-50 text-sky-700 ring-1 ring-sky-200">
                  <Users className="h-6 w-6" aria-hidden="true" />
                </span>
                <Badge tone="green">Immediate Access</Badge>
              </div>
              <CardTitle className="text-xl">Register as Patient</CardTitle>
              <CardDescription>
                Create your personal account to manage your upcoming eye-care profile,
                appointments, and prescriptions.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/register/patient"
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#0f3460] px-5 text-sm font-medium text-white transition-colors hover:bg-[#16447c]"
              >
                Continue as Patient
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </CardContent>
          </Card>

          <Card className="flex flex-col justify-between border-sky-100 transition-shadow hover:shadow-md">
            <CardHeader className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#0f3460]/10 text-[#0f3460] ring-1 ring-[#0f3460]/20">
                  <Stethoscope className="h-6 w-6" aria-hidden="true" />
                </span>
                <Badge tone="amber">Pending Verification</Badge>
              </div>
              <CardTitle className="text-xl">Register as Doctor</CardTitle>
              <CardDescription>
                For ophthalmologists and optometrists. Accounts start in pending status
                until credential verification is completed in a later phase.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/register/doctor"
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-5 text-sm font-medium text-[#0f3460] transition-colors hover:bg-sky-100"
              >
                Continue as Doctor
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </CardContent>
          </Card>
        </div>

        <div className="mt-8 flex flex-col items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white px-5 py-4 text-xs text-slate-600 sm:flex-row">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <span>Already have an account or administrator credentials?</span>
          </div>
          <Link href="/login" className="font-semibold text-[#0f3460] hover:underline">
            Sign in to your account
          </Link>
        </div>
      </main>

      <Footer />
    </div>
  );
}
