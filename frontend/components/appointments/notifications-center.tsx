"use client";

import { useCallback, useEffect, useState } from "react";
import { Bell, Check, CheckCheck, RefreshCw } from "lucide-react";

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
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/services/appointments";
import type { NotificationItem } from "@/types/appointment";

interface NotificationsCenterProps {
  refreshSignal?: number;
}

export function NotificationsCenter({ refreshSignal = 0 }: NotificationsCenterProps) {
  const { authorizedRequest } = useAuth();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await listNotifications(authorizedRequest);
    if (res.ok && res.data) {
      setItems(res.data.notifications);
      setUnreadCount(res.data.unread_count);
    }
    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void load();
  }, [load, refreshSignal]);

  const handleMarkRead = async (id: string) => {
    const res = await markNotificationRead(authorizedRequest, id);
    if (res.ok) {
      await load();
    }
  };

  const handleMarkAll = async () => {
    const res = await markAllNotificationsRead(authorizedRequest);
    if (res.ok) {
      await load();
    }
  };

  return (
    <Card className="border-sky-100">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Bell className="h-4 w-4 text-sky-600" aria-hidden="true" />
              Appointment Notifications
              {unreadCount > 0 ? (
                <Badge tone="blue">{unreadCount} unread</Badge>
              ) : (
                <Badge tone="green">All caught up</Badge>
              )}
            </CardTitle>
            <CardDescription>
              Database-persisted appointment, rescheduling, and consultation updates.
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {unreadCount > 0 ? (
              <Button variant="outline" size="sm" onClick={() => void handleMarkAll()}>
                <CheckCheck className="h-4 w-4" aria-hidden="true" />
                Mark all read
              </Button>
            ) : null}
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void load()}
              disabled={loading}
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-600">
            No notifications yet.
          </p>
        ) : (
          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {items.map((n) => (
              <div
                key={n.id}
                className={`flex items-start justify-between gap-3 rounded-xl border p-3 text-xs ${
                  n.is_read
                    ? "border-slate-200 bg-white text-slate-600"
                    : "border-sky-200 bg-sky-50/70 text-[#0f2b4c]"
                }`}
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{n.title}</span>
                    {!n.is_read ? <Badge tone="blue">New</Badge> : null}
                  </div>
                  <p>{n.message}</p>
                  <p className="text-[11px] text-slate-500">
                    {new Date(n.created_at).toLocaleString()}
                  </p>
                </div>
                {!n.is_read ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleMarkRead(n.id)}
                  >
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    Read
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
