"use client"

import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { FullPageSpinner } from "@/components/full-page-spinner"
import { useAuth } from "@/lib/auth"

// login and register: a logged-in user goes straight to the dashboard
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  const { status } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (status === "authenticated") router.replace("/")
  }, [status, router])

  if (status !== "anonymous") return <FullPageSpinner />
  return (
    <main className="flex min-h-svh items-center justify-center p-4">
      <div className="w-full max-w-sm">{children}</div>
    </main>
  )
}
