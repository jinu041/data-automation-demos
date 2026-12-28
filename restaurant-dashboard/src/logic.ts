import type { Dish, Order, StaffMember } from './types.ts'

export const TIME_ZONE = 'Asia/Manila'
export const LATE_AFTER_MIN = 15

const whole = new Intl.NumberFormat('en-PH', { style: 'currency', currency: 'PHP', maximumFractionDigits: 0 })
const exact = new Intl.NumberFormat('en-PH', { style: 'currency', currency: 'PHP' })

export const money = (centavos: number) => (centavos % 100 ? exact : whole).format(centavos / 100)

/** "1,250.50" gives 125050. Anything that is not a price gives the sentence to show. */
export function parsePrice(text: string): number | string {
  const clean = text.trim().replace(/^₱\s*/, '').replace(/,(?=\d{3}(\D|$))/g, '')
  if (!clean) return 'Type a price.'
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return 'Use numbers only, for example 185 or 185.50.'
  const centavos = Math.round(Number(clean) * 100)
  if (centavos === 0) return 'The price must be more than zero.'
  if (centavos > 9_999_900) return 'That is more than ₱99,999. Is there a digit too many?'
  return centavos
}

/** A price three times higher or lower than before is usually a slip of the finger. */
export function oddPrice(from: number, to: number): string {
  if (to <= from * 3 && to >= from / 3) return ''
  const times = Math.round(Math.max(to / from, from / to))
  return `${money(to)} is ${times} times ${to > from ? 'higher' : 'lower'} than ${money(from)}. Is that right?`
}

export const orderTotal = (order: Order) => order.lines.reduce((sum, line) => sum + line.qty * line.price, 0)

export const minutesSince = (iso: string, now: number) => Math.max(0, Math.floor((now - Date.parse(iso)) / 60_000))

export const clockTime = (time: number | string) =>
  new Date(time).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: TIME_ZONE })

/** "12% more than", "the same as". Empty when there is nothing to compare with. */
export function compare(value: number, before: number): string {
  if (!before) return ''
  const percent = Math.round((value / before - 1) * 100)
  return percent ? `${Math.abs(percent)}% ${percent > 0 ? 'more' : 'less'} than` : 'The same as'
}

/** The top of the chart: the next 1, 2, 2.5 or 5 followed by zeros. */
export function roundUp(value: number): number {
  const power = 10 ** Math.floor(Math.log10(Math.max(value, 1)))
  return ([1, 2, 2.5, 5, 10].find((step) => step * power >= value) ?? 10) * power
}

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase()

export function checkDish(name: string, price: string, menu: Dish[]) {
  const errors: { name?: string; price?: string } = {}
  if (!name.trim()) errors.name = 'Type the name guests will see.'
  else if (menu.some((dish) => same(dish.name, name))) errors.name = 'This dish is already on the menu.'
  const parsed = parsePrice(price)
  if (typeof parsed === 'string') errors.price = parsed
  return errors
}

export function checkStaff(name: string, email: string, staff: StaffMember[]) {
  const errors: { name?: string; email?: string } = {}
  if (!name.trim()) errors.name = 'Type a name.'
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.trim())) errors.email = 'Type a full email, like ana@example.com.'
  else if (staff.some((person) => same(person.email, email))) errors.email = 'Someone already signs in with this email.'
  return errors
}

/** Somebody must always be able to give access back. */
export const isLastOwner = (person: StaffMember, staff: StaffMember[]) =>
  person.role === 'Owner' && person.active && staff.filter((x) => x.role === 'Owner' && x.active).length === 1
