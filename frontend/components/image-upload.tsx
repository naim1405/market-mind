"use client"

import { ImagePlusIcon, XIcon } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Spinner } from "@/components/ui/spinner"
import { uploadProductImage } from "@/lib/uploads"

// product photos: each file uploads as soon as it's picked; the first image is the main one
export function ImageUpload({
  pageId,
  value,
  onChange,
}: {
  pageId: string
  value: string[]
  onChange: (urls: string[]) => void
}) {
  const [uploading, setUploading] = useState(0)
  const [error, setError] = useState<string | null>(null)

  async function pick(files: FileList | null) {
    if (!files?.length) return
    setError(null)
    setUploading(files.length)
    const results = await Promise.allSettled(
      [...files].map((file) => uploadProductImage(pageId, file))
    )
    setUploading(0)
    const urls = results.flatMap((r) =>
      r.status === "fulfilled" ? [r.value] : []
    )
    const failed = results.find((r) => r.status === "rejected")
    if (failed) setError((failed as PromiseRejectedResult).reason.message)
    if (urls.length) onChange([...value, ...urls])
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        {value.map((url, i) => (
          <div
            key={url}
            className="relative size-20 overflow-hidden rounded-md border"
          >
            {/* eslint-disable-next-line @next/next/no-img-element -- remote cloudinary url */}
            <img
              src={url}
              alt={i === 0 ? "Main image" : `Image ${i + 1}`}
              className="size-full object-cover"
            />
            <Button
              type="button"
              variant="secondary"
              size="icon-xs"
              className="absolute top-1 right-1"
              aria-label="Remove image"
              onClick={() => onChange(value.filter((u) => u !== url))}
            >
              <XIcon />
            </Button>
          </div>
        ))}
        <label className="flex size-20 cursor-pointer items-center justify-center rounded-md border border-dashed text-muted-foreground hover:bg-muted has-disabled:cursor-wait">
          {uploading ? <Spinner /> : <ImagePlusIcon />}
          <span className="sr-only">Add images</span>
          <input
            type="file"
            accept="image/*"
            multiple
            className="sr-only"
            disabled={uploading > 0}
            onChange={(e) => {
              pick(e.target.files)
              e.target.value = "" // let the same file be picked again after removing it
            }}
          />
        </label>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
    </div>
  )
}
