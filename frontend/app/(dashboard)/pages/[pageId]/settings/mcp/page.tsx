"use client"

import { CheckIcon, CopyIcon, KeyRoundIcon } from "lucide-react"
import { useState } from "react"

import { ListEmpty, ListError, ListLoading } from "@/components/list-states"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Field, FieldLabel } from "@/components/ui/field"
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
import { API_URL, api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { useCurrentPage } from "@/lib/page-context"
import { useLoad } from "@/lib/use-load"

type Created = components["schemas"]["McpTokenCreated"]

const MCP_URL = `${API_URL}/mcp/`

const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  })

export default function McpPage() {
  const { page } = useCurrentPage()
  const path = { page_id: page.id }
  const tokens = useLoad(
    () => api.GET("/api/v1/pages/{page_id}/mcp-tokens/", { params: { path } }),
    [page.id]
  )
  const [name, setName] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [created, setCreated] = useState<Created | null>(null)

  async function create(e: React.FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(null)
    const { data, error } = await api.POST(
      "/api/v1/pages/{page_id}/mcp-tokens/",
      { params: { path }, body: { name } }
    )
    setPending(false)
    if (!data) return setError(errorMessage(error))
    setCreated(data)
    setName("")
    tokens.reload()
  }

  async function revoke(id: string, tokenName: string) {
    if (
      !confirm(
        `Revoke "${tokenName}"? Any AI app using it loses access right away.`
      )
    )
      return
    const { error } = await api.DELETE(
      "/api/v1/pages/{page_id}/mcp-tokens/{token_id}",
      { params: { path: { ...path, token_id: id } } }
    )
    if (error) return setError(errorMessage(error))
    if (created?.id === id) setCreated(null)
    tokens.reload()
  }

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">Connect an AI app (MCP)</h1>
        <p className="text-sm text-muted-foreground">
          Let Claude or another MCP app check stock, orders and sales for{" "}
          {page.name}, and update them for you. A token gives full access to
          this page&apos;s shop data, lowest prices included, so keep it
          private.
        </p>
      </div>

      {error && <ListError message={error} />}

      {created && (
        <Alert>
          <KeyRoundIcon />
          <AlertTitle>Copy your token now</AlertTitle>
          <AlertDescription className="flex flex-col gap-3">
            <span>
              This is the only time it&apos;s shown. If you lose it, revoke it
              and create a new one.
            </span>
            <CopyField label="Token" value={created.token} />
            <CopyField label="Server URL" value={MCP_URL} />
            <span>
              In your MCP app, add the server URL and send the token as the
              header <code>Authorization: Bearer &lt;token&gt;</code>.
            </span>
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>New token</CardTitle>
          <CardDescription>
            One per app or device, so you can revoke one without the others.
            Tokens expire after 90 days.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={create} className="flex items-end gap-2">
            <Field className="flex-1">
              <FieldLabel htmlFor="token-name">Name</FieldLabel>
              <Input
                id="token-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Claude on my laptop"
                maxLength={100}
                required
              />
            </Field>
            <Button type="submit" disabled={pending || !name.trim()}>
              {pending && <Spinner data-icon="inline-start" />}
              Create token
            </Button>
          </form>
        </CardContent>
      </Card>

      <section aria-label="Tokens" className="flex flex-col gap-3">
        <h2 className="font-semibold">Tokens</h2>
        {tokens.error && !tokens.data ? (
          <ListError message={tokens.error} onRetry={tokens.reload} />
        ) : !tokens.data ? (
          <ListLoading rows={2} />
        ) : tokens.data.length === 0 ? (
          <ListEmpty
            icon={KeyRoundIcon}
            title="No tokens yet"
            description="Create one above to connect an AI app."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Created</TableHead>
                <TableHead>Last used</TableHead>
                <TableHead>Expires</TableHead>
                <TableHead>
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {tokens.data.map((t) => (
                <TableRow key={t.id}>
                  <TableCell className="font-medium">{t.name}</TableCell>
                  <TableCell>{day(t.created_at)}</TableCell>
                  <TableCell className="text-muted-foreground">
                    {t.last_used_at ? day(t.last_used_at) : "Never"}
                  </TableCell>
                  <TableCell>
                    {new Date(t.expires_at) <= new Date() ? (
                      <Badge variant="destructive">Expired</Badge>
                    ) : (
                      day(t.expires_at)
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => revoke(t.id, t.name)}
                    >
                      Revoke
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </section>
    </div>
  )
}

function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false)
  const id = `copy-${label.toLowerCase().replace(/\W+/g, "-")}`

  async function copy() {
    await navigator.clipboard.writeText(value)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <div className="flex gap-2">
        <Input
          id={id}
          value={value}
          readOnly
          className="font-mono"
          onFocus={(e) => e.target.select()}
        />
        <Button type="button" variant="outline" onClick={copy}>
          {copied ? (
            <CheckIcon data-icon="inline-start" />
          ) : (
            <CopyIcon data-icon="inline-start" />
          )}
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
    </Field>
  )
}
