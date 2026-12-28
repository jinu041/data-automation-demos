import { useCallback, useEffect, useRef, useState } from 'react'
import { API_URL, DEMO, now } from './clock.ts'
import { demoServer } from './demoServer.ts'
import { useSay } from './Toasts.tsx'

/** Every request goes through here. Failures come back as one sentence a manager can read. */
export async function api<T>(method: 'GET' | 'POST' | 'PATCH', path: string, body?: object): Promise<T> {
  let response: Response
  try {
    response = DEMO
      ? await demoServer(method, path, body)
      : await fetch(API_URL + path, {
          method,
          credentials: 'include',
          headers: body && { 'Content-Type': 'application/json' },
          body: body && JSON.stringify(body),
        })
  } catch {
    throw new Error('No connection.')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(data?.message ?? 'The server had a problem.')
  return data
}

/** Loads a path, and again every `everyMs`. Old data stays on screen when a later load fails. */
export function useLoad<T>(path: string, everyMs = 0) {
  const [data, setData] = useState<T>()
  const [error, setError] = useState('')
  const [loadedAt, setLoadedAt] = useState(0)
  const latest = useRef(0)

  const reload = useCallback(async () => {
    const call = ++latest.current
    try {
      const fresh = await api<T>('GET', path)
      if (call !== latest.current) return
      setData(fresh)
      setError('')
      setLoadedAt(now())
    } catch (e) {
      if (call === latest.current) setError((e as Error).message)
    }
  }, [path])

  useEffect(() => {
    void reload()
    if (!everyMs) return
    const timer = setInterval(reload, everyMs)
    return () => clearInterval(timer)
  }, [reload, everyMs])

  /** Ignores a load that is still on its way, because it may show the state from before a change. */
  const dropLoads = () => void latest.current++

  return { data, setData, error, loadedAt, reload, dropLoads }
}

interface Also {
  path: string
  on: object
  off: object
}

/** A list from the API whose items change at once on screen, can be undone, and go back when the save fails. */
export function useList<T extends { id: number }>(path: string, query = '', everyMs = 0) {
  const say = useSay()
  const list = useLoad<T[]>(path + query, everyMs)

  async function change(item: T, next: Partial<T>, done: string, also?: Also, undoing = false) {
    const old = Object.fromEntries(Object.keys(next).map((key) => [key, item[key as keyof T]])) as Partial<T>
    const show = (part: Partial<T>) => list.setData((all) => all?.map((x) => (x.id === item.id ? { ...x, ...part } : x)))
    list.dropLoads()
    show(next)
    try {
      await api('PATCH', `${path}/${item.id}`, next)
      if (also) await api('PATCH', also.path, also.on)
      list.dropLoads()
      if (undoing) {
        say({ text: 'Undone.' })
        await list.reload()
      } else {
        const back = also && { path: also.path, on: also.off, off: also.on }
        say({ text: done, action: { label: 'Undo', run: () => void change({ ...item, ...next }, old, '', back, true) } })
      }
      return true
    } catch (e) {
      list.dropLoads()
      show(old)
      say({
        text: `${(e as Error).message} Nothing was changed.`,
        bad: true,
        action: { label: 'Try again', run: () => void change(item, next, done, also, undoing) },
      })
      return false
    }
  }

  return { ...list, change }
}
