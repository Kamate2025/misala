import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, useResource } from './api'
import { Field, Notice, Page, Pagination, Resource } from './ui'

const home = ['/manage', 'Admin dashboard']
const statuses = { draft: 'Draft', pending_review: 'Pending review', published: 'Published', rejected: 'Rejected', expired: 'Expired' }
const actions = { submit: 'Submit for review', approve: 'Approve and publish', reject: 'Reject',
  revise: 'Return to draft', expire: 'Expire listing', publish: 'Publish listing' }
const kinds = { website: 'Official website', rss: 'RSS / Atom feed', api: 'Authorized API', facebook: 'Facebook', linkedin: 'LinkedIn' }
const editPath = id => '/manage/opportunities/' + id

export function Categories() {
  const categories = useResource('/manage/categories/')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function add(event) {
    event.preventDefault()
    const form = event.currentTarget
    setError(''); setBusy(true)
    try {
      await api('/manage/categories/', { method: 'POST', data: new FormData(form) })
      form.reset(); categories.reload()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <Page title="Categories" back={home}>
    <form className="panel filters" onSubmit={add}>
      <Field label="Category name" name="name" maxLength={120} required /><button disabled={busy} className="btn btn--gold">Add category</button>
    </form>
    <Notice error={error} />
    <Resource state={categories}>{items => items.length
      ? <ul className="record-list">{items.map(c => <li key={c.id}>{c.name}</li>)}</ul>
      : <p>No categories yet.</p>}</Resource>
  </Page>
}

function SourceForm({ source, onSave, cancel }) {
  const [kind, setKind] = useState(source?.kind || 'website')
  const [method, setMethod] = useState(source?.method || 'manual')
  const categories = useResource('/manage/categories/')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const social = kind === 'facebook' || kind === 'linkedin'
  const automatedAvailable = kind === 'rss' && !social
  function changeKind(value) {
    setKind(value)
    if (value !== 'rss') setMethod('manual')
  }
  async function save(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    data.kind = kind; data.method = automatedAvailable ? method : 'manual'
    data.enabled = !!data.enabled; data.review_required = !!data.review_required
    data.schedule_enabled = automatedAvailable && method === 'automated' && !!data.schedule_enabled
    data.default_category ||= null
    setBusy(true); setError('')
    try {
      const path = source ? '/manage/sources/' + source.id + '/' : '/manage/sources/'
      await api(path, { method: source ? 'PATCH' : 'POST', data })
      onSave()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form className="panel form" onSubmit={save}>
    <h2>{source ? 'Edit source' : 'Add source'}</h2>
    <Field label="Source name" name="name" defaultValue={source?.name} maxLength={180} required />
    <Field label="Source URL" name="url" type="url" defaultValue={source?.url} required />
    <Field label="Source type"><select value={kind} onChange={e => changeKind(e.target.value)}>
      {Object.entries(kinds).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></Field>
    <Field label="Collection method"><select value={automatedAvailable ? method : 'manual'} disabled={!automatedAvailable} onChange={e => setMethod(e.target.value)}>
      <option value="manual">Manual discovery</option><option value="automated">Automated RSS import</option>
    </select></Field>
    {automatedAvailable && method === 'automated' && <>
      <label><input type="checkbox" name="schedule_enabled" defaultChecked={source?.schedule_enabled ?? false} /> Schedule imports every six hours</label>
      <Field label="Default opportunity category"><select name="default_category" defaultValue={source?.default_category || ''}>
        <option value="">No default category</option>{(categories.data || []).map(category =>
          <option key={category.id} value={category.id}>{category.name}</option>)}
      </select></Field>
    </>}
    <label><input type="checkbox" name="enabled" defaultChecked={source?.enabled ?? true} /> Enabled</label>
    <label><input type="checkbox" name="review_required" defaultChecked={source?.review_required ?? true} /> Require review before publication</label>
    <Notice error={error} />
    <div className="actions"><button className="btn btn--gold" disabled={busy}>Save source</button>
      <button type="button" onClick={cancel}>Cancel</button></div>
  </form>
}

function SourceRuns({ source }) {
  const state = useResource(`/manage/sources/${source.id}/runs/`)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const latest = state.data?.runs?.[0]
  const running = latest && ['queued', 'running'].includes(latest.status)

  useEffect(() => {
    if (!running) return
    const timer = setTimeout(state.reload, 2500)
    return () => clearTimeout(timer)
  }, [running, state.reload])

  async function run() {
    setBusy(true)
    setError('')
    try {
      await api(`/manage/sources/${source.id}/runs/`, { method: 'POST' })
      state.reload()
    } catch (err) {
      setError(err.message)
      state.reload()
    } finally {
      setBusy(false)
    }
  }

  if (!source.adapter) return <p>Manual discovery only; no scheduled import adapter is available.</p>
  return <section className="source-runs">
    <div className="actions"><button disabled={busy || running} onClick={run}>Run Import</button>
      {source.schedule_enabled && <span>Scheduled every six hours</span>}</div>
    <Notice error={error} />
    <Resource state={state}>{data => <>
      {data.runs.map(item => <article key={item.id}>
        <strong>{item.status === 'completed' ? 'Completed' : item.status === 'running' ? 'Running' : item.status === 'queued' ? 'Queued' : 'Failed'}</strong>
        <span> · {item.finished_at ? new Date(item.finished_at).toLocaleString() : new Date(item.requested_at).toLocaleString()}</span>
        <p>New {item.new} · Updated {item.updated} · Skipped {item.skipped} · Failed {item.failed}</p>
        {item.message && <p>{item.message}</p>}
      </article>)}
      {!data.runs.length && <p>No import runs yet.</p>}
    </>}</Resource>
  </section>
}

export function Sources() {
  const sources = useResource('/manage/sources/')
  const [editing, setEditing] = useState(null)
  return <Page title="Source registry" back={home}>
    {editing ? <SourceForm key={editing.id || 'new'} source={editing.id ? editing : null}
      cancel={() => setEditing(null)} onSave={() => { setEditing(null); sources.reload() }} />
      : <button className="btn btn--gold" onClick={() => setEditing({})}>Add source</button>}
    <Resource state={sources}>{items => items.length ? <ul className="record-list">
      {items.map(source => <li key={source.id}><div><strong>{source.name}</strong>
        <p>{kinds[source.kind]} · {source.method === 'manual' ? 'Manual discovery' : source.adapter || 'No working adapter'} · {source.enabled ? 'Enabled' : 'Disabled'}
          {' · '}{source.review_required ? 'Review required' : 'Direct publication allowed'}</p>
        <a href={source.url} target="_blank" rel="noreferrer">Source website</a></div>
        <button onClick={() => setEditing(source)}>Edit source</button></li>)}
    </ul> : <p>No sources yet.</p>}</Resource>
    <Resource state={sources}>{items => items.filter(source => source.adapter).map(source =>
      <article className="panel" key={source.id}><h2>{source.name} imports</h2><SourceRuns source={source} /></article>)}</Resource>
  </Page>
}

export function ManagementList({ queue = false }) {
  const [params, setParams] = useSearchParams()
  const query = new URLSearchParams(params)
  if (queue) query.set('status', 'pending_review')
  const rows = useResource('/manage/opportunities/?' + query)
  return <Page title={queue ? 'Review queue' : 'Manage opportunities'} back={home}>
    {!queue && <div className="actions">
      <Link className="btn btn--gold" to="/manage/opportunities/new">Create draft</Link>
      <Field label="Status"><select value={params.get('status') || ''} onChange={e => setParams(e.target.value ? { status: e.target.value } : {})}>
        <option value="">All statuses</option>{Object.entries(statuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select></Field>
    </div>}
    <Resource state={rows}>{data => <>
      {data.results.length ? <ul className="record-list">{data.results.map(item =>
        <li key={item.id}><div><Link to={editPath(item.id)}>{item.title}</Link><p>{item.organization}</p></div>
          <span>{statuses[item.status]}</span></li>)}</ul> : <p>{queue ? 'No opportunities awaiting review.' : 'No opportunities in this view.'}</p>}
      <Pagination data={data} />
    </>}</Resource>
  </Page>
}

function ListingForm({ row = {}, onSave }) {
  const categories = useResource('/manage/categories/')
  const sources = useResource('/manage/sources/')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function save(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    data.source ||= null; data.deadline ||= null
    setBusy(true); setError('')
    try {
      const result = await api(row.id ? editPath(row.id) + '/' : '/manage/opportunities/', { method: row.id ? 'PATCH' : 'POST', data })
      onSave(result)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <Resource state={categories}>{groups => <Resource state={sources}>{registry =>
    <form className="panel form" onSubmit={save}>
      {!groups.length && <p>Create a <Link to="/manage/categories">category</Link> before saving a draft.</p>}
      <Field label="Title" name="title" defaultValue={row.title} maxLength={240} required />
      <div className="form-row">
        <Field label="Organization" name="organization" defaultValue={row.organization} maxLength={200} required />
        <Field label="Category"><select name="category" required defaultValue={row.category || ''}>
          <option value="">Select a category</option>{groups.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select></Field>
      </div>
      <Field label="Description"><textarea name="description" rows={6} defaultValue={row.description} required /></Field>
      <Field label="Verified official Apply URL" type="url" name="application_url" defaultValue={row.application_url} required />
      <Field label="Original announcement URL (optional)" type="url" name="announcement_url" defaultValue={row.announcement_url} />
      <Field label="Curated source (optional)"><select name="source" defaultValue={row.source || ''}>
        <option value="">Manual entry without a source</option>{registry.filter(s => s.enabled || s.id === row.source).map(s =>
          <option key={s.id} value={s.id}>{s.name}{s.enabled ? '' : ' (disabled)'}</option>)}
      </select></Field>
      <div className="form-row">
        <Field label="Deadline (optional)" type="date" name="deadline" defaultValue={row.deadline || ''} />
        <Field label="Location (optional)" name="location" defaultValue={row.location} maxLength={200} />
      </div>
      <Field label="Eligibility (optional)"><textarea name="eligibility" rows={3} defaultValue={row.eligibility} /></Field>
      <Notice error={error} /><button className="btn btn--gold" disabled={busy || !groups.length}>Save draft</button>
    </form>
  }</Resource>}</Resource>
}

export function NewListing() {
  const navigate = useNavigate()
  return <Page title="Create draft" back={['/manage/opportunities', 'Manage opportunities']}>
    <ListingForm onSave={item => navigate(editPath(item.id), { replace: true })} />
  </Page>
}

export function EditorialDetail() {
  const { id } = useParams()
  const state = useResource(editPath(id) + '/')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false)
  async function transition(action) {
    setBusy(true); setError('')
    try {
      await api(editPath(id) + '/' + action + '/', { method: 'POST' })
      state.reload()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <Page title="Listing management" back={['/manage/opportunities', 'Manage opportunities']}>
    <Resource state={state}>{row => <>
      <div className="panel listing"><p className="kicker">{statuses[row.status]}</p><h2>{row.title}</h2>
        <p>{row.organization} · {row.category_name}</p>
        {row.location && <p>{row.location}</p>}<p>{row.deadline ? 'Deadline ' + row.deadline : 'Deadline not stated'}</p>
        <p className="prose">{row.description}</p>{row.eligibility && <p className="prose">Eligibility · {row.eligibility}</p>}
        <dl className="facts"><dt>Official application URL</dt><dd><a href={row.application_url} target="_blank" rel="noreferrer">{row.application_url}</a></dd>
          <dt>Original announcement URL</dt><dd>{row.announcement_url
            ? <a href={row.announcement_url} target="_blank" rel="noreferrer">{row.announcement_url}</a> : 'Not supplied'}</dd></dl>
        {row.reviewed_at && <p>Last reviewed by {row.reviewer} · {new Date(row.reviewed_at).toLocaleString()}</p>}
        <Notice error={error} />
        {!editing && <div className="actions">
          {row.status === 'draft' && <button onClick={() => setEditing(true)}>Edit draft</button>}
          {row.actions.map(action => <button disabled={busy} key={action} onClick={() => transition(action)}>{actions[action]}</button>)}
          {row.status === 'published' && <Link to={'/opportunities/' + id}>Public listing</Link>}
        </div>}
      </div>
      {editing && row.status === 'draft' && <><ListingForm row={row} onSave={() => { setEditing(false); state.reload() }} />
        <button onClick={() => setEditing(false)}>Cancel editing</button></>}
    </>}</Resource>
  </Page>
}
