"use client"

import { ImageOffIcon, PackageIcon, PlusIcon, UploadIcon } from "lucide-react"
import Link from "next/link"
import { useState } from "react"

import { ListEmpty, ListError, ListLoading } from "@/components/list-states"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { Button } from "@/components/ui/button"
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
import { taka } from "@/lib/money"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

// shortcut: first 100 products, no search or paging yet; the daily products screen adds them
export default function ProductsPage() {
  const { page } = useCurrentPage()
  const base = `/pages/${page.id}/products`
  // shortcut: no low-stock filter yet (the api has none); out of stock only
  const [outOnly, setOutOnly] = useState(false)
  const products = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/products/", {
        params: {
          path: { page_id: page.id },
          query: { limit: 100, ...(outOnly && { in_stock: false }) },
        },
      }),
    [page.id, outOnly]
  )

  const actions = (
    <div className="flex flex-wrap gap-2">
      <Button variant="outline" render={<Link href={`${base}/import`} />}>
        <UploadIcon data-icon="inline-start" />
        Import a spreadsheet
      </Button>
      <Button render={<Link href={`${base}/new`} />}>
        <PlusIcon data-icon="inline-start" />
        Add product
      </Button>
    </div>
  )

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        {!page.assistant_enabled && (
          <BackToSetup pageId={page.id} step="Step 2" />
        )}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold">Products</h1>
          {(outOnly || (products.data && products.data.length > 0)) && actions}
        </div>
      </div>

      <nav className="flex flex-wrap gap-1 border-b" aria-label="Stock filter">
        {[
          { out: false, label: "All" },
          { out: true, label: "Out of stock" },
        ].map((f) => (
          <Button
            key={f.label}
            variant="ghost"
            size="sm"
            aria-current={f.out === outOnly ? "page" : undefined}
            className={`rounded-b-none border-b-2 ${f.out === outOnly ? "border-primary" : "border-transparent text-muted-foreground"}`}
            onClick={() => setOutOnly(f.out)}
          >
            {f.label}
          </Button>
        ))}
      </nav>

      {products.error && !products.data ? (
        <ListError message={products.error} onRetry={products.reload} />
      ) : !products.data ? (
        <ListLoading />
      ) : products.data.length === 0 && outOnly ? (
        <ListEmpty
          icon={PackageIcon}
          title="Nothing is out of stock"
          description="Products at 0 show up here; the assistant tells customers they're out."
        />
      ) : products.data.length === 0 ? (
        <ListEmpty
          icon={PackageIcon}
          title="No products yet"
          description="Add at least one so the assistant has something to sell. Start with your best sellers."
        >
          {actions}
        </ListEmpty>
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Product</TableHead>
                <TableHead>SKU</TableHead>
                <TableHead className="text-right">Price</TableHead>
                <TableHead className="text-right">Lowest</TableHead>
                <TableHead className="text-right">Stock</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {products.data.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>
                    <Link
                      href={`${base}/${p.id}`}
                      className="flex items-center gap-3 font-medium hover:underline"
                    >
                      {p.image_urls?.[0] ? (
                        // eslint-disable-next-line @next/next/no-img-element -- remote cloudinary url
                        <img
                          src={p.image_urls?.[0]}
                          alt=""
                          className="size-10 rounded object-cover"
                        />
                      ) : (
                        <span
                          className="flex size-10 items-center justify-center rounded bg-muted"
                          title="No photo"
                        >
                          <ImageOffIcon className="size-4 text-muted-foreground" />
                          <span className="sr-only">No photo</span>
                        </span>
                      )}
                      <span className="flex flex-col">
                        {p.name}
                        <span className="text-xs font-normal text-muted-foreground">
                          {p.category}
                        </span>
                      </span>
                    </Link>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {p.sku}
                  </TableCell>
                  <TableCell className="text-right">
                    {taka(p.selling_price)}
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground">
                    {taka(p.min_floor_price)}
                  </TableCell>
                  <TableCell className="text-right">
                    <StockCell
                      key={`${p.id}-${p.stock_qty}`}
                      pageId={page.id}
                      productId={p.id}
                      name={p.name}
                      stock={p.stock_qty}
                    />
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

// stock is what owners change daily: edit it in place, saved on Enter or when leaving the box
function StockCell({
  pageId,
  productId,
  name,
  stock,
}: {
  pageId: string
  productId: string
  name: string
  stock: number
}) {
  const [value, setValue] = useState(String(stock))
  const [saved, setSaved] = useState(stock)
  const [state, setState] = useState<"idle" | "saving" | { error: string }>(
    "idle"
  )

  async function save() {
    const next = Number(value)
    if (value === "" || !Number.isInteger(next) || next < 0)
      return setValue(String(saved))
    if (next === saved) return
    setState("saving")
    const { error } = await api.PATCH(
      "/api/v1/pages/{page_id}/products/{product_id}",
      {
        params: { path: { page_id: pageId, product_id: productId } },
        body: { stock_qty: next },
      }
    )
    if (error) return setState({ error: errorMessage(error) })
    setSaved(next)
    setState("idle")
  }

  return (
    <div className="flex items-center justify-end gap-2">
      {state === "saving" && <Spinner />}
      {typeof state === "object" && (
        <span className="text-xs text-destructive" role="alert">
          {state.error}
        </span>
      )}
      <Input
        aria-label={`Stock for ${name}`}
        type="number"
        inputMode="numeric"
        min={0}
        step={1}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onBlur={save}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        className={`w-20 text-right ${saved === 0 ? "text-destructive" : ""}`}
      />
    </div>
  )
}
