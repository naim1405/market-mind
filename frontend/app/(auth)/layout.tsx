"use client"

import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { FullPageSpinner } from "@/components/full-page-spinner"
import { ThemeToggle } from "@/components/theme-toggle"
import { useAuth } from "@/lib/auth"

// login and register: a logged-in user goes straight to the dashboard
export default function AuthLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const { status } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (status === "authenticated") router.replace("/dashboard")
  }, [status, router])

  if (status !== "anonymous") return <FullPageSpinner />
  return (
    <main className="relative flex min-h-svh items-center justify-center p-4">
      <div className="absolute top-3 right-3">
        <ThemeToggle />
      </div>
      <div className="w-full max-w-sm">{children}</div>
    </main>
  )
}
