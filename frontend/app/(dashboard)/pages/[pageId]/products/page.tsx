"use client"

import { ImageOffIcon, PackageIcon, PlusIcon, UploadIcon } from "lucide-react"
import Link from "next/link"

import { ListEmpty, ListError, ListLoading } from "@/components/list-states"
import { BackToSetup } from "@/components/setup/back-to-setup"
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
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

// shortcut: first 100 products, no search or paging yet; the daily products screen adds them
export default function ProductsPage() {
  const { page } = useCurrentPage()
  const base = `/pages/${page.id}/products`
  const products = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/products/", {
        params: { path: { page_id: page.id }, query: { limit: 100 } },
      }),
    [page.id]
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
          {products.data && products.data.length > 0 && actions}
        </div>
      </div>

      {products.error && !products.data ? (
        <ListError message={products.error} onRetry={products.reload} />
      ) : !products.data ? (
        <ListLoading />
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
                  <TableCell
                    className={`text-right ${p.stock_qty === 0 ? "text-destructive" : ""}`}
                  >
                    {p.stock_qty === 0 ? "Out" : p.stock_qty}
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
