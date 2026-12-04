import createClient from "openapi-fetch"

import type { paths } from "./schema"

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"

// access token lives in memory only; the refresh token is an httpOnly cookie the backend owns
let accessToken: string | null = null
let refreshing: Promise<boolean> | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

// POST /auth/refresh with the cookie; concurrent 401s share one refresh call
export function refreshAccessToken(): Promise<boolean> {
  refreshing ??= fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
  })
    .then(async (res) => {
      setAccessToken(res.ok ? (await res.json()).access_token : null)
      return res.ok
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

async function authFetch(request: Request): Promise<Response> {
  const retry = request.clone() // a body can only be read once
  if (accessToken) request.headers.set("Authorization", `Bearer ${accessToken}`)
  const response = await fetch(request)

  if (response.status !== 401 || request.url.includes("/api/v1/auth/")) return response
  if (!(await refreshAccessToken())) return response // caller sends the user to /login

  retry.headers.set("Authorization", `Bearer ${accessToken}`)
  return fetch(retry)
}

export const api = createClient<paths>({
  baseUrl: API_URL,
  credentials: "include",
  fetch: authFetch,
})
