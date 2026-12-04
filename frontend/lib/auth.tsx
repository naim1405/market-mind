"use client"

import { createContext, useContext, useEffect, useState } from "react"

import {
  api,
  errorMessage,
  onAuthLost,
  refreshAccessToken,
  setAccessToken,
} from "@/lib/api/client"
import type { components } from "@/lib/api/schema"

type Status = "loading" | "authenticated" | "anonymous"
type LoginBody = components["schemas"]["LoginRequest"]
type RegisterBody = components["schemas"]["RegisterRequest"]

type Auth = {
  status: Status
  // each returns an error message, or null on success
  login: (body: LoginBody) => Promise<string | null>
  register: (body: RegisterBody) => Promise<string | null>
  logout: () => Promise<void>
}

const AuthContext = createContext<Auth | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<Status>("loading")

  useEffect(() => {
    onAuthLost(() => setStatus("anonymous"))
    // the refresh cookie survives reloads; this turns it back into an access token
    refreshAccessToken().then((ok) =>
      setStatus(ok ? "authenticated" : "anonymous")
    )
  }, [])

  function signedIn(token: string) {
    setAccessToken(token)
    setStatus("authenticated")
    return null
  }

  const auth: Auth = {
    status,
    login: async (body) => {
      const { data, error } = await api.POST("/api/v1/auth/login", { body })
      return data ? signedIn(data.access_token) : errorMessage(error)
    },
    register: async (body) => {
      const { data, error } = await api.POST("/api/v1/auth/register", { body })
      return data ? signedIn(data.access_token) : errorMessage(error)
    },
    logout: async () => {
      await api.POST("/api/v1/auth/logout")
      setAccessToken(null)
      setStatus("anonymous")
    },
  }

  return <AuthContext value={auth}>{children}</AuthContext>
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error("useAuth must be used inside AuthProvider")
  return auth
}
