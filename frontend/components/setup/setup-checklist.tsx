"use client"

import { CheckIcon } from "lucide-react"
import Link from "next/link"

import { ListError, ListLoading } from "@/components/list-states"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { api } from "@/lib/api/client"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

type Step = {
  title: string
  tag: "Done" | "Required" | "Recommended"
  body: string
  done: boolean
  cta: string
  href: string
  // why the button is off, e.g. testing before the required steps
  blocked?: string
}

// the overview until the assistant is live: what's left before going live
export function SetupChecklist() {
  const { page } = useCurrentPage()
  const base = `/pages/${page.id}`
  const setup = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/setup", {
        params: { path: { page_id: page.id } },
      }),
    [page.id]
  )

  if (setup.error && !setup.data)
    return <ListError message={setup.error} onRetry={setup.reload} />
  if (!setup.data) return <ListLoading rows={5} />
  const s = setup.data

  const required = (done: boolean) =>
    (done ? "Done" : "Required") as Step["tag"]
  const steps: Step[] = [
    {
      title: "Connect your Facebook page",
      tag: "Done",
      body: page.name,
      done: true,
      cta: "Manage",
      href: `${base}/settings`,
    },
    {
      title: "Add your products",
      tag: required(s.has_products),
      body: "Name, price, the lowest price you accept, and stock. Start with your best sellers.",
      done: s.has_products,
      cta: s.has_products ? "View" : "Add products",
      href: `${base}/products`,
    },
    {
      title: "Shop info and policies",
      tag: required(s.missing_knowledge.length === 0),
      body: "Shop info, delivery and returns: what customers ask most.",
      done: s.missing_knowledge.length === 0,
      cta: s.missing_knowledge.length === 0 ? "Edit" : "Write",
      href: `${base}/knowledge`,
    },
    {
      title: "Delivery charges",
      tag: required(s.delivery_set),
      body: "Inside Dhaka, sub Dhaka and outside Dhaka.",
      done: s.delivery_set,
      cta: s.delivery_set ? "Edit" : "Set charges",
      href: `${base}/settings/delivery`,
    },
    {
      title: "Test your assistant",
      tag: s.tested ? "Done" : "Recommended",
      body: "Chat with it like a customer before it talks to real ones.",
      done: s.tested,
      cta: "Try it",
      href: `${base}/test`,
      blocked: s.ready ? undefined : "Finish the required steps first",
    },
  ]
  const doneCount = steps.filter((step) => step.done).length
  const missing = [
    !s.has_products && "products",
    s.missing_knowledge.length > 0 && "shop info",
    !s.delivery_set && "delivery charges",
  ].filter(Boolean)

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">Set up your assistant</h1>
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
          <span>About 15 minutes. You can stop and come back any time.</span>
          <span>
            {doneCount} of {steps.length} done
          </span>
        </div>
        <Progress
          value={(doneCount / steps.length) * 100}
          aria-label="Setup progress"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <ol className="flex flex-col gap-3">
          {steps.map((step, i) => (
            <li key={step.title}>
              <Card size="sm">
                <CardContent className="flex items-center gap-4">
                  <span
                    aria-hidden
                    className={`flex size-8 shrink-0 items-center justify-center rounded-full border text-sm ${step.done ? "border-primary bg-primary text-primary-foreground" : ""}`}
                  >
                    {step.done ? <CheckIcon className="size-4" /> : i + 1}
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{step.title}</span>
                      <Badge variant={step.done ? "secondary" : "outline"}>
                        {step.tag}
                      </Badge>
                    </div>
                    <span className="text-sm text-muted-foreground">
                      {step.blocked ?? step.body}
                    </span>
                  </div>
                  {step.blocked ? (
                    <Button variant="outline" disabled>
                      {step.cta}
                    </Button>
                  ) : (
                    <Button
                      variant="outline"
                      render={<Link href={step.href} />}
                    >
                      {step.cta}
                    </Button>
                  )}
                </CardContent>
              </Card>
            </li>
          ))}
        </ol>

        <aside className="flex flex-col gap-4">
          <Card size="sm">
            <CardHeader>
              <CardTitle>Go live</CardTitle>
              <CardDescription>
                {s.ready
                  ? "Everything required is done. Turn the assistant on when you're ready."
                  : `Still needed: ${missing.join(", ")}.`}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {s.ready ? (
                <Button
                  className="w-full"
                  render={<Link href={`${base}/go-live`} />}
                >
                  Go live
                </Button>
              ) : (
                <Button className="w-full" disabled>
                  Go live
                </Button>
              )}
            </CardContent>
          </Card>
          <Card size="sm">
            <CardHeader>
              <CardTitle>While you set up</CardTitle>
              <CardDescription>
                The assistant stays off. New messages wait in your Meta inbox as
                usual, so customers aren&apos;t affected.
              </CardDescription>
            </CardHeader>
          </Card>
        </aside>
      </div>
    </div>
  )
}
