import { useState, type FormEvent } from 'react'
import { api, useList } from './api.ts'
import { checkDish, money, oddPrice, parsePrice } from './logic.ts'
import { Choice, Field, Loading, Problem } from './parts.tsx'
import { useSay } from './Toasts.tsx'
import type { Dish } from './types.ts'

export function Menu() {
  const { data, error, reload, change, setData } = useList<Dish>('/menu')
  const [find, setFind] = useState('')
  const [show, setShow] = useState<'all' | 'soldOut'>('all')
  const [adding, setAdding] = useState(false)

  if (!data) return <main>{error ? <Problem text={error} retry={reload} /> : <Loading />}</main>

  const soldOut = data.filter((dish) => dish.soldOut).length
  const words = find.trim().toLowerCase()
  const found = data.filter((dish) => dish.name.toLowerCase().includes(words) && (show === 'all' || dish.soldOut))
  const categories = [...new Set(data.map((dish) => dish.category))]

  return (
    <main>
      <div className="head">
        <h1>Menu</h1>
        <p>Tap a price to change it. Sold out dishes stay here and come back with one tap.</p>
        {!adding && (
          <button type="button" className="go" onClick={() => setAdding(true)}>
            Add a dish
          </button>
        )}
      </div>
      {adding && (
        <AddDish menu={data} categories={categories} onAdded={(dish) => setData((all) => [...(all ?? []), dish])} onClose={() => setAdding(false)} />
      )}
      <div className="tools">
        <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a dish" aria-label="Find a dish" />
        <Choice label="Which dishes" options={{ all: 'All dishes', soldOut: `Sold out (${soldOut})` }} value={show} onChange={setShow} />
      </div>
      <div className="groups">
        {categories.map((category) => {
          const dishes = found.filter((dish) => dish.category === category)
          return (
            dishes.length > 0 && (
              <section key={category} className="group">
                <h2>{category}</h2>
                <ul>
                  {dishes.map((dish) => (
                    <li key={dish.id} className={dish.soldOut ? 'dish off' : 'dish'}>
                      <span className="dish-name">{dish.name}</span>
                      <Price dish={dish} save={(price) => void change(dish, { price }, `${dish.name} now costs ${money(price)}.`)} />
                      <button
                        type="button"
                        role="switch"
                        aria-checked={!dish.soldOut}
                        aria-label={`${dish.name} is available`}
                        className="toggle"
                        onClick={() =>
                          void change(dish, { soldOut: !dish.soldOut }, dish.soldOut ? `${dish.name} is available again.` : `${dish.name} is sold out.`)
                        }
                      >
                        <i />
                        {dish.soldOut ? 'Sold out' : 'Available'}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )
          )
        })}
      </div>
      {!found.length && <p className="none">{words ? `No dish matches “${find}”.` : 'Nothing is sold out.'}</p>}
    </main>
  )
}

function Price({ dish, save }: { dish: Dish; save: (price: number) => void }) {
  const [text, setText] = useState<string>()
  const [message, setMessage] = useState<{ text: string; sure?: boolean }>()

  if (text === undefined)
    return (
      <button type="button" className="price" aria-label={`Change the price of ${dish.name}, now ${money(dish.price)}`} onClick={() => setText(String(dish.price / 100))}>
        {money(dish.price)}
      </button>
    )

  const close = () => {
    setText(undefined)
    setMessage(undefined)
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    const price = parsePrice(text!)
    if (typeof price === 'string') return setMessage({ text: price })
    const odd = oddPrice(dish.price, price)
    if (odd && !message?.sure) return setMessage({ text: odd, sure: true })
    close()
    if (price !== dish.price) save(price)
  }
  return (
    <form className="price-form" onSubmit={submit} onKeyDown={(e) => e.key === 'Escape' && close()}>
      <input
        autoFocus
        onFocus={(e) => e.target.select()}
        inputMode="decimal"
        aria-label={`New price of ${dish.name} in pesos`}
        aria-invalid={!!message && !message.sure}
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          setMessage(undefined)
        }}
      />
      <button type="submit" className="go">
        {message?.sure ? 'Yes, save' : 'Save'}
      </button>
      <button type="button" className="quiet" onClick={close}>
        Cancel
      </button>
      {message && (
        <p className="error" role="alert">
          {message.text}
        </p>
      )}
    </form>
  )
}

interface AddDishProps {
  menu: Dish[]
  categories: string[]
  onAdded: (dish: Dish) => void
  onClose: () => void
}

function AddDish({ menu, categories, onAdded, onClose }: AddDishProps) {
  const say = useSay()
  const [name, setName] = useState('')
  const [price, setPrice] = useState('')
  const [category, setCategory] = useState(categories[0] ?? 'Mains')
  const [errors, setErrors] = useState<ReturnType<typeof checkDish>>({})
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const found = checkDish(name, price, menu)
    setErrors(found)
    if (found.name || found.price) return document.getElementById(found.name ? 'dish-name' : 'dish-price')?.focus()
    setSaving(true)
    try {
      const dish = await api<Dish>('POST', '/menu', { name: name.trim(), category, price: parsePrice(price) })
      onAdded(dish)
      say({ text: `${dish.name} is on the menu.` })
      setName('')
      setPrice('')
      document.getElementById('dish-name')?.focus()
    } catch (e) {
      say({ text: `${(e as Error).message} The dish is not saved. What you typed is still here.`, bad: true })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="add" onSubmit={submit} noValidate>
      <Field id="dish-name" label="Name" value={name} onChange={setName} error={errors.name} />
      <div className="field">
        <label htmlFor="dish-category">Where on the menu</label>
        <select id="dish-category" value={category} onChange={(e) => setCategory(e.target.value)}>
          {categories.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </div>
      <Field id="dish-price" label="Price in pesos" value={price} onChange={setPrice} error={errors.price} inputMode="decimal" />
      <div className="add-buttons">
        <button type="submit" className="go" disabled={saving}>
          {saving ? 'Saving' : 'Add to the menu'}
        </button>
        <button type="button" className="quiet" onClick={onClose}>
          Close
        </button>
      </div>
    </form>
  )
}
