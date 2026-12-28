import { useState } from 'react'
import { useList } from './api.ts'
import { LATE_AFTER_MIN, clockTime, minutesSince, money, orderTotal } from './logic.ts'
import { Choice, Loading, Problem } from './parts.tsx'
import type { Order } from './types.ts'

/** Each order has exactly one next step, so each ticket has one big button. */
const STEPS = [
  { status: 'new', title: 'New', button: 'Start cooking', next: 'cooking', done: 'is cooking' },
  { status: 'cooking', title: 'Cooking', button: 'Mark ready', next: 'ready', done: 'is ready' },
  { status: 'ready', title: 'Ready', button: 'Handed over', next: 'done', done: 'is handed over' },
] as const

type Step = (typeof STEPS)[number]
type OrderList = ReturnType<typeof useList<Order>>

export function Orders({ list, time }: { list: OrderList; time: number }) {
  const [view, setView] = useState<'open' | 'finished'>('open')
  return (
    <main>
      <div className="head">
        <h1>Orders</h1>
        <p>The longest wait is on top. After {LATE_AFTER_MIN} minutes a ticket is marked late.</p>
        <Choice label="Which orders" options={{ open: 'Open now', finished: 'Finished today' }} value={view} onChange={setView} />
      </div>
      {view === 'open' ? <Board list={list} time={time} /> : <Finished onBack={list.reload} />}
    </main>
  )
}

function Board({ list: { data, error, loadedAt, reload, change }, time }: { list: OrderList; time: number }) {
  if (!data) return error ? <Problem text={error} retry={reload} /> : <Loading />
  return (
    <>
      {error && (
        <p className="stale" role="alert">
          {error} You see the orders from {clockTime(loadedAt)}. New ones appear as soon as the connection is back.
        </p>
      )}
      <div className="board">
        {STEPS.map((step) => {
          const orders = data.filter((order) => order.status === step.status).sort((a, b) => a.placedAt.localeCompare(b.placedAt))
          return (
            <section key={step.status} aria-labelledby={`title-${step.status}`}>
              <h2 id={`title-${step.status}`} tabIndex={-1}>
                {step.title} <span>{orders.length}</span>
              </h2>
              {orders.map((order, i) => (
                <Ticket
                  key={order.id}
                  order={order}
                  step={step}
                  time={time}
                  change={change}
                  // the ticket leaves this column, so the keyboard goes on to the next one
                  after={() => {
                    const next = orders[i + 1] ?? orders[i - 1]
                    setTimeout(() => document.getElementById(next ? `go-${next.id}` : `title-${step.status}`)?.focus())
                  }}
                />
              ))}
              {!orders.length && <p className="none">Nothing here right now.</p>}
            </section>
          )
        })}
      </div>
    </>
  )
}

interface TicketProps {
  order: Order
  step: Step
  time: number
  change: OrderList['change']
  after: () => void
}

function Ticket({ order, step, time, change, after }: TicketProps) {
  const [asking, setAsking] = useState(false)
  const minutes = minutesSince(order.placedAt, time)
  const late = minutes >= LATE_AFTER_MIN

  function refuse(reason: string, dishId?: number) {
    const soldOut = dishId ? { path: `/menu/${dishId}`, on: { soldOut: true }, off: { soldOut: false } } : undefined
    void change(order, { status: 'refused', reason }, `Order ${order.id} is refused: ${reason}.${soldOut ? ' The menu shows it as sold out.' : ''}`, soldOut)
    after()
  }

  return (
    <article className={late ? 'ticket late' : 'ticket'} aria-label={`Order ${order.id}, ${order.where}`}>
      <div className="ticket-head">
        <h3>{order.where}</h3>
        <span>{late ? `Late, ${minutes} min` : `${minutes} min`}</span>
      </div>
      <ul>
        {order.lines.map((line) => (
          <li key={line.dishId}>
            <b>{line.qty}</b>
            <span>
              {line.name}
              {line.note && <em>{line.note}</em>}
            </span>
          </li>
        ))}
      </ul>
      {asking ? (
        <div className="why" role="group" aria-label={`Why can order ${order.id} not be made?`}>
          <p>Why not?</p>
          {order.lines.map((line) => (
            <button key={line.dishId} type="button" onClick={() => refuse(`${line.name} is sold out`, line.dishId)}>
              Sold out: {line.name}
            </button>
          ))}
          <button type="button" onClick={() => refuse('the guest cancelled')}>
            The guest cancelled
          </button>
          <button type="button" className="quiet" autoFocus onClick={() => setAsking(false)}>
            Keep the order
          </button>
        </div>
      ) : (
        <>
          <button
            type="button"
            className="go"
            id={`go-${order.id}`}
            onClick={() => {
              void change(order, { status: step.next }, `${order.where} ${step.done}.`)
              after()
            }}
          >
            {step.button}
          </button>
          <div className="ticket-foot">
            <span>
              No. {order.id}, {money(orderTotal(order))}
            </span>
            {step.status !== 'ready' && (
              <button type="button" className="quiet" onClick={() => setAsking(true)}>
                Can’t make it
              </button>
            )}
          </div>
        </>
      )}
    </article>
  )
}

const SHOWN = 30

function Finished({ onBack }: { onBack: () => void }) {
  const { data, error, reload, change } = useList<Order>('/orders', '?state=finished')
  const [find, setFind] = useState('')
  if (!data) return error ? <Problem text={error} retry={reload} /> : <Loading />

  const words = find.trim().toLowerCase()
  const found = data.filter(
    (order) =>
      (order.status === 'done' || order.status === 'refused') &&
      `${order.id} ${order.where} ${order.lines.map((line) => line.name).join(' ')}`.toLowerCase().includes(words),
  )
  return (
    <>
      <div className="tools">
        <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Order number, table or dish" aria-label="Search finished orders" />
        <p>
          {found.length > SHOWN ? `The latest ${SHOWN} of ${found.length} orders. Search to see older ones.` : `${found.length} ${found.length === 1 ? 'order' : 'orders'}`}
        </p>
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>No.</th>
              <th>Where</th>
              <th>What</th>
              <th className="number">Total</th>
              <th>
                <span className="hidden">Change</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {found.slice(0, SHOWN).map((order) => (
              <tr key={order.id}>
                <td>{clockTime(order.placedAt)}</td>
                <td>{order.id}</td>
                <td>{order.where}</td>
                <td>
                  {order.lines.map((line) => `${line.qty} ${line.name}`).join(', ')}
                  {order.status === 'refused' && <strong className="refused">Refused: {order.reason}</strong>}
                </td>
                <td className="number">{money(orderTotal(order))}</td>
                <td className="number">
                  <button
                    type="button"
                    className="small"
                    aria-label={`Bring back order ${order.id}`}
                    onClick={() => void change(order, { status: 'ready' }, `Order ${order.id} is back under Ready.`).then(onBack)}
                  >
                    Bring back
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!found.length && <p className="none">No finished order matches “{find}”.</p>}
      </div>
    </>
  )
}
