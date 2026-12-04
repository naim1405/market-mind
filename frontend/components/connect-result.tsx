"use client"

import { CircleCheckIcon, CircleAlertIcon } from "lucide-react"
import { useSearchParams } from "next/navigation"

import { Alert, AlertDescription } from "@/components/ui/alert"

// facebook's callback lands back with ?facebook=connected or ?facebook=denied
export function ConnectResult() {
  const result = useSearchParams().get("facebook")
  if (result === "connected")
    return (
      <Alert>
        <CircleCheckIcon />
        <AlertDescription>Facebook pages connected.</AlertDescription>
      </Alert>
    )
  if (result === "denied")
    return (
      <Alert>
        <CircleAlertIcon />
        <AlertDescription>
          Connection cancelled. Nothing was changed.
        </AlertDescription>
      </Alert>
    )
  return null
}
