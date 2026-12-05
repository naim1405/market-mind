"use client"

import { TruckIcon } from "lucide-react"
import { useState } from "react"

import { ListError } from "@/components/list-states"
import { Button } from "@/components/ui/button"
import { Field, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { Spinner } from "@/components/ui/spinner"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { taka } from "@/lib/money"
import { type Order, orderNumber } from "@/lib/orders"

type BookResponse = components["schemas"]["BookResponse"]

// a button that opens the booking side panel for the given confirmed orders;
// onBooked runs when the panel closes, so a reload can't unmount the results mid-read
export function BookWithCourier({
  pageId,
  orders,
  onBooked,
  size,
}: {
  pageId: string
  orders: Order[]
  onBooked: (result: BookResponse) => void
  size?: "sm" | "default"
}) {
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<BookResponse | null>(null)
  // what was sent, so results still show names after the list reloads
  const [sent, setSent] = useState<Order[]>([])

  const cod = orders.reduce((sum, o) => sum + Number(o.total_amount), 0)
  const plural = (n: number) => `${n} parcel${n === 1 ? "" : "s"}`

  async function book() {
    setPending(true)
    setError(null)
    const { data, error } = await api.POST(
      "/api/v1/pages/{page_id}/orders/book",
      {
        params: { path: { page_id: pageId } },
        body: { order_ids: orders.map((o) => o.id), note: note || null },
      }
    )
    setPending(false)
    if (!data) return setError(errorMessage(error) ?? "Couldn't book")
    setSent(orders)
    setResult(data)
  }

  const nameOf = (id: string) => {
    const o = sent.find((o) => o.id === id)
    return `#${orderNumber(id)}${o ? ` · ${o.customer_name}` : ""}`
  }

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (next) {
          setResult(null)
          setError(null)
        } else if (result) onBooked(result)
      }}
    >
      <Button
        size={size}
        onClick={() => setOpen(true)}
        disabled={orders.length === 0}
      >
        <TruckIcon data-icon="inline-start" />
        Book with courier
      </Button>
      <SheetContent>
        <SheetHeader>
          <SheetTitle>
            {result ? "Booking results" : `Book ${plural(orders.length)}`}
          </SheetTitle>
          <SheetDescription>
            {result
              ? `Sent to ${result.courier_name}. Booked orders move to "On the way".`
              : "Each order is booked on its own; one failing doesn't stop the rest."}
          </SheetDescription>
        </SheetHeader>

        <div className="flex flex-col gap-4 overflow-y-auto px-8">
          {result ? (
            <ul className="flex flex-col gap-2" aria-live="polite">
              {result.results.map((r) => (
                <li
                  key={r.order_id}
                  className="flex flex-wrap justify-between gap-x-3 rounded-md border p-2"
                >
                  <span className={r.ok ? "" : "font-medium"}>
                    {nameOf(r.order_id)}
                  </span>
                  <span
                    className={
                      r.ok ? "text-muted-foreground" : "text-destructive"
                    }
                  >
                    {r.ok
                      ? `Booked · ${r.tracking_id}${r.charge ? ` · charge ${taka(r.charge)}` : ""}`
                      : `Failed: ${r.error}`}
                  </span>
                </li>
              ))}
              {result.booked < result.results.length && (
                <p className="text-muted-foreground">
                  Failed orders stay selected so you can fix them and try again.
                </p>
              )}
            </ul>
          ) : (
            <>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Cash to collect</span>
                <strong>{taka(cod)}</strong>
              </div>
              <Field>
                <FieldLabel htmlFor="rider-note">
                  Note for the rider (all parcels)
                </FieldLabel>
                <Input
                  id="rider-note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Call before delivery"
                  maxLength={300}
                />
              </Field>
              {error && <ListError message={error} />}
            </>
          )}
        </div>

        <SheetFooter>
          {result ? (
            <Button
              variant="outline"
              onClick={() => {
                setOpen(false)
                onBooked(result)
              }}
            >
              Done
            </Button>
          ) : (
            <Button onClick={book} disabled={pending}>
              {pending && <Spinner data-icon="inline-start" />}
              Book {plural(orders.length)}
            </Button>
          )}
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}
