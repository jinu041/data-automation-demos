import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'

export interface Toast {
  text: string
  bad?: boolean
  action?: { label: string; run: () => void }
}

const Say = createContext<(toast: Toast) => void>(() => {})
export const useSay = () => useContext(Say)

/** One short message at the bottom of the screen, with Undo or Try again. */
export function Toasts({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast>()
  const say = useCallback((next: Toast) => setToast({ ...next }), [])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(undefined), toast.bad ? 15_000 : 8_000)
    return () => clearTimeout(timer)
  }, [toast])

  return (
    <Say value={say}>
      {children}
      <div className="toast-place" role="status">
        {toast && (
          <div className={toast.bad ? 'toast bad' : 'toast'}>
            <span>{toast.text}</span>
            {toast.action && (
              <button
                type="button"
                onClick={() => {
                  setToast(undefined)
                  toast.action?.run()
                }}
              >
                {toast.action.label}
              </button>
            )}
          </div>
        )}
      </div>
    </Say>
  )
}
