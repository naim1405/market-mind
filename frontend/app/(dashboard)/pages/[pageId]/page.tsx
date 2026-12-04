"use client"

import { ComingSoon } from "@/components/coming-soon"
import { SetupChecklist } from "@/components/setup/setup-checklist"
import { useCurrentPage } from "@/lib/page-context"

// until the page is live the overview is the setup checklist
export default function OverviewPage() {
  const { page } = useCurrentPage()
  if (!page.assistant_enabled) return <SetupChecklist />
  return (
    <ComingSoon
      title="Overview"
      description="What needs you today, then today's orders, sales and chats."
    />
  )
}
