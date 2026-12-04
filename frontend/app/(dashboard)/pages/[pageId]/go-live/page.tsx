"use client"

import { CheckIcon, CircleIcon } from "lucide-react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"

import { ListError, ListLoading } from "@/components/list-states"
import { setAssistantEnabled } from "@/components/setup/assistant-switch"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { api } from "@/lib/api/client"
import { taka } from "@/lib/money"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

// a recap of what the assistant knows, then the one switch
export default function GoLivePage() {
  const { page, reloadPages } = useCurrentPage()
  const router = useRouter()
  const base = `/pages/${page.id}`
  const recap = useLoad(async () => {
    const path = { page_id: page.id }
    const [setup, products, delivery] = await Promise.all([
      api.GET("/api/v1/pages/{page_id}/setup", { params: { path } }),
      api.GET("/api/v1/pages/{page_id}/products/", {
        params: { path, query: { limit: 100 } },
      }),
      api.GET("/api/v1/pages/{page_id}/delivery/", { params: { path } }),
    ])
    const error = setup.error ?? products.error ?? delivery.error
    if (error || !setup.data || !products.data || !delivery.data)
      return { error }
    return {
      data: {
        setup: setup.data,
        products: products.data,
        delivery: delivery.data,
      },
    }
  }, [page.id])
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function goLive() {
    setPending(true)
    const failed = await setAssistantEnabled(page.id, true)
    setPending(false)
    if (failed) return setError(failed)
    reloadPages()
    router.push(base)
  }

  if (recap.error && !recap.data)
    return <ListError message={recap.error} onRetry={recap.reload} />
  if (!recap.data) return <ListLoading rows={4} />
  const { setup, products, delivery } = recap.data

  const items = [
    {
      label: "Products",
      done: setup.has_products,
      value: `${products.length === 100 ? "100+" : products.length} product${products.length === 1 ? "" : "s"}`,
      href: `${base}/products`,
    },
    {
      label: "Shop info and policies",
      done: setup.missing_knowledge.length === 0,
      value:
        setup.missing_knowledge.length === 0
          ? "All written"
          : `${setup.missing_knowledge.length} missing`,
      href: `${base}/knowledge`,
    },
    {
      label: "Delivery charges",
      done: setup.delivery_set,
      value: setup.delivery_set
        ? delivery.rates.map((r) => taka(r.charge)).join(" · ")
        : "Not set",
      href: `${base}/settings/delivery`,
    },
    {
      label: "Tested",
      done: setup.tested,
      value: setup.tested ? "Yes" : "Not yet (recommended)",
      href: `${base}/test`,
    },
  ]

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        <BackToSetup pageId={page.id} />
        <h1 className="text-2xl font-semibold">
          {page.assistant_enabled
            ? "Your assistant is live"
            : setup.ready
              ? "Ready to go live"
              : "Almost there"}
        </h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Your assistant knows</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {items.map((item) => (
            <div
              key={item.label}
              className="flex items-center justify-between gap-4 text-sm"
            >
              <span className="flex items-center gap-2">
                {item.done ? (
                  <CheckIcon className="size-4" aria-label="Done" />
                ) : (
                  <CircleIcon
                    className="size-4 text-muted-foreground"
                    aria-label="Not done"
                  />
                )}
                {item.label}
              </span>
              <Link
                href={item.href}
                className="text-muted-foreground hover:underline"
              >
                {item.value}
              </Link>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>When it can&apos;t help</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2 text-sm text-muted-foreground">
          <p>
            If the answer isn&apos;t in your shop info, or a customer wants
            something it can&apos;t do, the assistant tells them you&apos;ll get
            back to them. Reply from your Meta inbox as usual.
          </p>
          <p>
            It never sells below the lowest price you set, and never reveals it.
          </p>
        </CardContent>
      </Card>

      {error && <ListError message={error} />}

      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4">
          <span className="flex flex-col">
            <span className="font-medium">
              Assistant replies to new messages
            </span>
            <span className="text-sm text-muted-foreground">
              You can pause it any time in Settings.
            </span>
          </span>
          {page.assistant_enabled ? (
            <Button variant="outline" render={<Link href={base} />}>
              Go to overview
            </Button>
          ) : (
            <Button onClick={goLive} disabled={!setup.ready || pending}>
              {pending && <Spinner data-icon="inline-start" />}
              Turn on assistant
            </Button>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
