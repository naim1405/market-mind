"use client"

import { useEffect, useState } from "react"

import { errorMessage } from "@/lib/api/client"

type Result<T> = { data?: T; error?: unknown }

// load data for a screen; reload() refetches and keeps showing the old data meanwhile
export function useLoad<T>(load: () => Promise<Result<T>>, deps: unknown[]) {
  const [state, setState] = useState<{ data?: T; error?: string }>({})
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true // a slow response for an old page must not land on the new one
    load().then(({ data, error }) => {
      if (live)
        setState(data !== undefined ? { data } : { error: errorMessage(error) })
    })
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- callers pass their deps
  }, [...deps, attempt])

  return { ...state, reload: () => setAttempt((n) => n + 1) }
}
