"use client"

import { AppSidebar } from "@/components/app-sidebar"
import { ThemeToggle } from "@/components/theme-toggle"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import type { Page } from "@/lib/pages"

// sidebar + top bar around every signed-in screen; `current` is missing before
// the first page is connected, which disables the sections that need one
export function AppShell({
  pages,
  current,
  onConnectError,
  children,
}: {
  pages: Page[]
  current?: Page
  onConnectError: (message: string) => void
  children: React.ReactNode
}) {
  return (
    <SidebarProvider>
      <AppSidebar
        pages={pages}
        current={current}
        onConnectError={onConnectError}
      />
      <SidebarInset>
        <header className="flex h-12 items-center gap-2 px-4">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="truncate text-sm text-muted-foreground">
            {current?.name ?? "Market Mind"}
          </span>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </header>
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 p-4 md:p-6">
          {children}
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}
