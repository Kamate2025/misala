import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, useResource } from './api'
import { useSession } from './session'
import { Field, Notice, Page, Resource } from './ui'

const labels = { country: 'Country of residence', skills: 'Skills', interests: 'Interests', languages: 'Languages',
  education: 'Education', experience: 'Experience', summary: 'Professional summary' }
const back = ['/profile', 'My CV / Profile']
const statuses = { processing: 'Processing', ready: 'Ready for review', failed: 'Could not read CV', confirmed: 'Active CV' }
const blankEntry = { title: '', organization: '', dates: '', details: '' }
const terms = value => value.split(/[,\n]/).map(item => item.trim()).filter(Boolean)

function showValue(value) {
  if (!Array.isArray(value)) return value
  return value.map(item => typeof item === 'string' ? item : Object.values(item).filter(Boolean).join(' · ')).join('\n')
}

export function ProfileHome() {
  const profile = useResource('/profile/')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const processing = profile.data?.candidate?.status === 'processing'
  useEffect(() => {
    if (!processing) return
    const timer = setTimeout(profile.reload, 3500)
    return () => clearTimeout(timer)
  }, [processing, profile.reload])
  async function change(path, method, data) {
    setBusy(true); setError('')
    try { await api(path, { method, data }); profile.reload() }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  function remove(doc) {
    if (window.confirm('Delete this document and its extracted evidence? Saved profile fields will be kept.')) {
      change('/profile/documents/' + doc.id + '/', 'DELETE')
    }
  }
  return <Page title="My CV / Profile" back={['/dashboard', 'Dashboard']}>
    <Notice error={error} /><Resource state={profile}>{data => <>
      <article className="panel"><h2>{data.complete ? 'Profile complete' : 'Build your profile'}</h2>
        <p>Completion needs a country of residence, an opportunity category, and at least one skill or interest.</p>
        <div className="actions"><Link className="btn btn--gold" to="/profile/edit">{data.revision ? 'Edit profile' : 'Create a CV'}</Link>
          {data.revision > 0 && <Link to="/profile/preview">Preview CV</Link>}</div>
      </article>
      <article className="panel"><h2>Upload a CV</h2><p>Choose a text-based PDF or DOCX up to 8 MiB.
        Review the extracted sections before making a replacement active.</p>
        <form className="form" onSubmit={e => { e.preventDefault(); change('/profile/documents/', 'POST', new FormData(e.currentTarget)) }}>
          <Field label="CV file" name="file" type="file" accept=".pdf,.docx" required /><button disabled={busy}>Upload CV</button>
        </form>
        {[data.candidate, data.active].filter(Boolean).map(doc => <section key={doc.id} className="document-state">
          <h3>{statuses[doc.status]} · {doc.format.toUpperCase()}</h3>
          {doc.status === 'failed' && <p>Text could not be read. The document may be scanned, encrypted or damaged. Upload a text-based copy or <Link to="/profile/edit">enter your profile manually</Link>.</p>}
          {doc.status === 'processing' && <p role="status">Extracting sections locally. This page updates automatically.</p>}
          <div className="actions">
            {doc.status === 'ready' && <Link to="/profile/review">Review extracted fields</Link>}
            {doc.status === 'failed' && <button disabled={busy} onClick={() => change('/profile/documents/' + doc.id + '/', 'POST', { action: 'retry' })}>Retry extraction</button>}
            <a href={'/api/profile/documents/' + doc.id + '/'} download>Download original</a>
            <button disabled={busy} onClick={() => remove(doc)}>Delete CV</button>
          </div></section>)}
      </article>
    </>}</Resource>
  </Page>
}

function Entries({ kind, value, set }) {
  const update = (i, key, text) => set(value.map((entry, n) => n === i ? { ...entry, [key]: text } : entry))
  return <div>{value.map((entry, i) => <fieldset key={i}><legend>{labels[kind]} entry {i + 1}</legend>
    <Field label={kind === 'education' ? 'Qualification or course' : 'Role'} value={entry.title} required maxLength={240} onChange={e => update(i, 'title', e.target.value)} />
    <Field label="Organization" value={entry.organization} maxLength={240} onChange={e => update(i, 'organization', e.target.value)} />
    <Field label="Dates" value={entry.dates} maxLength={100} onChange={e => update(i, 'dates', e.target.value)} />
    <Field label="Details"><textarea value={entry.details} maxLength={2000} onChange={e => update(i, 'details', e.target.value)} /></Field>
    <button type="button" onClick={() => set(value.filter((_, n) => n !== i))}>Remove entry</button>
  </fieldset>)}<button type="button" onClick={() => set([...value, { ...blankEntry }])}>Add {kind} entry</button></div>
}

function Editor({ profile, categories, review }) {
  const doc = review ? profile.candidate : null
  const [sections, setSections] = useState(profile.sections)
  const [selected, setSelected] = useState(profile.categories)
  const [accepted, setAccepted] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  const set = (key, value) => setSections(prev => ({ ...prev, [key]: value }))
  function toggle(key, checked) {
    setAccepted(prev => checked ? [...prev, key] : prev.filter(k => k !== key))
    set(key, checked ? doc.fields[key] : profile.sections[key])
  }
  if (review && doc?.status !== 'ready') return <p>No document is awaiting review. <Link to="/profile">My CV / Profile</Link></p>
  async function save(event) {
    event.preventDefault(); setBusy(true); setError('')
    const data = { revision: profile.revision, sections: { ...sections }, categories: selected }
    for (const key of ['skills', 'interests', 'languages']) {
      if (typeof data.sections[key] === 'string') data.sections[key] = terms(data.sections[key])
    }
    try {
      if (review) await api('/profile/documents/' + doc.id + '/', { method: 'POST', data: { ...data, action: 'confirm', accepted } })
      else await api('/profile/', { method: 'PUT', data })
      navigate(review ? '/profile' : '/profile/preview')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form className="panel form cv-editor" onSubmit={save}>
    {review && <fieldset><legend>Extracted sections</legend><p>Select the sections to copy into the editor. Check and correct them below before confirming.</p>
      {Object.entries(doc.fields).map(([key, val]) => <div key={key}><label><input type="checkbox" checked={accepted.includes(key)}
        onChange={e => toggle(key, e.target.checked)} /> Use extracted {labels[key]?.toLowerCase()}</label>
        <small>{doc.locators[key]?.join(', ')}</small><p className="prose">{showValue(val)}</p></div>)}</fieldset>}
    <Field label={labels.country} value={sections.country || ''} maxLength={100} onChange={e => set('country', e.target.value)} />
    <fieldset><legend>Opportunity categories</legend>{categories.map(c => <label key={c.id}>
      <input type="checkbox" checked={selected.includes(c.id)} onChange={e => setSelected(e.target.checked ? [...selected, c.id] : selected.filter(id => id !== c.id))} /> {c.name}
    </label>)}{!categories.length && <p>No categories are available yet.</p>}</fieldset>
    <Field label={labels.summary}><textarea rows={4} value={sections.summary || ''} maxLength={4000} onChange={e => set('summary', e.target.value)} /></Field>
    {['skills', 'interests', 'languages'].map(key => <Field key={key} label={labels[key] + ' (comma-separated)'}
      value={Array.isArray(sections[key]) ? sections[key].join(', ') : sections[key] || ''} onChange={e => set(key, e.target.value)} />)}
    {['education', 'experience'].map(key => <section key={key}><h2>{labels[key]}</h2>
      <label><input type="checkbox" checked={!!sections['no_' + key]} disabled={!!sections[key]?.length}
        onChange={e => set('no_' + key, e.target.checked)} /> {key === 'education' ? 'No formal education' : 'No work experience'}</label>
      {(!sections['no_' + key] || sections[key]?.length > 0) && <Entries kind={key} value={sections[key] || []} set={value => set(key, value)} />}</section>)}
    <Notice error={error} /><button className="btn btn--gold" disabled={busy || (review && !accepted.length)}>{review ? 'Confirm CV' : 'Save and preview'}</button>
  </form>
}

export function ProfileEditor({ review = false }) {
  const profile = useResource('/profile/')
  const categories = useResource('/categories/')
  return <Page title={review ? 'Review extracted fields' : 'CV editor'} back={back}>
    <Resource state={profile}>{p => <Resource state={categories}>{c => <Editor profile={p} categories={c} review={review} />}</Resource>}</Resource>
  </Page>
}

export function Preview() {
  const profile = useResource('/profile/')
  const { user } = useSession()
  return <Page title="CV preview" back={back}><Resource state={profile}>{p => <>
    <div className="actions"><Link to="/profile/edit">Edit profile</Link><button onClick={() => window.print()}>Print or save as PDF</button></div>
    <article className="panel cv-paper"><h2>{user.first_name} {user.last_name}</h2><p>{user.email} · {p.sections.country}</p>
      {Object.entries(labels).filter(([key]) => key !== 'country').map(([key, label]) => {
        const content = showValue(p.sections[key]) || (p.sections['no_' + key] && (key === 'education' ? 'No formal education' : 'No work experience'))
        return content ? <section key={key}><h3>{label}</h3><p className="prose">{content}</p></section> : null
      })}
    </article>
  </>}</Resource></Page>
}
