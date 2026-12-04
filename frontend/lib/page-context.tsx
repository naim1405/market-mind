"use client"

import { createContext, useContext } from "react"

import type { Page } from "@/lib/pages"

type PageContextValue = {
  page: Page
  // every page this owner has connected
  pages: Page[]
  // refetch the pages, e.g. after the assistant is switched on or off
  reloadPages: () => void
}

export const PageContext = createContext<PageContextValue | null>(null)

// the page whose screens are open; only valid under /pages/[pageId]
export function useCurrentPage(): PageContextValue {
  const value = useContext(PageContext)
  if (!value) throw new Error("useCurrentPage outside the page layout")
  return value
}
