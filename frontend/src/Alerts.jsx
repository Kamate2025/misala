import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useResource } from './api'
import { Field, Notice, Page, Resource } from './ui'

const places = value => value.split(/[,\n]/).map(item => item.trim()).filter(Boolean)

function PreferencesForm({ initial, categories, reload }) {
  const [enabled, setEnabled] = useState(initial.enabled)
  const [selected, setSelected] = useState(initial.categories)
  const [locations, setLocations] = useState(initial.locations.join(', '))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/alerts/', {
        method: 'PUT',
        data: { enabled, categories: selected, locations: places(locations) },
      })
      reload()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <form className="panel form" onSubmit={save}>
    <p>Get a daily email about newly published opportunities. Choose categories, locations, or both. A CV is not required.</p>
    <fieldset><legend>Opportunity categories</legend>
      {categories.map(category => <label key={category.id}>
        <input type="checkbox" checked={selected.includes(category.id)}
          onChange={event => setSelected(event.target.checked
            ? [...selected, category.id]
            : selected.filter(id => id !== category.id))} /> {category.name}
      </label>)}
      {!categories.length && <p>No categories are available yet.</p>}
    </fieldset>
    <Field label="Locations (comma-separated)">
      <textarea rows={3} maxLength={5000} value={locations} onChange={event => setLocations(event.target.value)} />
    </Field>
    <label><input type="checkbox" checked={enabled} onChange={event => setEnabled(event.target.checked)} />
      Receive daily email alerts</label>
    {initial.enabled && <p>Preferences are active. Next scheduled digest: {new Date(initial.next_due).toLocaleString()}.</p>}
    <Notice error={error} />
    <button className="btn btn--gold" disabled={busy}>{enabled ? 'Save alert preferences' : 'Turn off email alerts'}</button>
  </form>
}

export function AlertPreferences() {
  const preferences = useResource('/alerts/')
  const categories = useResource('/categories/')
  return <Page title="Email Alerts" back={['/dashboard', 'Dashboard']}>
    <Resource state={preferences}>{data => <Resource state={categories}>{items =>
      <PreferencesForm key={JSON.stringify(data)} initial={data} categories={items} reload={preferences.reload} />
    }</Resource>}</Resource>
    <p>You can also turn off alerts using the unsubscribe link in any MISALA digest.</p>
  </Page>
}

export function Unsubscribe() {
  const key = window.location.hash.slice(1)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function unsubscribe() {
    setBusy(true)
    setError('')
    try {
      const result = await api('/alerts/unsubscribe/', { method: 'POST', data: { key } })
      setMessage(result.detail)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <Page title="Email alert unsubscribe" narrow>
    <div className="panel">
      {message
        ? <p role="status">{message}</p>
        : key
          ? <><p>Confirm that you want to stop MISALA opportunity digest emails.</p>
            <button className="btn btn--gold" disabled={busy} onClick={unsubscribe}>Unsubscribe from email alerts</button></>
          : <p>This unsubscribe link is incomplete. You can manage alerts from <Link to="/alerts">Email Alerts</Link>.</p>}
      <Notice error={error} />
    </div>
  </Page>
}
