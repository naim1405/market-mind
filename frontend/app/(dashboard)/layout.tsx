"use client"

import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { FullPageSpinner } from "@/components/full-page-spinner"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import { useAuth } from "@/lib/auth"

// every page in this group needs a logged-in user
export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { status, logout } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (status === "anonymous") router.replace("/login")
  }, [status, router])

  if (status !== "authenticated") return <FullPageSpinner />
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex items-center justify-between px-6 py-3">
        <span className="font-medium">Market Mind</span>
        <Button variant="ghost" size="sm" onClick={logout}>
          Log out
        </Button>
      </header>
      <Separator />
      <main className="mx-auto w-full max-w-3xl p-6">{children}</main>
    </div>
  )
}
