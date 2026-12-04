"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"

import { ImageUpload } from "@/components/image-upload"
import { ListError } from "@/components/list-states"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { lowestAllowedPrice, taka } from "@/lib/money"

type Product = components["schemas"]["ProductAdminResponse"]

const EMPTY = {
  name: "",
  category: "",
  sku: "",
  description: "",
  selling_price: "",
  min_floor_price: "",
  max_discount_pct: "0",
  stock_qty: "0",
}

// add (no product) or edit; prices stay strings while typing so "12." isn't eaten
export function ProductForm({
  pageId,
  product,
}: {
  pageId: string
  product?: Product
}) {
  const router = useRouter()
  const [values, setValues] = useState(
    product
      ? {
          name: product.name,
          category: product.category,
          sku: product.sku,
          description: product.description ?? "",
          selling_price: product.selling_price,
          min_floor_price: product.min_floor_price,
          max_discount_pct: product.max_discount_pct,
          stock_qty: String(product.stock_qty),
        }
      : EMPTY
  )
  const [images, setImages] = useState<string[]>(product?.image_urls ?? [])
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<"save" | "another" | "delete" | null>(
    null
  )
  const list = `/pages/${pageId}/products`

  const set =
    (field: keyof typeof EMPTY) => (e: { target: { value: string } }) =>
      setValues((v) => ({ ...v, [field]: e.target.value }))

  const price = Number(values.selling_price)
  const floor = Number(values.min_floor_price)
  const discount = Number(values.max_discount_pct)
  const lowest =
    price > 0 && values.min_floor_price !== "" && floor <= price
      ? lowestAllowedPrice(price, floor, discount)
      : null

  async function save(addAnother: boolean) {
    setPending(addAnother ? "another" : "save")
    setError(null)
    const body = {
      ...values,
      description: values.description || null,
      stock_qty: Number(values.stock_qty),
      image_urls: images,
    }
    const { error } = product
      ? await api.PATCH("/api/v1/pages/{page_id}/products/{product_id}", {
          params: { path: { page_id: pageId, product_id: product.id } },
          body,
        })
      : await api.POST("/api/v1/pages/{page_id}/products/", {
          params: { path: { page_id: pageId } },
          body,
        })
    setPending(null)
    if (error) return setError(errorMessage(error))
    if (addAnother) {
      setValues({ ...EMPTY, category: values.category }) // next one is often the same kind
      setImages([])
      window.scrollTo({ top: 0 })
    } else router.push(list)
  }

  async function remove() {
    if (!product || !confirm(`Delete ${product.name}? This can't be undone.`))
      return
    setPending("delete")
    const { error } = await api.DELETE(
      "/api/v1/pages/{page_id}/products/{product_id}",
      {
        params: { path: { page_id: pageId, product_id: product.id } },
      }
    )
    setPending(null)
    if (error) setError(errorMessage(error))
    else router.push(list)
  }

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        save(false)
      }}
    >
      {error && <ListError message={error} />}

      <Card>
        <CardHeader>
          <CardTitle>Basics</CardTitle>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="p-name">Product name</FieldLabel>
              <Input
                id="p-name"
                value={values.name}
                onChange={set("name")}
                maxLength={200}
                required
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field>
                <FieldLabel htmlFor="p-cat">Category</FieldLabel>
                <Input
                  id="p-cat"
                  value={values.category}
                  onChange={set("category")}
                  maxLength={120}
                  required
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="p-sku">SKU</FieldLabel>
                <Input
                  id="p-sku"
                  value={values.sku}
                  onChange={set("sku")}
                  maxLength={100}
                  required
                />
                <FieldDescription>
                  Your own code for it, unique in this shop.
                </FieldDescription>
              </Field>
            </div>
            <Field>
              <FieldLabel htmlFor="p-desc">Description</FieldLabel>
              <Textarea
                id="p-desc"
                value={values.description}
                onChange={set("description")}
                rows={4}
              />
              <FieldDescription>
                Sizes, material, colours. The assistant uses this to answer
                questions about the product.
              </FieldDescription>
            </Field>
            <Field>
              <FieldLabel>Photos</FieldLabel>
              <ImageUpload
                pageId={pageId}
                value={images}
                onChange={setImages}
              />
              <FieldDescription>
                The first photo is the main one.
              </FieldDescription>
            </Field>
          </FieldGroup>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Price and bargaining</CardTitle>
          <CardDescription>
            Customers never see the lowest price.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            <div className="grid gap-4 sm:grid-cols-3">
              <Field>
                <FieldLabel htmlFor="p-price">Selling price (৳)</FieldLabel>
                <Input
                  id="p-price"
                  type="number"
                  inputMode="decimal"
                  min={0}
                  step="0.01"
                  value={values.selling_price}
                  onChange={set("selling_price")}
                  required
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="p-floor">
                  Lowest price you accept (৳)
                </FieldLabel>
                <Input
                  id="p-floor"
                  type="number"
                  inputMode="decimal"
                  min={0}
                  step="0.01"
                  value={values.min_floor_price}
                  onChange={set("min_floor_price")}
                  required
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="p-disc">
                  Max discount the AI may give (%)
                </FieldLabel>
                <Input
                  id="p-disc"
                  type="number"
                  inputMode="decimal"
                  min={0}
                  max={100}
                  step="0.01"
                  value={values.max_discount_pct}
                  onChange={set("max_discount_pct")}
                />
              </Field>
            </div>
            <p className="rounded-md bg-muted p-3 text-sm" aria-live="polite">
              {lowest === null ? (
                floor > price && price > 0 ? (
                  "The lowest price can't be more than the selling price."
                ) : (
                  "Enter the prices to see how far the assistant may bargain."
                )
              ) : lowest >= price ? (
                <>
                  The assistant sells at <strong>{taka(price)}</strong> and
                  won&apos;t give a discount.
                </>
              ) : (
                <>
                  If a customer bargains, the assistant can go down to{" "}
                  <strong>{taka(lowest)}</strong> and no lower.
                </>
              )}
            </p>
          </FieldGroup>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Stock</CardTitle>
        </CardHeader>
        <CardContent>
          <Field className="max-w-56">
            <FieldLabel htmlFor="p-stock">In stock</FieldLabel>
            <Input
              id="p-stock"
              type="number"
              inputMode="numeric"
              min={0}
              step={1}
              value={values.stock_qty}
              onChange={set("stock_qty")}
              required
            />
            <FieldDescription>
              At 0 the assistant tells customers it&apos;s out of stock.
            </FieldDescription>
          </Field>
        </CardContent>
      </Card>

      <div className="flex flex-wrap justify-end gap-2">
        {product && (
          <Button
            type="button"
            variant="destructive"
            className="mr-auto"
            onClick={remove}
            disabled={!!pending}
          >
            {pending === "delete" && <Spinner data-icon="inline-start" />}
            Delete
          </Button>
        )}
        <Button variant="ghost" render={<Link href={list} />}>
          Cancel
        </Button>
        {!product && (
          <Button
            type="button"
            variant="outline"
            disabled={!!pending}
            onClick={(e) => {
              // run the browser's required-field checks before saving
              if (e.currentTarget.form?.reportValidity()) save(true)
            }}
          >
            {pending === "another" && <Spinner data-icon="inline-start" />}
            Save and add another
          </Button>
        )}
        <Button type="submit" disabled={!!pending}>
          {pending === "save" && <Spinner data-icon="inline-start" />}
          Save product
        </Button>
      </div>
    </form>
  )
}
