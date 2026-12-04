"use client"

import { RotateCcwIcon, SendIcon } from "lucide-react"
import Link from "next/link"
import { useEffect, useRef, useState } from "react"

import { ListError, ListLoading } from "@/components/list-states"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { taka } from "@/lib/money"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

type Step = components["schemas"]["TestChatStep"]
type Message = { role: "user" | "model"; content: string; steps?: Step[] }

// same window the backend accepts
const HISTORY_LIMIT = 20
const SUGGESTIONS = [
  "Return korte parbo?",
  "bKash e payment hobe?",
  "Order dite chai",
]

export default function TestAssistantPage() {
  const { page } = useCurrentPage()
  const setup = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/setup", {
        params: { path: { page_id: page.id } },
      }),
    [page.id]
  )

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        {!page.assistant_enabled && (
          <BackToSetup pageId={page.id} step="Step 5" />
        )}
        <h1 className="text-2xl font-semibold">Test your assistant</h1>
        <p className="text-sm text-muted-foreground">
          Chat like a customer. Nothing here reaches Messenger, and no real
          orders are created.
        </p>
      </div>
      {setup.error && !setup.data ? (
        <ListError message={setup.error} onRetry={setup.reload} />
      ) : !setup.data ? (
        <ListLoading rows={3} />
      ) : !setup.data.ready ? (
        <Card>
          <CardHeader>
            <CardTitle>Finish the required steps first</CardTitle>
            <CardDescription>
              The assistant needs products, shop info and delivery charges
              before it can answer.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              variant="outline"
              render={<Link href={`/pages/${page.id}`} />}
            >
              Back to setup
            </Button>
          </CardContent>
        </Card>
      ) : (
        <TestChat pageId={page.id} live={page.assistant_enabled} />
      )}
    </div>
  )
}

function TestChat({ pageId, live }: { pageId: string; live: boolean }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  // which reply the "why" panel explains; defaults to the latest
  const [selected, setSelected] = useState<number | null>(null)
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" })
  }, [messages, pending])

  async function send(text: string) {
    const content = text.trim()
    if (!content || pending) return
    const history: Message[] = [...messages, { role: "user", content }]
    setMessages(history)
    setDraft("")
    setError(null)
    setSelected(null)
    setPending(true)
    const { data, error } = await api.POST(
      "/api/v1/pages/{page_id}/test-chat",
      {
        params: { path: { page_id: pageId } },
        body: {
          messages: history
            .slice(-HISTORY_LIMIT)
            .map(({ role, content }) => ({ role, content })),
        },
      }
    )
    setPending(false)
    if (data)
      setMessages([
        ...history,
        { role: "model", content: data.reply, steps: data.steps },
      ])
    else setError(errorMessage(error))
  }

  const replies = messages
    .map((m, i) => (m.role === "model" ? i : -1))
    .filter((i) => i >= 0)
  const explained = selected ?? replies.at(-1) ?? null
  const steps = explained === null ? null : (messages[explained].steps ?? [])

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <Card className="gap-0 py-0">
        <div className="flex items-center justify-between border-b px-4 py-2">
          <span className="text-sm font-medium">Test chat</span>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setMessages([])
              setSelected(null)
              setError(null)
            }}
            disabled={pending || messages.length === 0}
          >
            <RotateCcwIcon data-icon="inline-start" />
            Start over
          </Button>
        </div>

        <div
          className="flex min-h-96 flex-col gap-3 overflow-y-auto bg-muted/40 p-4"
          aria-live="polite"
        >
          {messages.length === 0 && (
            <p className="m-auto max-w-xs text-center text-sm text-muted-foreground">
              Ask about a product, bargain, or place an order, the way your
              customers write.
            </p>
          )}
          {messages.map((m, i) =>
            m.role === "user" ? (
              <div
                key={i}
                className="ml-auto flex max-w-[80%] flex-col items-end gap-1"
              >
                <span className="text-xs text-muted-foreground">
                  You (as customer)
                </span>
                <p className="rounded-lg bg-primary px-3 py-2 text-sm whitespace-pre-wrap text-primary-foreground">
                  {m.content}
                </p>
              </div>
            ) : (
              <div
                key={i}
                className="flex max-w-[80%] flex-col items-start gap-1"
              >
                <span className="text-xs text-muted-foreground">Assistant</span>
                <button
                  type="button"
                  onClick={() => setSelected(i)}
                  aria-pressed={explained === i}
                  className={`rounded-lg border bg-background px-3 py-2 text-left text-sm whitespace-pre-wrap ${explained === i ? "ring-2 ring-ring" : ""}`}
                >
                  {m.content}
                </button>
              </div>
            )
          )}
          {pending && (
            <span className="flex items-center gap-2 text-sm text-muted-foreground">
              <Spinner /> Assistant is typing…
            </span>
          )}
          <div ref={bottom} />
        </div>

        <div className="flex flex-col gap-3 border-t p-4">
          {error && <ListError message={error} />}
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">Try:</span>
            {SUGGESTIONS.map((s) => (
              <Button
                key={s}
                variant="outline"
                size="sm"
                onClick={() => send(s)}
                disabled={pending}
              >
                {s}
              </Button>
            ))}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              send(draft)
            }}
          >
            <label htmlFor="t-msg" className="sr-only">
              Message
            </label>
            <Input
              id="t-msg"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Type like a customer…"
              maxLength={2000}
              autoComplete="off"
            />
            <Button type="submit" disabled={pending || !draft.trim()}>
              <SendIcon data-icon="inline-start" />
              Send
            </Button>
          </form>
        </div>
      </Card>

      <aside className="flex flex-col gap-4">
        <Card size="sm">
          <CardHeader>
            <CardTitle>Why it answered that</CardTitle>
            <CardDescription>
              {explained === null
                ? "Send a message to see what the assistant looked up."
                : "What it looked up for the highlighted reply. Click another reply to see its steps."}
            </CardDescription>
          </CardHeader>
          {steps && (
            <CardContent>
              {steps.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  It answered from the conversation alone, without looking
                  anything up.
                </p>
              ) : (
                <ol className="flex flex-col gap-3">
                  {steps.map((step, i) => (
                    <StepItem key={i} step={step} />
                  ))}
                </ol>
              )}
            </CardContent>
          )}
        </Card>
        <Card size="sm">
          <CardHeader>
            <CardTitle>Looks wrong?</CardTitle>
            <CardDescription>Fix the source, then ask again.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            <Button
              variant="outline"
              render={<Link href={`/pages/${pageId}/products`} />}
            >
              Edit products
            </Button>
            <Button
              variant="outline"
              render={<Link href={`/pages/${pageId}/knowledge`} />}
            >
              Edit shop info
            </Button>
          </CardContent>
        </Card>
        {!live && replies.length > 0 && (
          <Button render={<Link href={`/pages/${pageId}/go-live`} />}>
            Looks good, continue
          </Button>
        )}
      </aside>
    </div>
  )
}

// a plain-words line for each tool, with the raw call underneath for the curious
function StepItem({ step }: { step: Step }) {
  const args = step.args as Record<string, unknown>
  const result = step.result as Record<string, unknown> | unknown[] | null
  const failed =
    result && !Array.isArray(result) && typeof result.error === "string"
      ? result.error
      : null
  const count = Array.isArray(result) ? result.length : null

  const label: Record<string, string> = {
    search_page_products: `Searched your products for "${args.keyword ?? ""}"${count !== null ? `: ${count} found` : ""}`,
    get_product_details: "Looked up a product's details",
    evaluate_offer: `Checked an offer of ${args.offered_price !== undefined ? taka(String(args.offered_price)) : "a price"}`,
    quote_order: `Priced the order${result && !Array.isArray(result) && result.total ? `: ${taka(String(result.total))} total` : ""}`,
    confirm_order: "Placed the order (test only, not saved)",
    get_my_orders: "Looked up the customer's orders",
    search_knowledge_base: `Searched your shop info for "${args.query ?? ""}"${count !== null ? `: ${count} found` : ""}`,
  }

  return (
    <li className="flex flex-col gap-1 text-sm">
      <span className="font-medium">{label[step.tool] ?? step.tool}</span>
      {failed && <span className="text-destructive">Failed: {failed}</span>}
      <details className="text-muted-foreground">
        <summary className="cursor-pointer text-xs">Details</summary>
        <pre className="mt-1 max-h-60 overflow-auto rounded bg-muted p-2 text-xs whitespace-pre-wrap">
          {JSON.stringify({ input: step.args, result: step.result }, null, 2)}
        </pre>
      </details>
    </li>
  )
}
