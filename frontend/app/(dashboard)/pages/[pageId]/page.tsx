"use client"

import { CheckCircle2Icon } from "lucide-react"
import Link from "next/link"

import { ListError, ListLoading } from "@/components/list-states"
import { SetupChecklist } from "@/components/setup/setup-checklist"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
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
import { STATUS_LABEL, ZONE_LABEL, orderNumber } from "@/lib/orders"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

// shops are in Bangladesh; the backend counts "today" in the same zone
const TZ = "Asia/Dhaka"

const when = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    timeZone: TZ,
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  })

type Todo = {
  kind: string
  title: string
  body: string
  cta: string
  href: string
}

// until the page is live the overview is the setup checklist
export default function OverviewPage() {
  const { page } = useCurrentPage()
  if (!page.assistant_enabled) return <SetupChecklist />
  return <Overview />
}

function Overview() {
  const { page } = useCurrentPage()
  const base = `/pages/${page.id}`
  const path = { page_id: page.id }
  const overview = useLoad(
    () => api.GET("/api/v1/pages/{page_id}/overview", { params: { path } }),
    [page.id]
  )
  const orders = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/orders/", {
        params: { path, query: { limit: 5 } },
      }),
    [page.id]
  )

  const o = overview.data
  const todo: Todo[] = []
  if (o?.unbooked_count)
    todo.push({
      kind: "Orders",
      title: `${o.unbooked_count} confirmed ${o.unbooked_count === 1 ? "order" : "orders"} not booked with a courier`,
      body: `Oldest from ${when(o.unbooked_oldest_at!)}`,
      cta: "Book",
      href: `${base}/orders?tab=to-book`,
    })
  for (const p of o?.low_stock ?? [])
    todo.push({
      kind: "Stock",
      title:
        p.stock_qty === 0
          ? `${p.name} is out of stock`
          : `${p.name} has ${p.stock_qty} left`,
      body:
        p.stock_qty === 0
          ? "The assistant isn't selling it until you restock"
          : "The assistant will stop selling it at 0",
      cta: "Restock",
      href: `${base}/products/${p.id}`,
    })
  if (o && o.low_stock_count > o.low_stock.length)
    todo.push({
      kind: "Stock",
      title: `${o.low_stock_count - o.low_stock.length} more products running low`,
      body: `${o.low_stock_threshold} or fewer left`,
      cta: "See all",
      href: `${base}/products?filter=low`,
    })

  const kpis = o && [
    {
      label: "Orders today",
      value: String(o.orders_today),
      note: "Cancelled ones left out",
      href: `${base}/orders`,
    },
    {
      label: "Sales today",
      value: taka(o.sales_today),
      note: "Delivery included",
      href: `${base}/orders`,
    },
    {
      label: "Chats answered",
      value: String(o.chats_answered),
      note: "Customers the assistant replied to",
    },
  ]

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <span className="text-sm text-muted-foreground">
            {new Date().toLocaleDateString("en-GB", {
              timeZone: TZ,
              weekday: "long",
              day: "numeric",
              month: "long",
            })}
          </span>
          <h1 className="text-2xl font-semibold">Overview</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            render={<Link href={`${base}/products/new`} />}
          >
            Add product
          </Button>
          <Button render={<Link href={`${base}/orders?tab=to-book`} />}>
            Book today&apos;s orders
          </Button>
        </div>
      </div>

      {overview.error ? (
        <ListError message={overview.error} onRetry={overview.reload} />
      ) : !o ? (
        <ListLoading rows={4} />
      ) : (
        <>
          <Card size="sm">
            <CardHeader>
              <CardTitle>
                <h2>Needs you{todo.length > 0 && ` · ${todo.length}`}</h2>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {todo.length === 0 ? (
                <p className="flex items-center gap-2 text-sm text-muted-foreground">
                  <CheckCircle2Icon className="size-4" />
                  Nothing waiting on you. The assistant has it covered.
                </p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {todo.map((t) => (
                    <li
                      key={t.href + t.title}
                      className="flex items-center gap-3 rounded-lg border p-3"
                    >
                      <Badge variant="outline">{t.kind}</Badge>
                      <div className="flex min-w-0 flex-1 flex-col">
                        <span className="font-medium">{t.title}</span>
                        <span className="text-sm text-muted-foreground">
                          {t.body}
                        </span>
                      </div>
                      <Button variant="outline" render={<Link href={t.href} />}>
                        {t.cta}
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <section
            aria-label="Today in numbers"
            className="grid grid-cols-1 gap-3 sm:grid-cols-3"
          >
            {kpis!.map((k) => {
              const body = (
                <CardContent className="flex flex-col gap-1">
                  <span className="text-sm text-muted-foreground">
                    {k.label}
                  </span>
                  <span className="text-2xl font-semibold">{k.value}</span>
                  <span className="text-sm text-muted-foreground">
                    {k.note}
                  </span>
                </CardContent>
              )
              return k.href ? (
                <Link key={k.label} href={k.href} className="rounded-xl">
                  <Card size="sm" className="h-full hover:bg-muted/50">
                    {body}
                  </Card>
                </Link>
              ) : (
                <Card key={k.label} size="sm">
                  {body}
                </Card>
              )
            })}
          </section>
        </>
      )}

      <Card size="sm">
        <CardHeader className="flex items-center justify-between">
          <CardTitle>
            <h2>Latest orders</h2>
          </CardTitle>
          <Link
            href={`${base}/orders`}
            className="text-sm text-muted-foreground hover:underline"
          >
            All orders
          </Link>
        </CardHeader>
        <CardContent>
          {orders.error ? (
            <ListError message={orders.error} onRetry={orders.reload} />
          ) : !orders.data ? (
            <ListLoading rows={3} />
          ) : orders.data.length === 0 ? (
            <p className="text-sm text-muted-foreground">No orders yet.</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Order</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead>Zone</TableHead>
                  <TableHead className="text-right">Total</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {orders.data.map((order) => (
                  <TableRow key={order.id}>
                    <TableCell>
                      <Link
                        href={`${base}/orders/${order.id}`}
                        className="font-medium hover:underline"
                      >
                        #{orderNumber(order.id)}
                      </Link>
                    </TableCell>
                    <TableCell>{order.customer_name}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {ZONE_LABEL[order.delivery_zone]}
                    </TableCell>
                    <TableCell className="text-right">
                      {taka(order.total_amount)}
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary">
                        {STATUS_LABEL[order.status]}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
