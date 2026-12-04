import { HammerIcon } from "lucide-react"

import { ListEmpty } from "@/components/list-states"

// placeholder for screens that are designed but not built yet
export function ComingSoon({
  title,
  description,
}: {
  title: string
  description: string
}) {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <ListEmpty
        icon={HammerIcon}
        title="Coming soon"
        description={description}
      />
    </div>
  )
}
