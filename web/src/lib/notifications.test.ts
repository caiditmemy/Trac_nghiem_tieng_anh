import { describe, expect, it } from "vitest"

import { timeAgo } from "@/lib/notifications"

describe("timeAgo", () => {
  const now = new Date("2026-10-10T10:00:00Z")

  it("says how long ago in Vietnamese", () => {
    expect(timeAgo("2026-10-10T09:59:40Z", now)).toBe("vừa xong")
    expect(timeAgo("2026-10-10T09:55:00Z", now)).toBe("5 phút trước")
    expect(timeAgo("2026-10-10T07:00:00Z", now)).toBe("3 giờ trước")
    expect(timeAgo("2026-10-08T10:00:00Z", now)).toBe("2 ngày trước")
  })

  it("gives the date after a week", () => {
    expect(timeAgo("2026-09-01T10:00:00Z", now)).toBe(new Date("2026-09-01T10:00:00Z").toLocaleDateString("vi-VN"))
  })
})
