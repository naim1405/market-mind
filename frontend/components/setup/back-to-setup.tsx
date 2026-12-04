import { ArrowLeftIcon } from "lucide-react"
import Link from "next/link"

// setup screens open from the checklist; this is the way back
export function BackToSetup({
  pageId,
  step,
}: {
  pageId: string
  step?: string
}) {
  return (
    <Link
      href={`/pages/${pageId}`}
      className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
    >
      <ArrowLeftIcon className="size-4" />
      Setup{step && ` · ${step}`}
    </Link>
  )
}
