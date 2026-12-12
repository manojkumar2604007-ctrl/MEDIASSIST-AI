"use client";

import { ArrowLeft, ShieldAlert } from "lucide-react";
import Link from "next/link";

import { Footer } from "@/components/layout/footer";
import { Navbar } from "@/components/layout/navbar";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { getDashboardPathForRole } from "@/lib/auth-validation";

export default function UnauthorizedPage() {
  const { isAuthenticated, user } = useAuth();
  const safeDestination =
    isAuthenticated && user ? getDashboardPathForRole(user.role) : "/login";

  return (
    <div className="flex min-h-screen flex-col bg-slate-50/40">
      <Navbar />
      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <Card className="w-full max-w-md border-rose-200 text-center shadow-md">
          <CardHeader className="items-center space-y-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 ring-1 ring-rose-200">
              <ShieldAlert className="h-6 w-6" aria-hidden="true" />
            </span>
            <CardTitle className="text-2xl">Access Not Permitted</CardTitle>
            <CardDescription>
              Your current account role does not have permission to view this protected
              route.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link
              href={safeDestination}
              className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-[#0f3460] px-5 text-sm font-medium text-white hover:bg-[#16447c]"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              {isAuthenticated && user ? "Return to Your Workspace" : "Go to Sign In"}
            </Link>
            <Link
              href="/"
              className="inline-flex h-10 w-full items-center justify-center rounded-lg border border-slate-200 bg-white px-5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Back to Home
            </Link>
          </CardContent>
        </Card>
      </main>
      <Footer />
    </div>
  );
}
