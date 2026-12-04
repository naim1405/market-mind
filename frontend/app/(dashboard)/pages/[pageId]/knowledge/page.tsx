"use client"

import { CheckIcon, PlusIcon, SearchIcon } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { ListError, ListLoading } from "@/components/list-states"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

type Entry = components["schemas"]["KnowledgeEntryResponse"]
type KnowledgeType = components["schemas"]["KnowledgeType"]
type SearchResult = components["schemas"]["KnowledgeSearchResult"]

// the topics customers ask about, each one knowledge type; the backend allows one of each
// policy, and the setup checklist requires the first three
const TOPICS: {
  type: KnowledgeType
  title: string
  tag: "Required" | "Optional"
  body: string
  placeholder: string
}[] = [
  {
    type: "shop_info",
    title: "Shop info",
    tag: "Required",
    body: "Name, location, opening hours, contact number, payment methods.",
    placeholder:
      "We are an online shop in Mirpur, Dhaka. Open 10am to 10pm every day. Payment: cash on delivery, bKash or Nagad…",
  },
  {
    type: "shipping_policy",
    title: "Delivery policy",
    tag: "Required",
    body: "Areas you deliver to, how long it takes, cash on delivery.",
    placeholder:
      "We deliver all over Bangladesh. Inside Dhaka 1–2 days, outside Dhaka 3–5 days. Cash on delivery everywhere…",
  },
  {
    type: "return_policy",
    title: "Return policy",
    tag: "Required",
    body: "Exchanges, refunds, who pays delivery.",
    placeholder:
      "Exchange within 3 days if the size doesn't fit. Product must be unused with the tag…",
  },
  {
    type: "privacy_policy",
    title: "Privacy policy",
    tag: "Optional",
    body: "Only if you already have one.",
    placeholder:
      "We only use your phone number and address to deliver your order…",
  },
]

// FAQs and shop info are one short answer; policies can be long documents
const MAX_LENGTH: Record<KnowledgeType, number> = {
  faq: 2000,
  shop_info: 2000,
  return_policy: 20000,
  privacy_policy: 20000,
  shipping_policy: 20000,
}

type Editing = {
  type: KnowledgeType
  entry?: Entry
  title: string
  placeholder?: string
}

export default function KnowledgePage() {
  const { page } = useCurrentPage()
  const entries = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/knowledge/", {
        params: { path: { page_id: page.id }, query: { limit: 100 } },
      }),
    [page.id]
  )
  const [editing, setEditing] = useState<Editing | null>(null)

  // the first entry of a topic is the topic; anything else (FAQs, extra shop info) is a Q&A
  const topicEntry = new Map<KnowledgeType, Entry>()
  for (const e of entries.data ?? [])
    if (!topicEntry.has(e.type) && e.type !== "faq") topicEntry.set(e.type, e)
  const others = (entries.data ?? []).filter(
    (e) => topicEntry.get(e.type) !== e
  )
  const titles = new Map((entries.data ?? []).map((e) => [e.id, e.title]))

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        {!page.assistant_enabled && (
          <BackToSetup pageId={page.id} step="Step 3" />
        )}
        <h1 className="text-2xl font-semibold">Shop info and policies</h1>
        <p className="text-sm text-muted-foreground">
          The assistant answers from what you write here. If it isn&apos;t here,
          it tells the customer you&apos;ll get back to them instead of
          guessing.
        </p>
      </div>

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex flex-col gap-3">
          {entries.error && !entries.data ? (
            <ListError message={entries.error} onRetry={entries.reload} />
          ) : !entries.data ? (
            <ListLoading rows={4} />
          ) : (
            <>
              {TOPICS.map((t) => {
                const entry = topicEntry.get(t.type)
                return (
                  <Card size="sm" key={t.type}>
                    <CardContent className="flex items-center gap-4">
                      <span
                        aria-hidden
                        className={`flex size-8 shrink-0 items-center justify-center rounded-full border ${entry ? "border-primary bg-primary text-primary-foreground" : ""}`}
                      >
                        {entry && <CheckIcon className="size-4" />}
                      </span>
                      <div className="flex min-w-0 flex-1 flex-col gap-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium">{t.title}</span>
                          <Badge variant="outline">
                            {entry ? "Done" : t.tag}
                          </Badge>
                        </div>
                        <span className="line-clamp-2 text-sm text-muted-foreground">
                          {entry ? entry.content : t.body}
                        </span>
                      </div>
                      <Button
                        variant="outline"
                        onClick={() =>
                          setEditing({
                            type: t.type,
                            entry,
                            title: entry?.title ?? t.title,
                            placeholder: t.placeholder,
                          })
                        }
                      >
                        {entry ? "Edit" : "Write"}
                      </Button>
                    </CardContent>
                  </Card>
                )
              })}

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-medium">Questions and answers</h2>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setEditing({ type: "faq", title: "" })}
                >
                  <PlusIcon data-icon="inline-start" />
                  Add a question
                </Button>
              </div>
              {others.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  Anything else customers often ask, like sizes, fabric care or
                  advance payment.
                </p>
              ) : (
                others.map((e) => (
                  <Card size="sm" key={e.id}>
                    <CardContent className="flex items-center gap-4">
                      <div className="flex min-w-0 flex-1 flex-col gap-1">
                        <span className="font-medium">{e.title}</span>
                        <span className="line-clamp-2 text-sm text-muted-foreground">
                          {e.content}
                        </span>
                      </div>
                      <Button
                        variant="outline"
                        onClick={() =>
                          setEditing({ type: e.type, entry: e, title: e.title })
                        }
                      >
                        Edit
                      </Button>
                    </CardContent>
                  </Card>
                ))
              )}
            </>
          )}

          {editing && (
            <EntryEditor
              key={editing.entry?.id ?? editing.type}
              pageId={page.id}
              editing={editing}
              onDone={() => {
                setEditing(null)
                entries.reload()
              }}
            />
          )}
        </div>

        <TryAQuestion pageId={page.id} titles={titles} />
      </div>
    </div>
  )
}

function EntryEditor({
  pageId,
  editing,
  onDone,
}: {
  pageId: string
  editing: Editing
  onDone: () => void
}) {
  const [title, setTitle] = useState(editing.title)
  const [content, setContent] = useState(editing.entry?.content ?? "")
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<"save" | "delete" | null>(null)
  const max = MAX_LENGTH[editing.type]
  const isFaq = editing.type === "faq"
  const ref = useRef<HTMLDivElement>(null)
  // the editor opens below the list; bring it into view
  useEffect(() => {
    ref.current?.scrollIntoView({ behavior: "smooth", block: "center" })
  }, [])

  async function save(e: React.FormEvent) {
    e.preventDefault()
    setPending("save")
    const { error } = editing.entry
      ? await api.PATCH("/api/v1/pages/{page_id}/knowledge/{entry_id}", {
          params: { path: { page_id: pageId, entry_id: editing.entry.id } },
          body: { title, content },
        })
      : await api.POST("/api/v1/pages/{page_id}/knowledge/", {
          params: { path: { page_id: pageId } },
          body: { type: editing.type, title, content },
        })
    setPending(null)
    if (error) setError(errorMessage(error))
    else onDone()
  }

  async function remove() {
    if (!editing.entry || !confirm(`Delete "${editing.entry.title}"?`)) return
    setPending("delete")
    const { error } = await api.DELETE(
      "/api/v1/pages/{page_id}/knowledge/{entry_id}",
      {
        params: { path: { page_id: pageId, entry_id: editing.entry.id } },
      }
    )
    setPending(null)
    if (error) setError(errorMessage(error))
    else onDone()
  }

  return (
    <Card ref={ref}>
      <CardHeader>
        <CardTitle>
          {editing.entry
            ? `Edit: ${editing.entry.title}`
            : isFaq
              ? "New question"
              : editing.title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={save}>
          <FieldGroup>
            {error && <ListError message={error} />}
            <Field>
              <FieldLabel htmlFor="k-title">
                {isFaq ? "Question" : "Title"}
              </FieldLabel>
              <Input
                id="k-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={isFaq ? "Do you have sizes above XXL?" : undefined}
                maxLength={200}
                required
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="k-body">
                {isFaq ? "Answer" : "What customers should know"}
              </FieldLabel>
              <Textarea
                id="k-body"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder={editing.placeholder}
                rows={isFaq ? 4 : 8}
                maxLength={max}
                required
              />
              <FieldDescription>
                {content.length.toLocaleString()} / {max.toLocaleString()}{" "}
                characters.
                {max > 2000 &&
                  " Long policies are fine; the assistant only reads the part it needs."}
              </FieldDescription>
            </Field>
            <div className="flex flex-wrap justify-end gap-2">
              {editing.entry && (
                <Button
                  type="button"
                  variant="destructive"
                  className="mr-auto"
                  onClick={remove}
                  disabled={!!pending}
                >
                  {pending === "delete" && <Spinner data-icon="inline-start" />}
                  Delete
                </Button>
              )}
              <Button
                type="button"
                variant="ghost"
                onClick={onDone}
                disabled={!!pending}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={!!pending}>
                {pending === "save" && <Spinner data-icon="inline-start" />}
                Save
              </Button>
            </div>
          </FieldGroup>
        </form>
      </CardContent>
    </Card>
  )
}

// shows what the assistant's knowledge search would find for a customer question
function TryAQuestion({
  pageId,
  titles,
}: {
  pageId: string
  titles: Map<string, string>
}) {
  const [question, setQuestion] = useState("")
  const [results, setResults] = useState<SearchResult[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function ask(e: React.FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(null)
    const { data, error } = await api.GET(
      "/api/v1/pages/{page_id}/knowledge/search",
      {
        params: { path: { page_id: pageId }, query: { q: question, limit: 3 } },
      }
    )
    setPending(false)
    if (data) setResults(data)
    else setError(errorMessage(error))
  }

  return (
    <Card className="lg:sticky lg:top-4">
      <CardHeader>
        <CardTitle>Try a question</CardTitle>
        <CardDescription>See what the assistant would find.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <form onSubmit={ask} className="flex gap-2">
          <label htmlFor="try" className="sr-only">
            Customer question
          </label>
          <Input
            id="try"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="delivery charge koto outside dhaka"
            maxLength={500}
            required
          />
          <Button
            type="submit"
            variant="outline"
            size="icon"
            aria-label="Ask"
            disabled={pending}
          >
            {pending ? <Spinner /> : <SearchIcon />}
          </Button>
        </form>
        {error && <ListError message={error} />}
        {results &&
          (results.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Nothing found. The assistant would tell the customer you&apos;ll
              get back to them.
            </p>
          ) : (
            <ul className="flex flex-col gap-2" aria-live="polite">
              {results.map((r, i) => (
                <li
                  key={r.chunk_id}
                  className="flex flex-col gap-1 rounded-md border p-3 text-sm"
                >
                  <span className="text-xs text-muted-foreground">
                    {i === 0 ? "Best match" : "Also found"}
                  </span>
                  <span className="font-medium">
                    {(r.entry_id && titles.get(r.entry_id)) ??
                      (r.product_id ? "A product" : "Shop info")}
                  </span>
                  <span className="line-clamp-3 text-muted-foreground">
                    {/* indexed chunks start with the entry's title; it's shown above */}
                    {r.content.replace(/^[^\n]*\n/, "")}
                  </span>
                </li>
              ))}
            </ul>
          ))}
        <p className="text-xs text-muted-foreground">
          Just saved something? It takes a few seconds before it can be found.
        </p>
      </CardContent>
    </Card>
  )
}
