import { Bell, CalendarClock, CheckCheck, ClipboardList } from "lucide-react"
import { useCallback, useEffect, useState } from "react"
import { useNavigate } from "react-router"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { notificationApi, timeAgo } from "@/lib/notifications"
import type { AppNotification, Inbox } from "@/types"

/** How often the bell asks for new notifications while the page is open. */
const REFRESH_MS = 60_000

/**
 * Students' bell in the top bar: new exercises and due dates coming up (Notification Service).
 * If the service cannot be reached the bell stays, without a count.
 */
export function NotificationBell() {
  const navigate = useNavigate()
  const [inbox, setInbox] = useState<Inbox | null>(null)
  const [failed, setFailed] = useState(false)

  const refresh = useCallback(() => {
    notificationApi
      .inbox()
      .then((next) => {
        setInbox(next)
        setFailed(false)
      })
      .catch(() => setFailed(true))
  }, [])

  useEffect(() => {
    refresh()
    const timer = window.setInterval(refresh, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [refresh])

  const unread = inbox?.unread ?? 0

  async function open(item: AppNotification) {
    if (!item.read) {
      await notificationApi.read(item.id).catch(() => undefined)
      refresh()
    }
    if (item.link) navigate(item.link)
  }

  async function readAll() {
    await notificationApi.readAll().catch(() => undefined)
    refresh()
  }

  return (
    <DropdownMenu onOpenChange={(isOpen) => isOpen && refresh()}>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className="relative"
            aria-label={unread > 0 ? `Thông báo, ${unread} chưa đọc` : "Thông báo"}
          />
        }
      >
        <Bell />
        {unread > 0 ? (
          <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] leading-none font-semibold text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        ) : null}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex items-center justify-between text-foreground">
            <span className="text-sm font-medium">Thông báo</span>
            {unread > 0 ? <span className="text-xs font-normal text-muted-foreground">{unread} chưa đọc</span> : null}
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        {failed && !inbox ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">Không tải được thông báo. Vui lòng thử lại sau.</p>
        ) : !inbox || inbox.items.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">Chưa có thông báo nào.</p>
        ) : (
          inbox.items.map((item) => {
            const Icon = item.kind === "EXERCISE_DUE_SOON" ? CalendarClock : ClipboardList
            return (
              <DropdownMenuItem key={item.id} onClick={() => void open(item)} className="items-start gap-2.5 py-2">
                <Icon aria-hidden="true" className={item.kind === "EXERCISE_DUE_SOON" ? "mt-0.5 text-amber-600 dark:text-amber-400" : "mt-0.5 text-primary"} />
                <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className={item.read ? "text-sm" : "text-sm font-semibold"}>{item.title}</span>
                  <span className="text-xs text-muted-foreground">{item.body}</span>
                  <span className="text-xs text-muted-foreground">{timeAgo(item.createdAt)}</span>
                </span>
                {item.read ? null : <span aria-label="Chưa đọc" className="mt-1.5 size-2 shrink-0 rounded-full bg-primary" />}
              </DropdownMenuItem>
            )
          })
        )}
        {unread > 0 ? (
          <>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => void readAll()}>
              <CheckCheck aria-hidden="true" />
              Đánh dấu đã đọc tất cả
            </DropdownMenuItem>
          </>
        ) : null}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
