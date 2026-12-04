"use client"

import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { FullPageSpinner } from "@/components/full-page-spinner"
import { useAuth } from "@/lib/auth"

// every page in this group needs a logged-in shop owner
export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const { status } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (status === "anonymous") router.replace("/login")
  }, [status, router])

  if (status !== "authenticated") return <FullPageSpinner />
  return children
}
