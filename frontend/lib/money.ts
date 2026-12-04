// "1350.5" -> "৳1,350.5"; en-IN groups like Bangladesh does (1,50,000)
export function taka(value: number | string): string {
  return `৳${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`
}

// mirrors the backend's lowest_allowed_price: the max discount, never below the floor,
// rounded up to the paisa
export function lowestAllowedPrice(
  sellingPrice: number,
  floor: number,
  maxDiscountPct: number
): number {
  const discounted = sellingPrice * (1 - maxDiscountPct / 100)
  return Math.ceil(Math.max(floor, discounted) * 100) / 100
}
