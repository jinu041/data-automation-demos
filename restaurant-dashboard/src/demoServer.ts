/** Stands in for the REST API: same paths, same answers, invented data. Not used when VITE_API_URL is set. */
import { now } from './clock.ts'
import { isLastOwner, orderTotal } from './logic.ts'
import type { Dish, Order, OrderLine, Sales, SalesRange, StaffMember } from './types.ts'

export const demo = { connection: 'normal' as 'normal' | 'slow' | 'offline' }

const DAY = 86_400_000
const MANILA = 8 * 3_600_000
const midnight = (time: number) => Math.floor((time + MANILA) / DAY) * DAY - MANILA
const OPENS = 10
const BUSY = [2, 6, 14, 11, 5, 3, 4, 8, 15, 16, 11, 5] // share of the day's orders per hour, from 10:00

const menu: Dish[] = (
  [
    ['Mains', 'Chicken adobo', 245],
    ['Mains', 'Sinigang na baboy', 320],
    ['Mains', 'Kare-kare', 385],
    ['Mains', 'Bicol express', 265],
    ['Grill', 'Chicken inasal', 235],
    ['Grill', 'Pork barbecue, 3 sticks', 180],
    ['Grill', 'Grilled bangus', 340],
    ['Rice and noodles', 'Pancit canton', 210],
    ['Rice and noodles', 'Arroz caldo', 160],
    ['Rice and noodles', 'Garlic rice', 55],
    ['Sides', 'Lumpiang shanghai, 8 pieces', 195],
    ['Sides', 'Ensaladang talong', 135],
    ['Sweets', 'Halo-halo', 165],
    ['Sweets', 'Leche flan', 110],
    ['Drinks', 'Calamansi juice', 85],
    ['Drinks', 'Iced barako coffee', 120],
  ] as const
).map(([category, name, pesos], i) => ({ id: i + 1, name, category, price: pesos * 100, soldOut: i === 6 || i === 13 }))

const staff: StaffMember[] = [
  { id: 1, name: 'Liza Marasigan', email: 'liza@example.com', role: 'Owner', active: true },
  { id: 2, name: 'Paolo Reyes', email: 'paolo@example.com', role: 'Manager', active: true },
  { id: 3, name: 'Nena Cruz', email: 'nena@example.com', role: 'Kitchen', active: true },
  { id: 4, name: 'Marco Dizon', email: 'marco@example.com', role: 'Kitchen', active: true },
  { id: 5, name: 'Joy Santos', email: 'joy@example.com', role: 'Floor', active: true },
  { id: 6, name: 'Ben Ocampo', email: 'ben@example.com', role: 'Floor', active: false },
]

/** Random numbers that are the same on every visit. */
function repeatable(seed: number) {
  return () => {
    seed = (seed * 1_664_525 + 1_013_904_223) % 4_294_967_296
    return seed / 4_294_967_296
  }
}

const line = (dishId: number, qty: number, note?: string): OrderLine => {
  const dish = menu[dishId - 1]!
  return { dishId, name: dish.name, qty, price: dish.price, note }
}

const orders: Order[] = []
let lastId = 0
const add = (time: number, where: string, lines: OrderLine[], status: Order['status']) =>
  orders.push({ id: ++lastId, placedAt: new Date(time).toISOString(), where, lines, status })

const started = now()
for (let back = 60; back >= 0; back--) {
  const random = repeatable(4_000 + back)
  const start = midnight(started) - back * DAY
  const weekday = new Date(start + MANILA).getUTCDay()
  const count = [96, 58, 61, 66, 71, 92, 108][weekday]! + Math.floor(random() * 14)
  const times: number[] = []
  for (let i = 0; i < count; i++) {
    let share = random() * 100
    const hour = BUSY.findIndex((part) => (share -= part) < 0)
    times.push(start + (OPENS + hour + random()) * 3_600_000)
  }
  for (const time of times.sort((a, b) => a - b)) {
    if (time > started - 20 * 60_000) break
    const main = 1 + Math.floor(random() * 9)
    const guests = 1 + Math.floor(random() * 3)
    const lines = [line(main, guests), line(10, guests)]
    if (random() < 0.6) lines.push(line(random() < 0.6 ? 15 : 16, guests))
    if (random() < 0.4) lines.push(line(11 + Math.floor(random() * 4), 1))
    const where = random() < 0.65 ? `Table ${1 + Math.floor(random() * 14)}` : random() < 0.5 ? 'Pick-up' : 'Delivery'
    add(time, where, lines, 'done')
  }
}

const ago = (minutes: number) => started - minutes * 60_000 - 5_000
add(ago(17), 'Table 12', [line(3, 2), line(10, 4), line(12, 1)], 'cooking')
add(ago(14), 'Pick-up, Jun', [line(6, 2), line(10, 2)], 'ready')
add(ago(12), 'Delivery', [line(5, 3), line(10, 3), line(15, 3)], 'cooking')
add(ago(11), 'Table 5', [line(13, 2)], 'ready')
add(ago(9), 'Table 3', [line(2, 1), line(10, 2), line(16, 2)], 'cooking')
add(ago(4), 'Delivery', [line(8, 2, 'No pork, please'), line(11, 1)], 'new')
add(ago(2), 'Table 7', [line(1, 2), line(10, 2), line(15, 2)], 'new')
add(ago(1), 'Pick-up, Ana', [line(5, 1), line(12, 1, 'Dressing on the side')], 'new')

const upcoming: [string, OrderLine[]][] = [
  ['Table 9', [line(4, 2), line(10, 2), line(16, 1)]],
  ['Delivery', [line(11, 2), line(8, 1)]],
  ['Table 1', [line(5, 2), line(10, 3), line(13, 1)]],
  ['Pick-up, Rico', [line(1, 1), line(10, 1)]],
]
let lastArrival = started

function newOrderNowAndThen() {
  const open = orders.filter((order) => order.status !== 'done' && order.status !== 'refused')
  if (now() - lastArrival < 45_000 || open.length > 11) return
  lastArrival = now()
  const [where, lines] = upcoming[lastId % upcoming.length]!
  add(now(), where, lines, 'new')
}

function sales(range: SalesRange): Sales {
  const end = now()
  const today = midnight(end)
  const days = { today: 1, week: 7, month: 30 }[range]
  const from = today - (days - 1) * DAY
  const back = (range === 'today' ? 7 : days) * DAY
  const between = (a: number, b: number) =>
    orders.filter((o) => o.status === 'done' && Date.parse(o.placedAt) >= a && Date.parse(o.placedAt) < b)
  const sum = (list: Order[]) => ({ total: list.reduce((s, o) => s + orderTotal(o), 0), orders: list.length })
  const day = (time: number, options: Intl.DateTimeFormatOptions) =>
    new Date(time + MANILA).toLocaleDateString('en-GB', { ...options, timeZone: 'UTC' })

  const list = between(from, end)
  const bars =
    range === 'today'
      ? BUSY.map((_, i) => {
          const start = today + (OPENS + i) * 3_600_000
          const label = String(OPENS + i)
          return { label, name: `${label}:00 to ${OPENS + i + 1}:00`, ...sum(between(start, Math.min(end, start + 3_600_000))), ahead: start > end }
        })
      : Array.from({ length: days }, (_, i) => {
          const start = from + i * DAY
          return {
            label: day(start, range === 'week' ? { weekday: 'short' } : { day: 'numeric' }),
            name: day(start, { weekday: 'long', day: 'numeric', month: 'long' }),
            ...sum(between(start, Math.min(end, start + DAY))),
          }
        })

  const dishes = new Map<string, { name: string; qty: number; total: number }>()
  for (const { name, qty, price } of list.flatMap((order) => order.lines)) {
    const dish = dishes.get(name) ?? { name, qty: 0, total: 0 }
    dishes.set(name, { name, qty: dish.qty + qty, total: dish.total + qty * price })
  }
  return {
    ...sum(list),
    before: {
      ...sum(between(from - back, end - back)),
      name: { today: 'last Friday at this time', week: 'the 7 days before', month: 'the 30 days before' }[range],
    },
    bars,
    top: [...dishes.values()].sort((a, b) => b.total - a.total).slice(0, 6),
  }
}

const answer = (status: number, data: unknown) => new Response(JSON.stringify(data), { status })

export async function demoServer(method: string, path: string, body: object = {}): Promise<Response> {
  const { connection } = demo
  await new Promise((resolve) => setTimeout(resolve, connection === 'slow' ? 2_500 : 250))
  if (connection === 'offline') throw new TypeError('Failed to fetch')

  const url = new URL(path, 'https://demo.invalid')
  const [, name, id] = url.pathname.split('/')

  if (method === 'GET') {
    if (name === 'orders' && url.searchParams.get('state') === 'finished') {
      const today = midnight(now())
      return answer(200, orders.filter((o) => (o.status === 'done' || o.status === 'refused') && Date.parse(o.placedAt) >= today).reverse())
    }
    if (name === 'orders') {
      newOrderNowAndThen()
      return answer(200, orders.filter((o) => o.status !== 'done' && o.status !== 'refused'))
    }
    if (name === 'menu') return answer(200, menu)
    if (name === 'staff') return answer(200, staff)
    if (name === 'sales') return answer(200, sales((url.searchParams.get('range') ?? 'today') as SalesRange))
  }
  if (method === 'POST' && name === 'menu') {
    const dish = { ...body, id: Math.max(...menu.map((x) => x.id)) + 1, soldOut: false } as Dish
    menu.push(dish)
    return answer(201, dish)
  }
  if (method === 'POST' && name === 'staff') {
    const person = { ...body, id: Math.max(...staff.map((x) => x.id)) + 1, active: true } as StaffMember
    staff.push(person)
    return answer(201, person)
  }
  if (method === 'PATCH') {
    const list: { id: number }[] | undefined = { orders, menu, staff }[name ?? '']
    const item = list?.find((x) => x.id === Number(id))
    if (!item) return answer(404, { message: 'This no longer exists. Someone may have changed it.' })
    if (name === 'staff' && isLastOwner(item as StaffMember, staff)) return answer(409, { message: 'There must be one owner with access.' })
    Object.assign(item, body)
    return answer(200, item)
  }
  return answer(404, { message: 'Not found.' })
}
