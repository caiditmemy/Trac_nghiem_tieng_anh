import { cleanup, render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { NotificationBell } from "@/components/layout/NotificationBell"

describe("NotificationBell", () => {
  const fetchMock = vi.fn<typeof fetch>()

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock)
    localStorage.setItem("nambede.token", "jwt-1")
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    fetchMock.mockReset()
    localStorage.clear()
  })

  function renderBell() {
    return render(
      <MemoryRouter>
        <NotificationBell />
      </MemoryRouter>
    )
  }

  it("shows how many notifications are unread", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ unread: 2, items: [] }), { status: 200 }))

    renderBell()

    expect(await screen.findByRole("button", { name: "Thông báo, 2 chưa đọc" })).toBeTruthy()
    expect(screen.getByText("2")).toBeTruthy()
    expect(fetchMock.mock.calls[0][0]).toBe("/api/notifications?limit=10")
  })

  it("caps the count at 9+", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ unread: 14, items: [] }), { status: 200 }))

    renderBell()

    expect(await screen.findByText("9+")).toBeTruthy()
  })

  it("stays without a count when Notification Service is down", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ status: 502, message: "notification-service is unavailable" }), { status: 502 }))

    renderBell()

    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled())
    expect(screen.getByRole("button", { name: "Thông báo" })).toBeTruthy()
  })
})
