import { useState, type FormEvent } from 'react'
import { api, useList } from './api.ts'
import { checkStaff, isLastOwner } from './logic.ts'
import { Field, Loading, Problem } from './parts.tsx'
import { useSay } from './Toasts.tsx'
import type { Role, StaffMember } from './types.ts'

const ROLES: Record<Role, string> = {
  Owner: 'Everything, also staff accounts',
  Manager: 'Orders, menu and sales',
  Kitchen: 'Orders, and marking dishes sold out',
  Floor: 'Orders only',
}

export function Staff() {
  const { data, error, reload, change, setData } = useList<StaffMember>('/staff')
  const [adding, setAdding] = useState(false)
  if (!data) return <main>{error ? <Problem text={error} retry={reload} /> : <Loading />}</main>

  return (
    <main>
      <div className="head">
        <h1>Staff</h1>
        <p>Who can sign in, and what they can open. Switching someone off keeps their name on old orders.</p>
        {!adding && (
          <button type="button" className="go" onClick={() => setAdding(true)}>
            Add a person
          </button>
        )}
      </div>
      {adding && <AddPerson staff={data} onAdded={(person) => setData((all) => [...(all ?? []), person])} onClose={() => setAdding(false)} />}
      <ul className="people">
        {data.map((person) => {
          const locked = isLastOwner(person, data)
          return (
            <li key={person.id} className={person.active ? undefined : 'off'}>
              <div className="who">
                <strong>{person.name}</strong>
                <span>{person.email}</span>
              </div>
              <div className="role">
                <select
                  aria-label={`Role of ${person.name}`}
                  value={person.role}
                  disabled={locked || !person.active}
                  onChange={(e) => {
                    const role = e.target.value as Role
                    void change(person, { role }, `${person.name} is now ${role}.`)
                  }}
                >
                  {Object.keys(ROLES).map((role) => (
                    <option key={role}>{role}</option>
                  ))}
                </select>
                <span>{locked ? 'The only owner. Make someone else an owner first.' : ROLES[person.role]}</span>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={person.active}
                aria-label={`${person.name} can sign in`}
                className="toggle"
                disabled={locked}
                onClick={() =>
                  void change(person, { active: !person.active }, person.active ? `${person.name} can no longer sign in.` : `${person.name} can sign in again.`)
                }
              >
                <i />
                {person.active ? 'Can sign in' : 'Switched off'}
              </button>
            </li>
          )
        })}
      </ul>
    </main>
  )
}

function AddPerson({ staff, onAdded, onClose }: { staff: StaffMember[]; onAdded: (person: StaffMember) => void; onClose: () => void }) {
  const say = useSay()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<Role>('Floor')
  const [errors, setErrors] = useState<ReturnType<typeof checkStaff>>({})
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const found = checkStaff(name, email, staff)
    setErrors(found)
    if (found.name || found.email) return document.getElementById(found.name ? 'person-name' : 'person-email')?.focus()
    setSaving(true)
    try {
      const person = await api<StaffMember>('POST', '/staff', { name: name.trim(), email: email.trim(), role })
      onAdded(person)
      say({ text: `${person.name} can now sign in as ${person.role}.` })
      onClose()
    } catch (e) {
      say({ text: `${(e as Error).message} The account is not saved. What you typed is still here.`, bad: true })
      setSaving(false)
    }
  }

  return (
    <form className="add" onSubmit={submit} noValidate>
      <Field id="person-name" label="Name" value={name} onChange={setName} error={errors.name} />
      <Field id="person-email" label="Email" value={email} onChange={setEmail} error={errors.email} type="email" inputMode="email" />
      <div className="field">
        <label htmlFor="person-role">Role</label>
        <select id="person-role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
          {Object.keys(ROLES).map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <p className="hint">{ROLES[role]}</p>
      </div>
      <div className="add-buttons">
        <button type="submit" className="go" disabled={saving}>
          {saving ? 'Saving' : 'Add'}
        </button>
        <button type="button" className="quiet" onClick={onClose}>
          Close
        </button>
      </div>
    </form>
  )
}
