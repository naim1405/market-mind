"use client"

import { ArrowLeftIcon } from "lucide-react"
import Link from "next/link"
import { useParams } from "next/navigation"

import { ListError, ListLoading } from "@/components/list-states"
import { ProductForm } from "@/components/products/product-form"
import { api } from "@/lib/api/client"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

export default function EditProductPage() {
  const { page } = useCurrentPage()
  const { productId } = useParams<{ productId: string }>()
  const product = useLoad(
    () =>
      api.GET("/api/v1/pages/{page_id}/products/{product_id}", {
        params: { path: { page_id: page.id, product_id: productId } },
      }),
    [page.id, productId]
  )

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        <Link
          href={`/pages/${page.id}/products`}
          className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeftIcon className="size-4" />
          Products
        </Link>
        <h1 className="text-2xl font-semibold">
          {product.data?.name ?? "Edit product"}
        </h1>
      </div>
      {product.error && !product.data ? (
        <ListError message={product.error} onRetry={product.reload} />
      ) : !product.data ? (
        <ListLoading rows={4} />
      ) : (
        <ProductForm
          key={product.data.id}
          pageId={page.id}
          product={product.data}
        />
      )}
    </div>
  )
}
