"use client";

import { useEffect } from "react";
import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/hooks/use-auth";
import type { UserRole } from "@/types/auth";

interface ProtectedRouteProps {
  allowedRoles: UserRole[];
  children: React.ReactNode;
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const router = useRouter();
  const { isLoading, isAuthenticated, user } = useAuth();

  const isAuthorized = Boolean(
    isAuthenticated && user && allowedRoles.includes(user.role)
  );

  useEffect(() => {
    if (isLoading) {
      return;
    }
    if (!isAuthenticated || !user) {
      router.replace("/login");
      return;
    }
    if (!allowedRoles.includes(user.role)) {
      router.replace("/unauthorized");
    }
  }, [allowedRoles, isAuthenticated, isLoading, router, user]);

  if (isLoading || !isAuthorized) {
    return (
      <div className="flex min-h-[70vh] flex-col items-center justify-center gap-3 px-4 text-center">
        <Loader2 className="h-7 w-7 animate-spin text-[#0f3460]" aria-hidden="true" />
        <p className="text-sm font-medium text-slate-600">
          Verifying your authenticated session...
        </p>
      </div>
    );
  }

  return <>{children}</>;
}
