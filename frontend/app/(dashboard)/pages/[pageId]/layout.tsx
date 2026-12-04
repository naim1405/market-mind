"use client"

import { useParams, useRouter } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

import { AppSidebar } from "@/components/app-sidebar"
import { ConnectResult } from "@/components/connect-result"
import { FullPageSpinner } from "@/components/full-page-spinner"
import { ListError } from "@/components/list-states"
import { ThemeToggle } from "@/components/theme-toggle"
import { Separator } from "@/components/ui/separator"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { api, errorMessage } from "@/lib/api/client"
import { type Page, rememberPage } from "@/lib/pages"

// the app shell for one page: sidebar with page switcher, then the screen
export default function PageShell({ children }: { children: React.ReactNode }) {
  const { pageId } = useParams<{ pageId: string }>()
  const router = useRouter()
  const [pages, setPages] = useState<Page[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    api.GET("/api/v1/me/pages/").then(({ data, error }) => {
      if (data) setPages(data)
      else setError(errorMessage(error))
    })
  }, [attempt])

  const current = pages?.find((p) => p.id === pageId)

  useEffect(() => {
    if (current) rememberPage(current.id)
    // an old bookmark or someone else's page: start over from the page picker
    else if (pages) router.replace("/")
  }, [current, pages, router])

  if (error && !pages)
    return (
      <main className="mx-auto max-w-xl p-6">
        <ListError
          message={error}
          onRetry={() => {
            setError(null)
            setAttempt((n) => n + 1)
          }}
        />
      </main>
    )
  if (!pages || !current) return <FullPageSpinner />

  return (
    <SidebarProvider>
      <AppSidebar pages={pages} current={current} onConnectError={setError} />
      <SidebarInset>
        <header className="flex h-12 items-center gap-2 px-4">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="truncate text-sm text-muted-foreground">
            {current.name}
          </span>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </header>
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 p-4 md:p-6">
          <Suspense>
            <ConnectResult />
          </Suspense>
          {error && <ListError message={error} />}
          {children}
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}
