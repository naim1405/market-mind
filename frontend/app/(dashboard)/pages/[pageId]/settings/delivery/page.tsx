"use client"

import { useState } from "react"

import { ListError, ListLoading } from "@/components/list-states"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

type Settings = components["schemas"]["DeliverySettingsResponse"]
type Zone = components["schemas"]["DeliveryZone"]

const ZONES: {
  zone: Zone
  name: string
  hint: string
  suggest: [string, string, string]
}[] = [
  {
    zone: "inside_dhaka",
    name: "Inside Dhaka",
    hint: "Dhaka city corporation areas",
    suggest: ["60", "1", "2"],
  },
  {
    zone: "sub_dhaka",
    name: "Sub Dhaka",
    hint: "Savar, Gazipur, Narayanganj, Keraniganj",
    suggest: ["100", "2", "3"],
  },
  {
    zone: "outside_dhaka",
    name: "Outside Dhaka",
    hint: "Everywhere else in Bangladesh",
    suggest: ["120", "3", "5"],
  },
]

export default function DeliveryPage() {
  const { page } = useCurrentPage()
  const settings = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/delivery/", {
        params: { path: { page_id: page.id } },
      }),
    [page.id]
  )

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        {!page.assistant_enabled && (
          <BackToSetup pageId={page.id} step="Step 4" />
        )}
        <h1 className="text-2xl font-semibold">Delivery charges</h1>
        <p className="text-sm text-muted-foreground">
          The assistant adds this to every order total, based on where the
          customer lives.
        </p>
      </div>
      {settings.error && !settings.data ? (
        <ListError message={settings.error} onRetry={settings.reload} />
      ) : !settings.data ? (
        <ListLoading rows={3} />
      ) : (
        <DeliveryForm pageId={page.id} saved={settings.data} />
      )}
    </div>
  )
}

function DeliveryForm({ pageId, saved }: { pageId: string; saved: Settings }) {
  const { page, reloadPages } = useCurrentPage()
  // a new page starts empty; the suggestions are placeholders, not values, so the
  // owner sets their own charges on purpose
  const [rates, setRates] = useState(
    ZONES.map(({ zone }) => {
      const r = saved.rates.find((r) => r.zone === zone)
      return {
        zone,
        charge: r?.charge ?? "",
        min_days: r ? String(r.min_days) : "",
        max_days: r ? String(r.max_days) : "",
      }
    })
  )
  const [freeOn, setFreeOn] = useState(saved.free_delivery_min_total !== null)
  const [freeFrom, setFreeFrom] = useState(saved.free_delivery_min_total ?? "")
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<"idle" | "saving" | "saved">("idle")

  const setRate = (
    i: number,
    field: "charge" | "min_days" | "max_days",
    value: string
  ) => {
    setStatus("idle")
    setRates((rs) => rs.map((r, j) => (j === i ? { ...r, [field]: value } : r)))
  }

  async function save(e: React.FormEvent) {
    e.preventDefault()
    setStatus("saving")
    setError(null)
    const { error } = await api.PUT("/api/v1/pages/{page_id}/delivery/", {
      params: { path: { page_id: pageId } },
      body: {
        rates: rates.map((r) => ({
          zone: r.zone,
          charge: r.charge,
          min_days: Number(r.min_days),
          max_days: Number(r.max_days),
        })),
        free_delivery_min_total: freeOn && freeFrom ? freeFrom : null,
      },
    })
    if (error) {
      setStatus("idle")
      return setError(errorMessage(error))
    }
    setStatus("saved")
    if (!page.assistant_enabled) reloadPages() // the checklist may now be complete
  }

  // preview: a ৳1,500 order outside Dhaka
  const sample = 1500
  const outside = rates[2]
  const free = freeOn && Number(freeFrom) > 0 && sample >= Number(freeFrom)
  const charge = free ? 0 : Number(outside.charge)

  return (
    <form onSubmit={save} className="flex flex-col gap-4">
      {error && <ListError message={error} />}
      <Card className="py-0">
        <div className="overflow-x-auto">
          <Table className="min-w-[36rem]">
            <TableHeader>
              <TableRow>
                <TableHead>Zone</TableHead>
                <TableHead className="w-36">Charge (৳)</TableHead>
                <TableHead className="w-56">
                  Usually arrives in (days)
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {ZONES.map((z, i) => (
                <TableRow key={z.zone}>
                  <TableCell>
                    <div className="flex flex-col">
                      <span className="font-medium">{z.name}</span>
                      <span className="text-xs whitespace-normal text-muted-foreground">
                        {z.hint}
                      </span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <Input
                      aria-label={`Charge for ${z.name}`}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      step="0.01"
                      placeholder={z.suggest[0]}
                      value={rates[i].charge}
                      onChange={(e) => setRate(i, "charge", e.target.value)}
                      required
                    />
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Input
                        aria-label={`Fastest delivery for ${z.name}, in days`}
                        type="number"
                        inputMode="numeric"
                        min={0}
                        max={60}
                        placeholder={z.suggest[1]}
                        value={rates[i].min_days}
                        onChange={(e) => setRate(i, "min_days", e.target.value)}
                        required
                      />
                      <span aria-hidden>–</span>
                      <Input
                        aria-label={`Slowest delivery for ${z.name}, in days`}
                        type="number"
                        inputMode="numeric"
                        min={Number(rates[i].min_days) || 0}
                        max={60}
                        placeholder={z.suggest[2]}
                        value={rates[i].max_days}
                        onChange={(e) => setRate(i, "max_days", e.target.value)}
                        required
                      />
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 border-t py-4">
          <div className="flex flex-wrap items-center gap-2">
            <Checkbox
              id="free"
              aria-label="Free delivery on large orders"
              checked={freeOn}
              onCheckedChange={(checked) => {
                setFreeOn(checked)
                setStatus("idle")
              }}
            />
            <Label htmlFor="free">Free delivery on orders of</Label>
            <Input
              aria-label="Free delivery from this order total, in taka"
              className="w-28"
              type="number"
              inputMode="decimal"
              min={1}
              step="0.01"
              placeholder="3000"
              value={freeFrom}
              onChange={(e) => {
                setFreeFrom(e.target.value)
                setStatus("idle")
              }}
              disabled={!freeOn}
              required={freeOn}
            />
            <span className="text-sm">or more</span>
          </div>
          <div className="flex items-center gap-3">
            {status === "saved" && (
              <span className="text-sm text-muted-foreground" role="status">
                Saved
              </span>
            )}
            <Button type="submit" disabled={status === "saving"}>
              {status === "saving" && <Spinner data-icon="inline-start" />}
              Save
            </Button>
          </div>
        </CardContent>
      </Card>

      {outside.charge !== "" && (
        <p className="rounded-md bg-muted p-3 text-sm" aria-live="polite">
          A customer in Sylhet orders a {taka(sample)} panjabi → the assistant
          quotes{" "}
          <strong>
            {taka(sample)} +{" "}
            {free ? "free delivery" : `${taka(charge)} delivery`} ={" "}
            {taka(sample + charge)}
          </strong>
          .
        </p>
      )}
    </form>
  )
}
