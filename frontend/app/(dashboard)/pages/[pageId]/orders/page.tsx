"use client"

import { ShoppingBagIcon } from "lucide-react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense } from "react"

import { ListEmpty, ListError, ListLoading } from "@/components/list-states"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { api } from "@/lib/api/client"
import { taka } from "@/lib/money"
import { STATUS_LABEL, TABS, ZONE_LABEL, orderNumber } from "@/lib/orders"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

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
  const tabId = useSearchParams().get("tab")
  const tab = TABS.find((t) => t.id === tabId) ?? TABS[0]
  const base = `/pages/${page.id}/orders`

  // the api filters by one status, so a tab with two asks twice and merges
  const orders = useLoad(async () => {
    const results = await Promise.all(
      tab.statuses.map((status) =>
        api.GET("/api/v1/pages/{page_id}/orders/", {
          params: { path: { page_id: page.id }, query: { status, limit: 100 } },
        })
      )
    )
    const failed = results.find((r) => r.error)
    if (failed) return { error: failed.error }
    const data = results
      .flatMap((r) => r.data ?? [])
      .sort((a, b) => b.created_at.localeCompare(a.created_at))
    return { data }
  }, [page.id, tab.id])

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">Orders</h1>
        <p className="text-sm text-muted-foreground">
          Search, bulk booking and courier integration are coming; for now book
          each parcel and mark it here.
        </p>
      </div>

      <nav className="flex flex-wrap gap-1 border-b" aria-label="Order status">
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

      {orders.error && !orders.data ? (
        <ListError message={orders.error} onRetry={orders.reload} />
      ) : !orders.data ? (
        <ListLoading />
      ) : orders.data.length === 0 ? (
        <ListEmpty
          icon={ShoppingBagIcon}
          title={`Nothing in "${tab.label}"`}
          description={
            tab.id === "to-book"
              ? "New orders from the assistant show up here, ready to book with your courier."
              : undefined
          }
        />
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Order</TableHead>
                <TableHead>Customer</TableHead>
                <TableHead>Items</TableHead>
                <TableHead className="text-right">Total (COD)</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {orders.data.map((o) => (
                <TableRow key={o.id}>
                  <TableCell>
                    <Link
                      href={`${base}/${o.id}`}
                      className="flex flex-col font-medium hover:underline"
                    >
                      #{orderNumber(o.id)}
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
      )}
    </div>
  )
}
