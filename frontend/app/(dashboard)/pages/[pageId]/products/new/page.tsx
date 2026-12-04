"use client"

import { ProductForm } from "@/components/products/product-form"
import { BackToSetup } from "@/components/setup/back-to-setup"
import { useCurrentPage } from "@/lib/page-context"

export default function NewProductPage() {
  const { page } = useCurrentPage()
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        {!page.assistant_enabled && (
          <BackToSetup pageId={page.id} step="Step 2" />
        )}
        <h1 className="text-2xl font-semibold">Add a product</h1>
      </div>
      <ProductForm pageId={page.id} />
    </div>
  )
}
