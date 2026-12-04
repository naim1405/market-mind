import createClient from "openapi-fetch"

import type { paths } from "./schema"

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"

// access token lives in memory only; the refresh token is an httpOnly cookie the backend owns
let accessToken: string | null = null
let refreshing: Promise<boolean> | null = null
let authLost: () => void = () => {}

export function setAccessToken(token: string | null) {
  accessToken = token
}

// called when a refresh fails mid-session, so the app can send the user to /login
export function onAuthLost(callback: () => void) {
  authLost = callback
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

// a 401 from these means wrong credentials or no session, not an expired access token
const NO_RETRY = [
  "/auth/login",
  "/auth/register",
  "/auth/refresh",
  "/auth/logout",
]

async function authFetch(request: Request): Promise<Response> {
  const retry = request.clone() // a body can only be read once
  if (accessToken) request.headers.set("Authorization", `Bearer ${accessToken}`)
  const response = await fetch(request)

  const path = new URL(request.url).pathname
  if (response.status !== 401 || NO_RETRY.some((p) => path.endsWith(p)))
    return response
  if (!(await refreshAccessToken())) {
    authLost()
    return response
  }

  retry.headers.set("Authorization", `Bearer ${accessToken}`)
  return fetch(retry)
}

export const api = createClient<paths>({
  baseUrl: API_URL,
  credentials: "include",
  fetch: authFetch,
})

// FastAPI errors: {detail: "message"} from our handlers, {detail: [{msg}]} from validation
export function errorMessage(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail
  if (typeof detail === "string") return detail
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg)
  return "Something went wrong, please try again."
}
