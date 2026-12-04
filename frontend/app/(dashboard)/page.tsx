"use client"

import { CheckIcon, XIcon } from "lucide-react"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

import { ConnectResult } from "@/components/connect-result"
import { FullPageSpinner } from "@/components/full-page-spinner"
import { ListError } from "@/components/list-states"
import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { api, errorMessage } from "@/lib/api/client"
import { useAuth } from "@/lib/auth"
import { lastPage, startFacebookConnect } from "@/lib/pages"

const PERMISSIONS = [
  ["See the pages you manage", "So you can choose which page to connect."],
  [
    "Read and reply to Messenger chats",
    "This is how the assistant talks to customers.",
  ],
  [
    "Subscribe to page events",
    "So new messages reach the assistant instantly.",
  ],
]

// "/" has no screen of its own once a page exists: it opens the last-used page
export default function HomePage() {
  return (
    <Suspense fallback={<FullPageSpinner />}>
      <Home />
    </Suspense>
  )
}

function Home() {
  const router = useRouter()
  const query = useSearchParams().toString()
  const [state, setState] = useState<"loading" | "empty" | { error: string }>(
    "loading"
  )

  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    api.GET("/api/v1/me/pages/").then(({ data, error }) => {
      if (!data) return setState({ error: errorMessage(error) })
      const page = lastPage(data)
      // keep ?facebook=connected so the page shell can show the notice
      if (page) router.replace(`/pages/${page.id}${query ? `?${query}` : ""}`)
      else setState("empty")
    })
  }, [router, query, attempt])

  if (state === "loading") return <FullPageSpinner />
  if (state !== "empty")
    return (
      <main className="mx-auto max-w-xl p-6">
        <ListError
          message={state.error}
          onRetry={() => {
            setState("loading")
            setAttempt((n) => n + 1)
          }}
        />
      </main>
    )
  return <FirstRun />
}

// a new shop owner has nothing to manage until a page is connected
function FirstRun() {
  const { logout } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [connecting, setConnecting] = useState(false)

  async function connect() {
    setConnecting(true)
    setError(await startFacebookConnect())
    setConnecting(false)
  }

  return (
    <main className="flex min-h-svh flex-col">
      <header className="flex items-center justify-between px-6 py-3">
        <span className="font-medium">Market Mind</span>
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <Button variant="ghost" size="sm" onClick={logout}>
            Log out
          </Button>
        </div>
      </header>
      <div className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-4 p-4">
        <ConnectResult />
        {error && <ListError message={error} />}
        <Card>
          <CardHeader>
            <CardTitle>Connect your Facebook page</CardTitle>
            <CardDescription>
              Your assistant replies to customers on this page&apos;s Messenger.
              You&apos;ll pick the page in Facebook&apos;s window.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-3 text-sm">
              {PERMISSIONS.map(([title, body]) => (
                <li key={title} className="flex gap-3">
                  <CheckIcon className="mt-0.5 size-4 shrink-0" aria-hidden />
                  <span className="flex flex-col">
                    <span className="font-medium">{title}</span>
                    <span className="text-muted-foreground">{body}</span>
                  </span>
                </li>
              ))}
              <li className="flex gap-3">
                <XIcon className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span className="flex flex-col">
                  <span className="font-medium">
                    It will never post on your page
                  </span>
                  <span className="text-muted-foreground">
                    Or read your personal profile.
                  </span>
                </span>
              </li>
            </ul>
          </CardContent>
          <CardFooter className="justify-end">
            <Button onClick={connect} disabled={connecting}>
              {connecting && <Spinner data-icon="inline-start" />}
              Continue with Facebook
            </Button>
          </CardFooter>
        </Card>
      </div>
    </main>
  )
}
