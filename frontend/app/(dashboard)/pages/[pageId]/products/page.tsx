"use client"

import {
  ImageOffIcon,
  PackageIcon,
  PlusIcon,
  SearchIcon,
  UploadIcon,
} from "lucide-react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Suspense, useEffect, useState } from "react"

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
import type { components } from "@/lib/api/schema"
import { lowestAllowedPrice, taka } from "@/lib/money"
import { useCurrentPage } from "@/lib/page-context"

type Product = components["schemas"]["ProductAdminResponse"]

const PAGE_SIZE = 50
// "low" means it will run out soon, not that it already has
const LOW_STOCK = 5

const FILTERS = [
  { id: "all", label: "All", query: {} },
  {
    id: "low",
    label: `Low stock (${LOW_STOCK} or less)`,
    query: { in_stock: true, max_stock: LOW_STOCK },
  },
  { id: "out", label: "Out of stock", query: { in_stock: false } },
] as const

type FilterId = (typeof FILTERS)[number]["id"]

export default function ProductsPage() {
  return (
    <Suspense fallback={<ListLoading />}>
      <Products />
    </Suspense>
  )
}

function Products() {
  const { page } = useCurrentPage()
  const base = `/pages/${page.id}/products`
  // ?filter=low|out lets the overview link straight to a filtered list
  const params = useSearchParams()
  const [filter, setFilter] = useState<FilterId>(
    FILTERS.find((f) => f.id === params.get("filter"))?.id ?? "all"
  )
  const [draft, setDraft] = useState("")
  const [keyword, setKeyword] = useState("")

  // search after a short pause in typing, not on every key
  useEffect(() => {
    const timer = setTimeout(() => setKeyword(draft.trim()), 300)
    return () => clearTimeout(timer)
  }, [draft])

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
          {actions}
        </div>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3 border-b">
        <nav className="flex flex-wrap gap-1" aria-label="Stock filter">
          {FILTERS.map((f) => (
            <Button
              key={f.id}
              variant="ghost"
              size="sm"
              aria-current={f.id === filter ? "page" : undefined}
              className={`rounded-b-none border-b-2 ${f.id === filter ? "border-primary" : "border-transparent text-muted-foreground"}`}
              onClick={() => setFilter(f.id)}
            >
              {f.label}
            </Button>
          ))}
        </nav>
        <div className="relative mb-2 w-full sm:w-64">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label="Search products"
            placeholder="Name or SKU"
            className="pl-8"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={100}
          />
        </div>
      </div>

      <ProductList
        key={`${filter}:${keyword}`}
        pageId={page.id}
        filter={filter}
        keyword={keyword || undefined}
        emptyState={
          keyword ? (
            <ListEmpty icon={PackageIcon} title="No products match" />
          ) : filter === "out" ? (
            <ListEmpty
              icon={PackageIcon}
              title="Nothing is out of stock"
              description="Products at 0 show up here; the assistant tells customers they're out."
            />
          ) : filter === "low" ? (
            <ListEmpty
              icon={PackageIcon}
              title="Nothing is running low"
              description={`Products with ${LOW_STOCK} or fewer left show up here.`}
            />
          ) : (
            <ListEmpty
              icon={PackageIcon}
              title="No products yet"
              description="Add at least one so the assistant has something to sell. Start with your best sellers."
            >
              {actions}
            </ListEmpty>
          )
        }
      />
    </div>
  )
}

// one filtered list with its own paging; remounted when the filter or search changes
function ProductList({
  pageId,
  filter,
  keyword,
  emptyState,
}: {
  pageId: string
  filter: FilterId
  keyword?: string
  emptyState: React.ReactNode
}) {
  const base = `/pages/${pageId}/products`
  const [products, setProducts] = useState<Product[] | null>(null)
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [attempt, setAttempt] = useState(0)

  const fetchPage = (offset: number) =>
    api.GET("/api/v1/pages/{page_id}/products/", {
      params: {
        path: { page_id: pageId },
        query: {
          ...FILTERS.find((f) => f.id === filter)!.query,
          keyword,
          limit: PAGE_SIZE,
          offset,
        },
      },
    })

  useEffect(() => {
    let live = true
    fetchPage(0).then(({ data, error }) => {
      if (!live) return
      if (!data) return setError(errorMessage(error))
      setProducts(data)
      setHasMore(data.length === PAGE_SIZE)
    })
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the list remounts when its inputs change
  }, [attempt])

  async function loadMore() {
    if (!products) return
    setLoading(true)
    const { data, error } = await fetchPage(products.length)
    setLoading(false)
    if (!data) return setError(errorMessage(error))
    setProducts([...products, ...data])
    setHasMore(data.length === PAGE_SIZE)
  }

  if (error && !products)
    return (
      <ListError
        message={error}
        onRetry={() => {
          setError(null)
          setAttempt((n) => n + 1)
        }}
      />
    )
  if (!products) return <ListLoading />
  if (products.length === 0) return emptyState

  return (
    <div className="flex flex-col gap-3">
      <div className="overflow-x-auto rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Product</TableHead>
              <TableHead>SKU</TableHead>
              <TableHead className="text-right">Price</TableHead>
              <TableHead className="text-right">
                <span title="The lowest the assistant may sell for: your max discount, never below your lowest price">
                  AI can go to
                </span>
              </TableHead>
              <TableHead className="text-right">Stock</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {products.map((p) => (
              <TableRow key={p.id}>
                <TableCell>
                  <Link
                    href={`${base}/${p.id}`}
                    className="flex items-center gap-3 font-medium hover:underline"
                  >
                    {p.image_urls?.[0] ? (
                      // eslint-disable-next-line @next/next/no-img-element -- remote cloudinary url
                      <img
                        src={p.image_urls[0]}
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
                <TableCell className="text-muted-foreground">{p.sku}</TableCell>
                <TableCell className="text-right">
                  {taka(p.selling_price)}
                </TableCell>
                <TableCell className="text-right text-muted-foreground">
                  {taka(
                    lowestAllowedPrice(
                      Number(p.selling_price),
                      Number(p.min_floor_price),
                      Number(p.max_discount_pct)
                    )
                  )}
                </TableCell>
                <TableCell className="text-right">
                  <StockCell
                    key={`${p.id}-${p.stock_qty}`}
                    pageId={pageId}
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
        className={`w-20 text-right ${saved === 0 ? "text-destructive" : saved <= LOW_STOCK ? "text-amber-600 dark:text-amber-500" : ""}`}
      />
    </div>
  )
}
