import assert from 'node:assert/strict'
import test from 'node:test'
import { demoServer } from './demoServer.ts'
import { checkDish, checkStaff, compare, isLastOwner, minutesSince, money, oddPrice, parsePrice, roundUp } from './logic.ts'
import type { Dish, Order, Sales, StaffMember } from './types.ts'

const get = async <T>(path: string) => (await (await demoServer('GET', path)).json()) as T

test('prices: what people type becomes centavos, or a sentence that says what is wrong', () => {
  for (const [text, centavos] of [['185', 18500], ['185.5', 18550], [' ₱1,250.50 ', 125050], ['0.01', 1], ['19.99', 1999], ['99999', 9999900]] as const)
    assert.equal(parsePrice(text), centavos, text)
  for (const text of ['', ' ', 'abc', '-5', '1.234', '12,50', '1e3', '0', '0.00', '100000', '185 pesos']) assert.equal(typeof parsePrice(text), 'string', text)
})

test('a price that looks like a slip is asked about once', () => {
  assert.equal(oddPrice(24500, 26000), '')
  assert.match(oddPrice(24500, 245000), /₱2,450 is 10 times higher than ₱245/)
  assert.match(oddPrice(24500, 2450), /10 times lower/)
})

test('money, waiting time, comparison and the top of the chart', () => {
  assert.equal(money(125000), '₱1,250')
  assert.equal(money(125050), '₱1,250.50')
  assert.equal(minutesSince('2026-12-18T11:40:00Z', Date.parse('2026-12-18T11:57:59Z')), 17)
  assert.equal(minutesSince('2026-12-18T11:40:00Z', Date.parse('2026-12-18T11:39:00Z')), 0)
  assert.equal(compare(112, 100), '12% more than')
  assert.equal(compare(88, 100), '12% less than')
  assert.equal(compare(100, 100), 'The same as')
  assert.equal(compare(5, 0), '')
  for (const [value, top] of [[0, 1], [7, 10], [1201, 2000], [2400, 2500], [2600, 5000], [10000, 10000]] as const) assert.equal(roundUp(value), top)
})

test('forms: empty, doubled and wrong entries', async () => {
  const menu = await get<Dish[]>('/menu')
  const staff = await get<StaffMember[]>('/staff')
  assert.deepEqual(Object.keys(checkDish('', '', menu)), ['name', 'price'])
  assert.ok(checkDish(' chicken ADOBO ', '200', menu).name)
  assert.deepEqual(checkDish('Laing', '150', menu), {})
  assert.ok(checkStaff('Tess', 'tess@example', staff).email)
  assert.ok(checkStaff('Tess', 'LIZA@example.com', staff).email)
  assert.deepEqual(checkStaff('Tess', 'tess@example.com', staff), {})
  assert.equal(isLastOwner(staff[0]!, staff), true)
  assert.equal((await demoServer('PATCH', '/staff/1', { active: false })).status, 409)
})

test('sales: bars, totals and the list of finished orders agree', async () => {
  for (const [range, bars] of [['today', 12], ['week', 7], ['month', 30]] as const) {
    const sales = await get<Sales>(`/sales?range=${range}`)
    assert.equal(sales.bars.length, bars)
    assert.equal(sales.bars.reduce((sum, bar) => sum + bar.total, 0), sales.total)
    assert.equal(sales.bars.reduce((sum, bar) => sum + bar.orders, 0), sales.orders)
    assert.ok(sales.before.orders > 0)
  }
  const finished = await get<Order[]>('/orders?state=finished')
  assert.equal(finished.length, (await get<Sales>('/sales?range=today')).orders)
})
