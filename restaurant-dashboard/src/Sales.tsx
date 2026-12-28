import { useState } from 'react'
import { useLoad } from './api.ts'
import { compare, money, roundUp } from './logic.ts'
import { Choice, Loading, Problem } from './parts.tsx'
import type { Sales as SalesData, SalesRange } from './types.ts'

export function Sales() {
  const [range, setRange] = useState<SalesRange>('today')
  return (
    <main>
      <div className="head">
        <h1>Sales</h1>
        <p>Orders that were handed over. Refused orders do not count.</p>
        <Choice label="Period" options={{ today: 'Today', week: '7 days', month: '30 days' }} value={range} onChange={setRange} />
      </div>
      <Period key={range} range={range} />
    </main>
  )
}

function Period({ range }: { range: SalesRange }) {
  const { data, error, reload } = useLoad<SalesData>(`/sales?range=${range}`)
  const [table, setTable] = useState(false)
  if (!data) return error ? <Problem text={error} retry={reload} /> : <Loading />

  const { before } = data
  const average = data.orders ? Math.round(data.total / data.orders / 100) * 100 : 0
  const averageBefore = before.orders ? Math.round(before.total / before.orders / 100) * 100 : 0
  const tiles = [
    ['Sales', money(data.total), compare(data.total, before.total), money(before.total)],
    ['Orders', String(data.orders), compare(data.orders, before.orders), String(before.orders)],
    ['Average order', money(average), compare(average, averageBefore), money(averageBefore)],
  ]
  const by = range === 'today' ? 'hour' : 'day'
  return (
    <>
      <dl className="tiles">
        {tiles.map(([name, value, change, old]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
            {change && (
              <dd className="versus">
                {change} {before.name} ({old})
              </dd>
            )}
          </div>
        ))}
      </dl>
      <section className="panel">
        <div className="panel-head">
          <h2>Sales by {by}</h2>
          <button type="button" className="small" aria-pressed={table} onClick={() => setTable(!table)}>
            {table ? 'Show the chart' : 'Show the numbers'}
          </button>
        </div>
        {table ? (
          <div className="table">
            <table>
              <thead>
                <tr>
                  <th>{by === 'hour' ? 'Hour' : 'Day'}</th>
                  <th className="number">Orders</th>
                  <th className="number">Sales</th>
                </tr>
              </thead>
              <tbody>
                {data.bars
                  .filter((bar) => !bar.ahead)
                  .map((bar) => (
                    <tr key={bar.name}>
                      <td>{bar.name}</td>
                      <td className="number">{bar.orders}</td>
                      <td className="number">{money(bar.total)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Chart bars={data.bars} by={by} />
        )}
      </section>
      <section className="panel">
        <h2>What brought in the most</h2>
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Dish</th>
                <th className="number">Sold</th>
                <th className="number">Sales</th>
              </tr>
            </thead>
            <tbody>
              {data.top.map((dish) => (
                <tr key={dish.name}>
                  <td>{dish.name}</td>
                  <td className="number">{dish.qty}</td>
                  <td className="number">{money(dish.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}

function Chart({ bars, by }: { bars: SalesData['bars']; by: string }) {
  const [at, setAt] = useState<number>()
  const best = bars.reduce((top, bar) => (bar.total > top.total ? bar : top))
  const top = roundUp(best.total)
  return (
    <div
      className={bars.length > 20 ? 'chart many' : 'chart'}
      role="img"
      aria-label={`Sales by ${by}. The best ${by} was ${best.name} with ${money(best.total)}. “Show the numbers” gives the same as a table.`}
      onPointerLeave={() => setAt(undefined)}
    >
      <div className="lines" aria-hidden="true">
        {[top, top / 2, 0].map((value) => (
          <span key={value}>{money(value)}</span>
        ))}
      </div>
      <div className="bars" aria-hidden="true">
        {bars.map((bar, i) => (
          <div key={bar.name} className={i === at ? 'bar on' : 'bar'} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
            <div className="plot">
              {bar === best && at === undefined && <span className="cap" style={{ bottom: `${(bar.total / top) * 100}%` }}>{money(bar.total)}</span>}
              <i style={{ height: `${(bar.total / top) * 100}%` }} />
              {i === at && (
                <div className={i > bars.length / 2 ? 'tip left' : 'tip'}>
                  <strong>{bar.ahead ? 'Still to come' : money(bar.total)}</strong>
                  <span>{bar.name}</span>
                  {!bar.ahead && <span>{bar.orders} orders</span>}
                </div>
              )}
            </div>
            <small>{bar.label}</small>
          </div>
        ))}
      </div>
    </div>
  )
}
