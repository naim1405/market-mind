"use client"

import { useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"

type Page = components["schemas"]["PageResponse"]

export default function DashboardPage() {
  const [pages, setPages] = useState<Page[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [connecting, setConnecting] = useState(false)

  useEffect(() => {
    api.GET("/api/v1/me/pages/").then(({ data, error }) => {
      if (data) setPages(data)
      else setError(errorMessage(error))
    })
  }, [])

  // the backend sets the state cookie and hands back facebook's dialog url
  async function connectFacebook() {
    setConnecting(true)
    const { data, error } = await api.GET("/api/v1/auth/facebook")
    if (data) return window.location.assign(data.url)
    setError(errorMessage(error))
    setConnecting(false)
  }

  return (
    <div className="flex flex-col gap-4">
      <Suspense>
        <ConnectResult />
      </Suspense>
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Facebook pages</CardTitle>
          <CardDescription>The pages your AI assistant replies on.</CardDescription>
          <CardAction>
            <Button onClick={connectFacebook} disabled={connecting}>
              {connecting && <Spinner data-icon="inline-start" />}
              Connect Facebook page
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent>
          {pages === null ? (
            !error && <Spinner />
          ) : pages.length === 0 ? (
            <p className="text-sm text-muted-foreground">No pages connected yet.</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {pages.map((page) => (
                <li key={page.id}>{page.name}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

// facebook's callback lands back here with ?facebook=connected or ?facebook=denied
function ConnectResult() {
  const result = useSearchParams().get("facebook")
  if (result === "connected")
    return (
      <Alert>
        <AlertDescription>Facebook pages connected.</AlertDescription>
      </Alert>
    )
  if (result === "denied")
    return (
      <Alert variant="destructive">
        <AlertDescription>Facebook connection was cancelled.</AlertDescription>
      </Alert>
    )
  return null
}
