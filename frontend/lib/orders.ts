import type { components } from "@/lib/api/schema"

export type Order = components["schemas"]["OrderResponse"]
export type OrderStatus = components["schemas"]["OrderStatus"]

export const STATUS_LABEL: Record<OrderStatus, string> = {
  confirmed: "To book",
  booked: "Booked",
  in_transit: "On the way",
  delivered: "Delivered",
  returned: "Returned",
  cancelled: "Cancelled",
}

export const ZONE_LABEL: Record<components["schemas"]["DeliveryZone"], string> =
  {
    inside_dhaka: "Inside Dhaka",
    sub_dhaka: "Sub Dhaka",
    outside_dhaka: "Outside Dhaka",
  }

// tabs follow the owner's work, not the status column; mirrors the backend's transitions
export const TABS: { id: string; label: string; statuses: OrderStatus[] }[] = [
  { id: "to-book", label: "To book", statuses: ["confirmed"] },
  { id: "on-the-way", label: "On the way", statuses: ["booked", "in_transit"] },
  { id: "done", label: "Delivered", statuses: ["delivered"] },
  {
    id: "problems",
    label: "Returned / cancelled",
    statuses: ["returned", "cancelled"],
  },
]

// the happy path shown as a tracker; returned/cancelled are shown as an end state instead
export const PROGRESS: OrderStatus[] = [
  "confirmed",
  "booked",
  "in_transit",
  "delivered",
]

// what the owner can do next from each status (same as ALLOWED_TRANSITIONS in the backend)
export const NEXT: Record<
  OrderStatus,
  { to: OrderStatus; label: string; danger?: boolean }[]
> = {
  confirmed: [
    { to: "booked", label: "Mark as booked" },
    { to: "cancelled", label: "Cancel order", danger: true },
  ],
  booked: [
    { to: "in_transit", label: "Mark as on the way" },
    { to: "cancelled", label: "Cancel order", danger: true },
  ],
  in_transit: [
    { to: "delivered", label: "Mark as delivered" },
    { to: "returned", label: "Mark as returned", danger: true },
  ],
  delivered: [],
  returned: [],
  cancelled: [],
}

// short human id, the same one the assistant gives customers
export const orderNumber = (id: string) => id.slice(0, 8).toUpperCase()
