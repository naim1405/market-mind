"use client"

import {
  ArrowLeftIcon,
  CheckIcon,
  CopyIcon,
  MessagesSquareIcon,
} from "lucide-react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { useState } from "react"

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
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { api, errorMessage } from "@/lib/api/client"
import { taka } from "@/lib/money"
import {
  NEXT,
  type Order,
  type OrderStatus,
  PROGRESS,
  STATUS_LABEL,
  ZONE_LABEL,
  orderNumber,
} from "@/lib/orders"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

export default function OrderDetailPage() {
  const { page } = useCurrentPage()
  const { orderId } = useParams<{ orderId: string }>()
  const order = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/orders/{order_id}", {
        params: { path: { page_id: page.id, order_id: orderId } },
      }),
    [page.id, orderId]
  )

  return (
    <div className="flex flex-col gap-6">
      <Link
        href={`/pages/${page.id}/orders`}
        className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeftIcon className="size-4" />
        Orders
      </Link>
      {order.error && !order.data ? (
        <ListError message={order.error} onRetry={order.reload} />
      ) : !order.data ? (
        <ListLoading rows={4} />
      ) : (
        <OrderDetail
          key={order.data.updated_at}
          pageId={page.id}
          order={order.data}
          onChange={order.reload}
        />
      )}
    </div>
  )
}

function OrderDetail({
  pageId,
  order,
  onChange,
}: {
  pageId: string
  order: Order
  onChange: () => void
}) {
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<OrderStatus | null>(null)
  const [booking, setBooking] = useState(false)
  const [courier, setCourier] = useState(order.courier_name ?? "")
  const [tracking, setTracking] = useState(order.tracking_id ?? "")
  const [copied, setCopied] = useState(false)
  const subtotal = order.items.reduce(
    (sum, i) => sum + Number(i.unit_price) * i.quantity,
    0
  )
  const ended = order.status === "returned" || order.status === "cancelled"

  async function move(
    to: OrderStatus,
    extra: { courier_name?: string; tracking_id?: string } = {}
  ) {
    if (
      to === "cancelled" &&
      !confirm("Cancel this order? Its items go back into stock.")
    )
      return
    setPending(to)
    setError(null)
    const { error } = await api.PATCH(
      "/api/v1/pages/{page_id}/orders/{order_id}",
      {
        params: { path: { page_id: pageId, order_id: order.id } },
        body: { status: to, ...extra },
      }
    )
    setPending(null)
    if (error) setError(errorMessage(error))
    else onChange()
  }

  // what a courier's booking form asks for, in one paste
  async function copyForCourier() {
    await navigator.clipboard.writeText(
      [
        order.customer_name,
        order.customer_phone,
        order.customer_address,
        `COD: ${Number(order.total_amount)}`,
        order.note && `Note: ${order.note}`,
      ]
        .filter(Boolean)
        .join("\n")
    )
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold">
              Order #{orderNumber(order.id)}
            </h1>
            <Badge variant="outline">{STATUS_LABEL[order.status]}</Badge>
          </div>
          <span className="text-sm text-muted-foreground">
            Placed {new Date(order.created_at).toLocaleString("en-GB")}
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {NEXT[order.status].map((n) =>
            n.to === "booked" ? (
              <Button
                key={n.to}
                onClick={() => setBooking(true)}
                disabled={!!pending || booking}
              >
                {n.label}
              </Button>
            ) : (
              <Button
                key={n.to}
                variant={n.danger ? "outline" : "default"}
                onClick={() => move(n.to)}
                disabled={!!pending}
              >
                {pending === n.to && <Spinner data-icon="inline-start" />}
                {n.label}
              </Button>
            )
          )}
        </div>
      </div>

      {error && <ListError message={error} />}

      {ended ? (
        <p className="rounded-md bg-muted p-3 text-sm">
          This order was {order.status}. Its items went back into stock.
        </p>
      ) : (
        <ol className="grid grid-cols-4 gap-2" aria-label="Order progress">
          {PROGRESS.map((s, i) => {
            const reached = PROGRESS.indexOf(order.status) >= i
            return (
              <li key={s} className="flex flex-col gap-2">
                <span
                  className={`h-1 rounded-full ${reached ? "bg-primary" : "bg-muted"}`}
                />
                <span
                  className={`text-xs ${reached ? "" : "text-muted-foreground"}`}
                >
                  {STATUS_LABEL[s]}
                </span>
              </li>
            )
          })}
        </ol>
      )}

      {booking && (
        <Card>
          <CardHeader>
            <CardTitle>Booked with a courier</CardTitle>
            <CardDescription>
              Book the parcel in your courier&apos;s app, then paste the
              tracking id.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                move("booked", {
                  courier_name: courier || undefined,
                  tracking_id: tracking,
                })
              }}
            >
              <FieldGroup>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor="courier">Courier</FieldLabel>
                    <Input
                      id="courier"
                      value={courier}
                      onChange={(e) => setCourier(e.target.value)}
                      placeholder="Steadfast"
                      maxLength={100}
                    />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="tracking">Tracking id</FieldLabel>
                    <Input
                      id="tracking"
                      value={tracking}
                      onChange={(e) => setTracking(e.target.value)}
                      maxLength={100}
                      required
                    />
                  </Field>
                </div>
                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => setBooking(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={pending === "booked"}>
                    {pending === "booked" && (
                      <Spinner data-icon="inline-start" />
                    )}
                    Save
                  </Button>
                </div>
              </FieldGroup>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <Card>
          <CardHeader>
            <CardTitle>Items</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2 text-sm">
            {order.items.map((i) => (
              <div key={i.id} className="flex justify-between gap-4">
                <span>
                  {i.quantity}× {i.product_name}{" "}
                  <span className="text-muted-foreground">
                    at {taka(i.unit_price)}
                  </span>
                </span>
                <span>{taka(Number(i.unit_price) * i.quantity)}</span>
              </div>
            ))}
            <div className="flex justify-between gap-4 border-t pt-2 text-muted-foreground">
              <span>Subtotal</span>
              <span>{taka(subtotal)}</span>
            </div>
            <div className="flex justify-between gap-4 text-muted-foreground">
              <span>Delivery ({ZONE_LABEL[order.delivery_zone]})</span>
              <span>
                {Number(order.delivery_charge) === 0
                  ? "Free"
                  : taka(order.delivery_charge)}
              </span>
            </div>
            <div className="flex justify-between gap-4 font-medium">
              <span>Total, cash on delivery</span>
              <span>{taka(order.total_amount)}</span>
            </div>
          </CardContent>
        </Card>

        <div className="flex flex-col gap-4">
          <Card size="sm">
            <CardHeader>
              <CardTitle>Deliver to</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-1 text-sm">
              <span className="font-medium">{order.customer_name}</span>
              <a
                href={`tel:${order.customer_phone}`}
                className="w-fit hover:underline"
              >
                {order.customer_phone}
              </a>
              <span className="whitespace-pre-wrap text-muted-foreground">
                {order.customer_address}
              </span>
              {order.note && (
                <span className="text-muted-foreground">
                  Note: {order.note}
                </span>
              )}
              <Button
                variant="outline"
                size="sm"
                className="mt-2"
                onClick={copyForCourier}
              >
                {copied ? (
                  <CheckIcon data-icon="inline-start" />
                ) : (
                  <CopyIcon data-icon="inline-start" />
                )}
                {copied ? "Copied" : "Copy for courier"}
              </Button>
            </CardContent>
          </Card>
          {(order.courier_name || order.tracking_id) && (
            <Card size="sm">
              <CardHeader>
                <CardTitle>Courier</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-1 text-sm">
                {order.courier_name && <span>{order.courier_name}</span>}
                {order.tracking_id && (
                  <span className="text-muted-foreground">
                    Tracking: {order.tracking_id}
                  </span>
                )}
              </CardContent>
            </Card>
          )}
          <Card size="sm">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MessagesSquareIcon className="size-4" /> Conversation
              </CardTitle>
              <CardDescription>
                Coming soon: the chat that led to this order. Until then, find
                it in your Meta inbox under {order.customer_name}.
              </CardDescription>
            </CardHeader>
          </Card>
        </div>
      </div>
    </>
  )
}
