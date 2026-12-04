"use client"

import { ChevronRightIcon } from "lucide-react"
import Link from "next/link"
import { useState } from "react"

import { ListError } from "@/components/list-states"
import { setAssistantEnabled } from "@/components/setup/assistant-switch"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import { useCurrentPage } from "@/lib/page-context"

export default function SettingsPage() {
  const { page, reloadPages } = useCurrentPage()
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function toggle(enabled: boolean) {
    setPending(true)
    setError(await setAssistantEnabled(page.id, enabled))
    setPending(false)
    reloadPages()
  }

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <h1 className="text-2xl font-semibold">Settings</h1>
      {error && <ListError message={error} />}

      <Card>
        <CardHeader>
          <CardTitle>Assistant</CardTitle>
          <CardDescription>
            When it&apos;s off, new messages wait in your Meta inbox and you
            answer them yourself.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex items-center justify-between gap-4">
          <label htmlFor="assistant" className="flex flex-col">
            <span className="font-medium">
              Reply to customers on {page.name}
            </span>
            <span className="text-sm text-muted-foreground">
              {page.assistant_enabled
                ? "On: the assistant answers new messages."
                : "Off. Turning it on needs the setup steps done."}
            </span>
          </label>
          <Switch
            id="assistant"
            aria-label={`Assistant replies to customers on ${page.name}`}
            checked={page.assistant_enabled}
            onCheckedChange={toggle}
            disabled={pending}
          />
        </CardContent>
      </Card>

      <Card size="sm">
        <CardContent>
          <Link
            href={`/pages/${page.id}/settings/delivery`}
            className="flex items-center justify-between gap-4"
          >
            <span className="flex flex-col">
              <span className="font-medium">Delivery charges</span>
              <span className="text-sm text-muted-foreground">
                What each zone costs and how long it takes.
              </span>
            </span>
            <ChevronRightIcon className="size-4 text-muted-foreground" />
          </Link>
        </CardContent>
      </Card>
    </div>
  )
}
