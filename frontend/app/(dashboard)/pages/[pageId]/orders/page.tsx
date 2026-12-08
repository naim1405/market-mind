"use client"

import { SearchIcon, ShoppingBagIcon } from "lucide-react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

import { ListEmpty, ListError, ListLoading } from "@/components/list-states"
import { BookWithCourier } from "@/components/orders/book-with-courier"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { taka } from "@/lib/money"
import {
  NEXT,
  type Order,
  type OrderStatus,
  STATUS_LABEL,
  TABS,
  ZONE_LABEL,
  orderNumber,
} from "@/lib/orders"
import { useCurrentPage } from "@/lib/page-context"

type BulkResult = components["schemas"]["BulkStatusResponse"]

const PAGE_SIZE = 50

export default function OrdersPage() {
  return (
    <Suspense fallback={<ListLoading />}>
      <Orders />
    </Suspense>
  )
}

function Orders() {
  const { page } = useCurrentPage()
  const router = useRouter()
  const params = useSearchParams()
  const tab = TABS.find((t) => t.id === params.get("tab")) ?? TABS[0]
  const base = `/pages/${page.id}/orders`
  const [draft, setDraft] = useState("")
  const [query, setQuery] = useState("")

  // search after a short pause in typing, not on every key
  useEffect(() => {
    const timer = setTimeout(() => setQuery(draft.trim()), 300)
    return () => clearTimeout(timer)
  }, [draft])

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-2xl font-semibold">Orders</h1>
        <div className="relative w-full sm:w-72">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label="Search orders"
            placeholder="Name, phone or order number"
            className="pl-8"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={100}
          />
        </div>
      </div>

      {/* a search looks through every status; the tabs are for working through the queue */}
      {query ? (
        <p className="text-sm text-muted-foreground">
          Results for &ldquo;{query}&rdquo; in all orders
        </p>
      ) : (
        <nav
          className="flex flex-wrap gap-1 border-b"
          aria-label="Order status"
        >
          {TABS.map((t) => (
            <Button
              key={t.id}
              variant="ghost"
              size="sm"
              aria-current={t.id === tab.id ? "page" : undefined}
              className={`rounded-b-none border-b-2 ${t.id === tab.id ? "border-primary" : "border-transparent text-muted-foreground"}`}
              onClick={() => router.replace(`${base}?tab=${t.id}`)}
            >
              {t.label}
            </Button>
          ))}
        </nav>
      )}

      <OrderList
        key={query ? `q:${query}` : tab.id}
        pageId={page.id}
        statuses={query ? undefined : tab.statuses}
        query={query || undefined}
        canSync={!query && tab.id === "on-the-way"}
        emptyTitle={query ? "No orders match" : `Nothing in "${tab.label}"`}
        emptyHint={
          !query && tab.id === "to-book"
            ? "New orders from the assistant show up here, ready to book with your courier."
            : undefined
        }
      />
    </div>
  )
}

// one list: its own paging, selection and bulk actions; remounted when the tab or search changes
function OrderList({
  pageId,
  statuses,
  query,
  canSync,
  emptyTitle,
  emptyHint,
}: {
  pageId: string
  statuses?: OrderStatus[]
  query?: string
  canSync?: boolean
  emptyTitle: string
  emptyHint?: string
}) {
  const base = `/pages/${pageId}/orders`
  const [orders, setOrders] = useState<Order[] | null>(null)
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [bulk, setBulk] = useState<{
    pending?: OrderStatus
    result?: BulkResult
    error?: string
  }>({})
  const [sync, setSync] = useState<{
    pending?: boolean
    message?: string
    error?: string
  }>({})

  async function syncCourier() {
    setSync({ pending: true })
    const { data, error } = await api.POST(
      "/api/v1/pages/{page_id}/orders/sync-courier",
      { params: { path: { page_id: pageId } } }
    )
    if (!data)
      return setSync({
        error: errorMessage(error) ?? "Couldn't reach the courier",
      })
    setSync({
      message:
        data.updated === 0
          ? `Checked ${data.checked} parcels. No changes yet.`
          : `Checked ${data.checked} parcels. ${data.updated} moved on.`,
    })
    setAttempt((n) => n + 1)
  }

  const fetchPage = (offset: number) =>
    api.GET("/api/v1/pages/{page_id}/orders/", {
      params: {
        path: { page_id: pageId },
        query: { status: statuses, q: query, limit: PAGE_SIZE, offset },
      },
    })

  useEffect(() => {
    let live = true
    fetchPage(0).then(({ data, error }) => {
      if (!live) return
      if (!data) return setError(errorMessage(error))
      setOrders(data)
      setHasMore(data.length === PAGE_SIZE)
    })
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the list remounts when its inputs change
  }, [attempt])

  async function loadMore() {
    if (!orders) return
    setLoading(true)
    const { data, error } = await fetchPage(orders.length)
    setLoading(false)
    if (!data) return setError(errorMessage(error))
    setOrders([...orders, ...data])
    setHasMore(data.length === PAGE_SIZE)
  }

  const chosen = (orders ?? []).filter((o) => selected.has(o.id))
  const toBook = chosen.filter((o) => o.status === "confirmed")
  // moves at least one selected order can make; booking goes through the courier panel
  const actions = [
    ...new Map(
      chosen
        .flatMap((o) => NEXT[o.status])
        .filter((n) => n.to !== "booked")
        .map((n) => [n.to, n])
    ).values(),
  ]

  async function applyBulk(to: OrderStatus) {
    const verb = STATUS_LABEL[to].toLowerCase()
    if (
      to === "cancelled" &&
      !confirm(
        `Cancel ${chosen.length} orders? Their items go back into stock.`
      )
    )
      return
    setBulk({ pending: to })
    const { data, error } = await api.POST(
      "/api/v1/pages/{page_id}/orders/bulk-status",
      {
        params: { path: { page_id: pageId } },
        body: { order_ids: chosen.map((o) => o.id), status: to },
      }
    )
    if (!data)
      return setBulk({
        error: errorMessage(error) ?? `Couldn't mark as ${verb}`,
      })
    setBulk({ result: data })
    // keep the ones that failed selected so the owner can see and retry them
    setSelected(
      new Set(data.results.filter((r) => !r.ok).map((r) => r.order_id))
    )
    setAttempt((n) => n + 1)
  }

  const toggle = (id: string, on: boolean) =>
    setSelected((s) => {
      const next = new Set(s)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })

  if (error && !orders)
    return (
      <ListError
        message={error}
        onRetry={() => {
          setError(null)
          setAttempt((n) => n + 1)
        }}
      />
    )
  if (!orders) return <ListLoading />

  const failed = bulk.result?.results.filter((r) => !r.ok) ?? []
  const numberOf = (id: string) => `#${orderNumber(id)}`

  return (
    <div className="flex flex-col gap-3">
      {canSync && (
        <div className="flex flex-wrap items-center gap-3">
          <Button
            size="sm"
            variant="outline"
            onClick={syncCourier}
            disabled={sync.pending}
          >
            {sync.pending && <Spinner data-icon="inline-start" />}
            Check courier status
          </Button>
          {sync.message && (
            <span className="text-sm text-muted-foreground" role="status">
              {sync.message}
            </span>
          )}
        </div>
      )}
      {sync.error && <ListError message={sync.error} />}
      {bulk.result && (
        <div className="rounded-md bg-muted p-3 text-sm" role="status">
          <p>
            {bulk.result.updated} order{bulk.result.updated === 1 ? "" : "s"}{" "}
            updated.
            {failed.length > 0 && ` ${failed.length} couldn't be changed:`}
          </p>
          {failed.length > 0 && (
            <ul className="mt-1 list-disc pl-5 text-muted-foreground">
              {failed.map((r) => (
                <li key={r.order_id}>
                  {numberOf(r.order_id)}: {r.error}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {bulk.error && <ListError message={bulk.error} />}

      {orders.length === 0 ? (
        <ListEmpty
          icon={ShoppingBagIcon}
          title={emptyTitle}
          description={emptyHint}
        />
      ) : (
        <>
          {chosen.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-md border p-2 text-sm">
              <span className="px-1 font-medium">{chosen.length} selected</span>
              {toBook.length > 0 && (
                <BookWithCourier
                  pageId={pageId}
                  orders={toBook}
                  size="sm"
                  onBooked={(data) => {
                    // keep the ones that failed selected so the owner can fix and retry them
                    setSelected(
                      new Set(
                        data.results.filter((r) => !r.ok).map((r) => r.order_id)
                      )
                    )
                    setAttempt((n) => n + 1)
                  }}
                />
              )}
              {actions.length === 0 && toBook.length === 0 ? (
                <span className="text-muted-foreground">
                  Nothing to do in bulk for these orders.
                </span>
              ) : (
                actions.map((a) => (
                  <Button
                    key={a.to}
                    size="sm"
                    variant={a.danger ? "outline" : "default"}
                    onClick={() => applyBulk(a.to)}
                    disabled={!!bulk.pending}
                  >
                    {bulk.pending === a.to && (
                      <Spinner data-icon="inline-start" />
                    )}
                    {a.label}
                  </Button>
                ))
              )}
              <Button
                size="sm"
                variant="ghost"
                className="ml-auto"
                onClick={() => setSelected(new Set())}
              >
                Clear
              </Button>
            </div>
          )}

          <div className="overflow-x-auto rounded-md border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">
                    <Checkbox
                      aria-label="Select all orders shown"
                      checked={chosen.length === orders.length}
                      indeterminate={
                        chosen.length > 0 && chosen.length < orders.length
                      }
                      onCheckedChange={(on) =>
                        setSelected(new Set(on ? orders.map((o) => o.id) : []))
                      }
                    />
                  </TableHead>
                  <TableHead>Order</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead>Items</TableHead>
                  <TableHead className="text-right">Total (COD)</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {orders.map((o) => (
                  <TableRow
                    key={o.id}
                    data-state={selected.has(o.id) ? "selected" : undefined}
                  >
                    <TableCell>
                      <Checkbox
                        aria-label={`Select order ${numberOf(o.id)}`}
                        checked={selected.has(o.id)}
                        onCheckedChange={(on) => toggle(o.id, on)}
                      />
                    </TableCell>
                    <TableCell>
                      <Link
                        href={`${base}/${o.id}`}
                        className="flex flex-col font-medium hover:underline"
                      >
                        {numberOf(o.id)}
                        <span className="text-xs font-normal text-muted-foreground">
                          {new Date(o.created_at).toLocaleString("en-GB", {
                            day: "numeric",
                            month: "short",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </Link>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        {o.customer_name}
                        <span className="text-xs text-muted-foreground">
                          {o.customer_phone} · {ZONE_LABEL[o.delivery_zone]}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="max-w-64 truncate text-muted-foreground">
                      {o.items
                        .map((i) => `${i.quantity}× ${i.product_name}`)
                        .join(", ")}
                    </TableCell>
                    <TableCell className="text-right">
                      {taka(o.total_amount)}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">{STATUS_LABEL[o.status]}</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          {hasMore && (
            <Button
              variant="outline"
              className="self-center"
              onClick={loadMore}
              disabled={loading}
            >
              {loading && <Spinner data-icon="inline-start" />}
              Load more
            </Button>
          )}
        </>
      )}
    </div>
  )
}
