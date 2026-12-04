"use client"

import { ArrowLeftIcon, DownloadIcon } from "lucide-react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"

import { ListError } from "@/components/list-states"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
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
import { useCurrentPage } from "@/lib/page-context"

type Result = components["schemas"]["ProductImportResult"]

// check the file first (dry run), then import it in one go; any bad row and nothing is saved
export default function ImportProductsPage() {
  const { page } = useCurrentPage()
  const router = useRouter()
  const products = `/pages/${page.id}/products`
  const [file, setFile] = useState<File | null>(null)
  const [check, setCheck] = useState<Result | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<
    "check" | "import" | "template" | null
  >(null)

  async function upload(f: File, dryRun: boolean) {
    const form = new FormData()
    form.append("file", f)
    return api.POST("/api/v1/pages/{page_id}/products/import", {
      params: { path: { page_id: page.id }, query: { dry_run: dryRun } },
      // the generated type wants a string for the file; the browser sends the FormData as is
      body: form as unknown as { file: string },
      bodySerializer: (body) => body as unknown as FormData,
    })
  }

  async function pick(f: File | null) {
    setFile(f)
    setCheck(null)
    setError(null)
    if (!f) return
    setPending("check")
    const { data, error } = await upload(f, true)
    setPending(null)
    if (data) setCheck(data)
    else setError(errorMessage(error))
  }

  async function runImport() {
    if (!file) return
    setPending("import")
    const { data, error } = await upload(file, false)
    setPending(null)
    if (data?.imported) router.push(products)
    else if (data)
      setCheck(data) // something changed since the check
    else setError(errorMessage(error))
  }

  // the template needs the auth header, so fetch it and hand the browser a blob
  async function downloadTemplate() {
    setPending("template")
    const { data, error } = await api.GET(
      "/api/v1/pages/{page_id}/products/import-template",
      {
        params: { path: { page_id: page.id } },
        parseAs: "blob",
      }
    )
    setPending(null)
    if (!data) return setError(errorMessage(error))
    const url = URL.createObjectURL(data as Blob)
    const a = document.createElement("a")
    a.href = url
    a.download = "products-template.csv"
    a.click()
    URL.revokeObjectURL(url)
  }

  const total = check ? check.created + check.updated : 0

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        <Link
          href={products}
          className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeftIcon className="size-4" />
          Products
        </Link>
        <h1 className="text-2xl font-semibold">
          Import products from a spreadsheet
        </h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>1. Fill in the template</CardTitle>
          <CardDescription>
            One product per row. Products with an SKU you already have are
            updated; blank cells keep what&apos;s there. Put several photo links
            in one cell separated by |.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            onClick={downloadTemplate}
            disabled={pending === "template"}
          >
            {pending === "template" ? (
              <Spinner data-icon="inline-start" />
            ) : (
              <DownloadIcon data-icon="inline-start" />
            )}
            Download template
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>2. Upload it</CardTitle>
          <CardDescription>
            In Excel or Google Sheets, save as &quot;CSV UTF-8&quot;. We check
            the file before anything is saved.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <Field>
            <FieldLabel htmlFor="csv">CSV file</FieldLabel>
            <Input
              id="csv"
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => pick(e.target.files?.[0] ?? null)}
            />
            <FieldDescription>Up to 1,000 products and 1 MB.</FieldDescription>
          </Field>
          {pending === "check" && (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Spinner /> Checking the file…
            </p>
          )}
          {error && <ListError message={error} />}

          {check && (
            <div className="flex flex-col gap-3" aria-live="polite">
              {check.errors.length > 0 ? (
                <>
                  <p className="text-sm">
                    <strong>
                      {check.errors.length} problem
                      {check.errors.length === 1 ? "" : "s"} found.
                    </strong>{" "}
                    Fix them in your spreadsheet and upload it again; nothing
                    has been saved.
                  </p>
                  <div className="max-h-80 overflow-auto rounded-md border">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Row</TableHead>
                          <TableHead>Column</TableHead>
                          <TableHead>Problem</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {check.errors.map((e, i) => (
                          <TableRow key={i}>
                            <TableCell>{e.row}</TableCell>
                            <TableCell>{e.column ?? "Whole row"}</TableCell>
                            <TableCell className="whitespace-normal">
                              {e.message}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </>
              ) : (
                <p className="text-sm">
                  Looks good: <strong>{check.created} new</strong> and{" "}
                  <strong>{check.updated} updated</strong>.
                </p>
              )}
              {check.ignored_columns.length > 0 && (
                <p className="text-sm text-muted-foreground">
                  Ignored columns we don&apos;t know:{" "}
                  {check.ignored_columns.join(", ")}. Check for typos if one
                  should have been imported.
                </p>
              )}
              {check.errors.length === 0 && (
                <Button
                  className="self-end"
                  onClick={runImport}
                  disabled={pending === "import"}
                >
                  {pending === "import" && <Spinner data-icon="inline-start" />}
                  Import {total} product{total === 1 ? "" : "s"}
                </Button>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
