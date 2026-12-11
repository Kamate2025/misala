import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, useResource } from './api'
import { useSession } from './session'
import { Field, Notice, Page, Resource } from './ui'

const labels = {
  full_name: 'Full name', headline: 'Professional headline', summary: 'Professional summary',
  location: 'Location', country: 'Country of residence', skills: 'Skills', interests: 'Interests',
  career_interests: 'Career interests', languages: 'Languages', education: 'Education',
  experience: 'Work experience', certifications: 'Certifications', training: 'Training',
  projects: 'Projects', volunteering: 'Volunteering', achievements: 'Achievements',
}
const back = ['/profile', 'My CV / Profile']
const statuses = { processing: 'Processing', ready: 'Ready for review', failed: 'Could not read CV', confirmed: 'Active CV' }
const blankEntry = { title: '', organization: '', dates: '', details: '' }
const terms = value => value.split(/[,\n]/).map(item => item.trim()).filter(Boolean)
const skillDefaults = { name: '', type: 'technical', proficiency: 'unspecified', years: null }

function mergeExtracted(current, incoming) {
  if (!Array.isArray(incoming)) return current || incoming
  const values = Array.isArray(current) ? [...current] : []
  const keyFor = value => typeof value === 'string'
    ? value.trim().toLowerCase()
    : value.name && !value.title
      ? value.name.trim().toLowerCase()
      : `${value.title || ''}|${value.organization || ''}|${value.dates || ''}`.toLowerCase()
  const keys = new Set(values.map(keyFor))
  for (const value of incoming) {
    const key = keyFor(value)
    if (key && !keys.has(key)) values.push(value)
    keys.add(key)
  }
  return values
}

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
        <p>{data.completion.completed} of {data.completion.total} profile sections complete.</p>
        {!!data.completion.missing_sections.length && <ul>
          {data.completion.missing_sections.map(item => <li key={item.key}>{item.label}</li>)}
        </ul>}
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
          {doc.status === 'failed' && <p>{doc.failure_code === 'time_limit'
            ? 'CV extraction took too long. Try a shorter text-based PDF or DOCX.'
            : doc.failure_code === 'processing_error'
              ? 'We could not process this CV safely. Try another PDF or DOCX, or enter your profile manually.'
              : 'The file may be scanned, encrypted, damaged or contain too little readable text.'}
            {' '}You can retry or <Link to="/profile/edit">enter your profile manually</Link>.</p>}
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
    <Field label={kind === 'education' ? 'Qualification or course' : 'Title'} value={entry.title || ''} required maxLength={240} onChange={e => update(i, 'title', e.target.value)} />
    <Field label="Organization" value={entry.organization || ''} maxLength={240} onChange={e => update(i, 'organization', e.target.value)} />
    <Field label="Dates" value={entry.dates || ''} maxLength={100} onChange={e => update(i, 'dates', e.target.value)} />
    <div className="form-row">
      <Field label="Start date" type="date" value={entry.start_date || ''} onChange={e => update(i, 'start_date', e.target.value)} />
      <Field label="End date" type="date" value={entry.end_date || ''} onChange={e => update(i, 'end_date', e.target.value)} />
    </div>
    {kind === 'education' && <>
      <Field label="Field of study" value={entry.field_of_study || ''} maxLength={160} onChange={e => update(i, 'field_of_study', e.target.value)} />
      <Field label="Academic level"><select value={entry.level || ''} onChange={e => update(i, 'level', e.target.value)}>
        <option value="">Not specified</option><option value="secondary">Secondary</option>
        <option value="certificate">Certificate</option><option value="diploma">Diploma</option>
        <option value="bachelors">Bachelor’s degree</option><option value="postgraduate">Postgraduate</option>
        <option value="masters">Master’s degree</option><option value="doctorate">Doctorate</option>
        <option value="other">Other</option>
      </select></Field>
    </>}
    {kind === 'experience' && <>
      <Field label="Employment type"><select value={entry.employment_type || ''} onChange={e => update(i, 'employment_type', e.target.value)}>
        <option value="">Not specified</option><option value="full_time">Full-time</option>
        <option value="part_time">Part-time</option><option value="contract">Contract</option>
        <option value="internship">Internship</option><option value="volunteer">Volunteer</option>
        <option value="freelance">Freelance</option><option value="other">Other</option>
      </select></Field>
      <Field label="Years in this role" type="number" min="0" max="80" step="0.5"
        value={entry.years ?? ''} onChange={e => update(i, 'years', e.target.value === '' ? null : Number(e.target.value))} />
    </>}
    <Field label="Details"><textarea value={entry.details || ''} maxLength={2000} onChange={e => update(i, 'details', e.target.value)} /></Field>
    <button type="button" onClick={() => set(value.filter((_, n) => n !== i))}>Remove entry</button>
  </fieldset>)}<button type="button" onClick={() => set([...value, { ...blankEntry }])}>Add {labels[kind]} entry</button></div>
}

function Skills({ value = [], set }) {
  const rows = value.map(skill => typeof skill === 'string' ? { ...skillDefaults, name: skill } : { ...skillDefaults, ...skill })
  const update = (index, key, next) => set(rows.map((skill, i) => i === index ? { ...skill, [key]: next } : skill))
  return <section><h2>Skills</h2><p>Add skills you can demonstrate. Proficiency and years are optional.</p>
    {rows.map((skill, i) => <fieldset key={`${skill.name}-${i}`}><legend>Skill {i + 1}</legend>
      <Field label="Skill" value={skill.name} required maxLength={160} onChange={e => update(i, 'name', e.target.value)} />
      <div className="form-row">
        <Field label="Skill type"><select value={skill.type} onChange={e => update(i, 'type', e.target.value)}>
          <option value="technical">Technical</option><option value="soft">Soft</option>
          <option value="language">Language</option><option value="domain">Domain knowledge</option><option value="other">Other</option>
        </select></Field>
        <Field label="Proficiency"><select value={skill.proficiency} onChange={e => update(i, 'proficiency', e.target.value)}>
          <option value="unspecified">Not specified</option><option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option><option value="advanced">Advanced</option><option value="expert">Expert</option>
        </select></Field>
        <Field label="Years" type="number" min="0" max="80" step="0.5"
          value={skill.years ?? ''} onChange={e => update(i, 'years', e.target.value === '' ? null : Number(e.target.value))} />
      </div>
      <button type="button" onClick={() => set(rows.filter((_, n) => n !== i))}>Remove skill</button>
    </fieldset>)}
    <button type="button" onClick={() => set([...rows, { ...skillDefaults }])}>Add skill</button>
  </section>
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
    set(key, checked ? mergeExtracted(profile.sections[key], doc.fields[key]) : profile.sections[key])
  }
  if (review && doc?.status !== 'ready') return <p>No document is awaiting review. <Link to="/profile">My CV / Profile</Link></p>
  async function save(event) {
    event.preventDefault(); setBusy(true); setError('')
    const data = { revision: profile.revision, sections: { ...sections }, categories: selected }
    for (const key of ['interests', 'career_interests', 'languages', 'achievements']) {
      if (typeof data.sections[key] === 'string') data.sections[key] = terms(data.sections[key])
    }
    if (typeof data.sections.skills === 'string') data.sections.skills = terms(data.sections.skills)
    try {
      if (review) await api('/profile/documents/' + doc.id + '/', { method: 'POST', data: { ...data, action: 'confirm', accepted } })
      else await api('/profile/', { method: 'PUT', data })
      navigate(review ? '/profile' : '/profile/preview')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form className="panel form cv-editor" onSubmit={save}>
    {review && <fieldset><legend>Extracted sections</legend><p>Review each suggestion before using it. Existing profile information is kept and list entries are merged without duplicates.</p>
      {Object.entries(doc.fields).map(([key, val]) => <div key={key}><label><input type="checkbox" checked={accepted.includes(key)}
        onChange={e => toggle(key, e.target.checked)} /> Use extracted {labels[key]?.toLowerCase() || key}</label>
        <small>{doc.locators[key]?.join(', ')}</small>
        {profile.sections[key] && <p><strong>Current profile:</strong> <span className="prose">{showValue(profile.sections[key])}</span></p>}
        <p><strong>From CV:</strong> <span className="prose">{showValue(val)}</span></p>
        {accepted.includes(key) && profile.sections[key] && !Array.isArray(val)
          && profile.sections[key] !== val && <button type="button" onClick={() => set(key, val)}>Replace current value with CV value</button>}
      </div>)}</fieldset>}
    <div className="form-row">
      <Field label={labels.full_name} value={sections.full_name || ''} maxLength={240} onChange={e => set('full_name', e.target.value)} />
      <Field label={labels.headline} value={sections.headline || ''} maxLength={240} onChange={e => set('headline', e.target.value)} />
      <Field label={labels.location} value={sections.location || ''} maxLength={160} onChange={e => set('location', e.target.value)} />
      <Field label={labels.country} value={sections.country || ''} maxLength={100} onChange={e => set('country', e.target.value)} />
    </div>
    <fieldset><legend>Opportunity categories</legend>{categories.map(c => <label key={c.id}>
      <input type="checkbox" checked={selected.includes(c.id)} onChange={e => setSelected(e.target.checked ? [...selected, c.id] : selected.filter(id => id !== c.id))} /> {c.name}
    </label>)}{!categories.length && <p>No categories are available yet.</p>}</fieldset>
    <Field label={labels.summary}><textarea rows={4} value={sections.summary || ''} maxLength={4000} onChange={e => set('summary', e.target.value)} /></Field>
    <Skills value={sections.skills || []} set={value => set('skills', value)} />
    {['interests', 'career_interests', 'languages', 'achievements'].map(key => <Field key={key} label={labels[key] + ' (comma-separated)'}>
      <textarea value={Array.isArray(sections[key]) ? sections[key].join(', ') : sections[key] || ''}
        onChange={e => set(key, e.target.value)} /></Field>)}
    {['education', 'experience', 'certifications', 'training', 'projects', 'volunteering'].map(key => <section key={key}><h2>{labels[key]}</h2>
      {['education', 'experience'].includes(key) && <>
      <label><input type="checkbox" checked={!!sections['no_' + key]} disabled={!!sections[key]?.length}
        onChange={e => set('no_' + key, e.target.checked)} /> {key === 'education' ? 'No formal education' : 'No work experience'}</label>
      </>}
      {(!sections['no_' + key] || sections[key]?.length > 0)
        && <Entries kind={key} value={sections[key] || []} set={value => set(key, value)} />}</section>)}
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
    <article className="panel cv-paper"><h2>{p.sections.full_name || `${user.first_name} ${user.last_name}`}</h2>
      <p>{user.email}{p.sections.location ? ` · ${p.sections.location}` : ''}{p.sections.country ? ` · ${p.sections.country}` : ''}</p>
      {Object.entries(labels).filter(([key]) => !['full_name', 'country', 'location'].includes(key)).map(([key, label]) => {
        const content = showValue(p.sections[key]) || (p.sections['no_' + key] && (key === 'education' ? 'No formal education' : 'No work experience'))
        return content ? <section key={key}><h3>{label}</h3><p className="prose">{content}</p></section> : null
      })}
    </article>
  </>}</Resource></Page>
}
