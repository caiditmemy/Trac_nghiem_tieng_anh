import { api } from "@/lib/api"
import { formatDate } from "@/lib/format"
import type { Inbox } from "@/types"

/** Notification Service calls (through the gateway). */
export const notificationApi = {
  inbox: (limit = 10) => api<Inbox>(`/notifications?limit=${limit}`),
  read: (id: number) => api<void>(`/notifications/${id}/read`, { method: "POST" }),
  readAll: () => api<void>("/notifications/read-all", { method: "POST" }),
}

/** "vừa xong", "5 phút trước", "3 giờ trước", "2 ngày trước", then the date. */
export function timeAgo(iso: string, now: Date = new Date()): string {
  const minutes = Math.floor((now.getTime() - new Date(iso).getTime()) / 60_000)
  if (minutes < 1) return "vừa xong"
  if (minutes < 60) return `${minutes} phút trước`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} giờ trước`
  const days = Math.floor(hours / 24)
  return days < 7 ? `${days} ngày trước` : formatDate(iso)
}
