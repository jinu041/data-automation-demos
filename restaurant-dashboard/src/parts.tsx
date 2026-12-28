import type { ReactNode } from 'react'

export const Loading = () => (
  <div className="loading" aria-busy="true">
    <span className="hidden">Loading</span>
    <i />
    <i />
    <i />
  </div>
)

export const Problem = ({ text, retry }: { text: string; retry: () => void }) => (
  <div className="problem" role="alert">
    <p>{text} This page could not be loaded.</p>
    <button type="button" className="go" onClick={retry}>
      Try again
    </button>
  </div>
)

interface FieldProps {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  type?: string
  inputMode?: 'decimal' | 'email'
  placeholder?: string
}

export const Field = ({ id, label, value, onChange, error, ...input }: FieldProps) => (
  <div className="field">
    <label htmlFor={id}>{label}</label>
    <input
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      aria-invalid={!!error}
      aria-describedby={error ? `${id}-error` : undefined}
      autoComplete="off"
      {...input}
    />
    {error && (
      <p className="error" id={`${id}-error`}>
        {error}
      </p>
    )}
  </div>
)

/** A few choices, one of them on. */
export function Choice<K extends string>(props: { label: string; options: Record<K, ReactNode>; value: K; onChange: (key: K) => void }) {
  return (
    <div className="choice" role="group" aria-label={props.label}>
      {(Object.keys(props.options) as K[]).map((key) => (
        <button key={key} type="button" aria-pressed={key === props.value} onClick={() => props.onChange(key)}>
          {props.options[key]}
        </button>
      ))}
    </div>
  )
}
