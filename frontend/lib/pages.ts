import { api, errorMessage } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"

export type Page = components["schemas"]["PageResponse"]

const LAST_PAGE_KEY = "market-mind:last-page"

// storage can be blocked (private mode); the first page is a fine fallback
export function rememberPage(pageId: string) {
  try {
    localStorage.setItem(LAST_PAGE_KEY, pageId)
  } catch {}
}

export function lastPage(pages: Page[]): Page | undefined {
  let saved: string | null = null
  try {
    saved = localStorage.getItem(LAST_PAGE_KEY)
  } catch {}
  return pages.find((p) => p.id === saved) ?? pages[0]
}

// the backend sets the state cookie and hands back facebook's dialog url.
// Resolves only on failure (with a message); on success the browser leaves the app.
export async function startFacebookConnect(): Promise<string> {
  const { data, error } = await api.GET("/api/v1/auth/facebook")
  if (data) {
    window.location.assign(data.url)
    return new Promise(() => {})
  }
  return errorMessage(error)
}
