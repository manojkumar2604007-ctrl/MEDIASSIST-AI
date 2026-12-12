"use client";

import { useState } from "react";
import Image from "next/image";
import { LogOut, Menu, X, type LucideIcon } from "lucide-react";

import { BrandLogo } from "@/components/common/brand-logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AccountStatus, UserRole } from "@/types/auth";

export interface SidebarNavItem {
  id: string;
  label: string;
  icon: LucideIcon;
  comingSoon?: boolean;
}

interface DashboardShellProps {
  role: UserRole;
  userName: string;
  userEmail: string;
  accountStatus: AccountStatus;
  avatarUrl?: string | null;
  navItems: SidebarNavItem[];
  activeTab: string;
  onSelectTab: (tabId: string) => void;
  onLogout: () => Promise<void>;
  headerExtra?: React.ReactNode;
  children: React.ReactNode;
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) {
    return "MA";
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function DashboardShell({
  role,
  userName,
  userEmail,
  accountStatus,
  avatarUrl,
  navItems,
  activeTab,
  onSelectTab,
  onLogout,
  headerExtra,
  children,
}: DashboardShellProps) {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogoutClick = async () => {
    setLoggingOut(true);
    try {
      await onLogout();
    } finally {
      setLoggingOut(false);
    }
  };

  const renderNavList = () => (
    <div className="flex flex-1 flex-col justify-between gap-6 p-4">
      <nav className="space-y-1.5" aria-label="Dashboard navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          if (item.comingSoon) {
            return (
              <div
                key={item.id}
                aria-disabled="true"
                className="flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400"
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="truncate">{item.label}</span>
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-500">
                  Soon
                </span>
              </div>
            );
          }

          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectTab(item.id);
                setMobileSidebarOpen(false);
              }}
              className={cn(
                "flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors",
                isActive
                  ? "bg-sky-50 text-[#0f3460] ring-1 ring-sky-200"
                  : "text-slate-700 hover:bg-slate-100 hover:text-[#0f2b4c]"
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  isActive ? "text-sky-700" : "text-slate-500"
                )}
                aria-hidden="true"
              />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-200/80 pt-4">
        <Button
          variant="outline"
          size="md"
          className="w-full justify-start text-slate-700 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-800"
          onClick={() => void handleLogoutClick()}
          disabled={loggingOut}
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          {loggingOut ? "Signing out..." : "Logout"}
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50/60">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200/80 bg-white lg:flex">
        <div className="flex h-16 items-center border-b border-slate-200/80 px-5">
          <BrandLogo subtitle={`${role} portal`} />
        </div>
        {renderNavList()}
      </aside>

      {/* Mobile Sidebar Drawer */}
      {mobileSidebarOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-white shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4">
              <BrandLogo subtitle={`${role} portal`} />
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(false)}
                aria-label="Close sidebar"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNavList()}
          </aside>
        </div>
      ) : null}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Open navigation sidebar"
              className="inline-flex items-center justify-center rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-50 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="darkBlue" className="capitalize">
                {role}
              </Badge>
              <Badge tone={accountStatus === "active" ? "green" : "red"} className="capitalize">
                Account: {accountStatus}
              </Badge>
              {headerExtra}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-semibold text-[#0f2b4c]">{userName}</p>
              <p className="text-xs text-slate-500">{userEmail}</p>
            </div>
            {avatarUrl ? (
              <Image
                src={avatarUrl}
                alt={userName}
                width={36}
                height={36}
                unoptimized
                className="h-9 w-9 rounded-full border border-sky-200 object-cover"
              />
            ) : (
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-sky-100 text-xs font-bold text-[#0f3460] ring-1 ring-sky-200">
                {getInitials(userName)}
              </span>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
