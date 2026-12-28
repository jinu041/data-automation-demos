/** All money is in centavos (whole numbers), so sums never drift. */

export type OrderStatus = 'new' | 'cooking' | 'ready' | 'done' | 'refused'

export interface OrderLine {
  dishId: number
  name: string
  qty: number
  price: number
  note?: string
}

export interface Order {
  id: number
  placedAt: string
  where: string
  lines: OrderLine[]
  status: OrderStatus
  reason?: string
}

export interface Dish {
  id: number
  name: string
  category: string
  price: number
  soldOut: boolean
}

export type Role = 'Owner' | 'Manager' | 'Kitchen' | 'Floor'

export interface StaffMember {
  id: number
  name: string
  email: string
  role: Role
  active: boolean
}

export type SalesRange = 'today' | 'week' | 'month'

export interface Sales {
  total: number
  orders: number
  /** The same stretch of time one week (or one period) earlier. */
  before: { total: number; orders: number; name: string }
  bars: { label: string; name: string; total: number; orders: number; ahead?: boolean }[]
  top: { name: string; qty: number; total: number }[]
}
