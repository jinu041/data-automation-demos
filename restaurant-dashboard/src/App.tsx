import { useEffect, useState } from 'react'
import { useList } from './api.ts'
import { DEMO, now } from './clock.ts'
import { demo } from './demoServer.ts'
import { TIME_ZONE, clockTime } from './logic.ts'
import { Menu } from './Menu.tsx'
import { Orders } from './Orders.tsx'
import { Choice } from './parts.tsx'
import { Sales } from './Sales.tsx'
import { Staff } from './Staff.tsx'
import type { Order } from './types.ts'

const PAGES = { orders: 'Orders', menu: 'Menu', sales: 'Sales', staff: 'Staff' }
type Page = keyof typeof PAGES

function pageFromAddress(): Page {
  const name = location.hash.slice(1)
  return name in PAGES ? (name as Page) : 'orders'
}

export function App() {
  const [page, setPage] = useState(pageFromAddress)
  const [time, setTime] = useState(now)
  const orders = useList<Order>('/orders', '?state=open', 10_000)
  const waiting = orders.data?.filter((order) => order.status === 'new').length ?? 0

  useEffect(() => {
    const follow = () => {
      setPage(pageFromAddress())
      scrollTo(0, 0)
    }
    const tick = setInterval(() => setTime(now()), 5_000)
    addEventListener('hashchange', follow)
    return () => {
      clearInterval(tick)
      removeEventListener('hashchange', follow)
    }
  }, [])

  useEffect(() => {
    document.title = `${waiting ? `(${waiting}) ` : ''}${PAGES[page]} · Kusina Maliwalas`
  }, [page, waiting])

  return (
    <>
      {DEMO && <DemoStrip onChange={orders.reload} />}
      <header className="top">
        <p className="brand">
          Kusina Maliwalas
          <span>
            {new Date(time).toLocaleDateString('en-GB', { weekday: 'long', timeZone: TIME_ZONE })} {clockTime(time)}
          </span>
        </p>
        <nav aria-label="Main">
          {(Object.keys(PAGES) as Page[]).map((name) => (
            <a key={name} href={`#${name}`} aria-current={name === page ? 'page' : undefined}>
              {PAGES[name]}
              {name === 'orders' && waiting > 0 && <b>{waiting} new</b>}
            </a>
          ))}
        </nav>
      </header>
      {page === 'orders' && <Orders list={orders} time={time} />}
      {page === 'menu' && <Menu />}
      {page === 'sales' && <Sales />}
      {page === 'staff' && <Staff />}
    </>
  )
}

function DemoStrip({ onChange }: { onChange: () => void }) {
  const [connection, setConnection] = useState(demo.connection)
  return (
    <div className="demo">
      <p>Demo with invented data. See what staff see when the connection is bad:</p>
      <Choice
        label="Connection"
        options={{ normal: 'Normal', slow: 'Slow', offline: 'Offline' }}
        value={connection}
        onChange={(next) => {
          demo.connection = next
          setConnection(next)
          onChange()
        }}
      />
    </div>
  )
}
