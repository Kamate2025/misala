import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api, useResource } from './api'
import { Field, Notice, Page, Resource } from './ui'

const eligibilityLabels = {
  eligible: 'Meets stated criteria',
  unknown: 'Eligibility needs checking',
  not_eligible: 'A stated requirement is not met',
}

function useMatchPolling(resource) {
  const status = resource.data?.status
  useEffect(() => {
    if (!['queued', 'processing'].includes(status)) return
    const timer = setTimeout(resource.reload, 2500)
    return () => clearTimeout(timer)
  }, [status, resource.reload])
}

function Filters({ params, setParams }) {
  const categories = useResource('/categories/')
  const change = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    next.delete('page')
    setParams(next)
  }
  return <section className="match-filters" aria-label="Filter recommendations">
    <Field label="Eligibility"><select value={params.get('eligibility') || ''} onChange={e => change('eligibility', e.target.value)}>
      <option value="">All statuses</option><option value="eligible">Meets stated criteria</option>
      <option value="unknown">Needs checking</option><option value="not_eligible">Stated requirement not met</option>
    </select></Field>
    <Resource state={categories}>{items => <Field label="Category"><select value={params.get('category') || ''} onChange={e => change('category', e.target.value)}>
      <option value="">All categories</option>{items.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
    </select></Field>}</Resource>
    <Field label="Location contains"><input value={params.get('location') || ''} maxLength={100}
      onChange={e => change('location', e.target.value)} placeholder="City or country" /></Field>
    <Field label="Minimum relevance"><select value={params.get('minimum_score') || ''} onChange={e => change('minimum_score', e.target.value)}>
      <option value="">Any score</option><option value="40">40+</option><option value="60">60+</option><option value="80">80+</option>
    </select></Field>
    <Field label="Deadline within"><select value={params.get('deadline_within') || ''} onChange={e => change('deadline_within', e.target.value)}>
      <option value="">Any deadline</option><option value="7">7 days</option><option value="30">30 days</option><option value="90">90 days</option>
    </select></Field>
  </section>
}

function PageControls({ data, params, setParams }) {
  const page = Number(params.get('page') || 1)
  const pages = Math.ceil((data.count || 0) / 20)
  function navigate(nextPage) {
    const next = new URLSearchParams(params)
    if (nextPage === 1) next.delete('page')
    else next.set('page', String(nextPage))
    setParams(next)
  }
  if (pages <= 1) return null
  return <nav className="match-pagination" aria-label="Recommendation pages">
    <button disabled={page <= 1} onClick={() => navigate(page - 1)}>Previous</button>
    <span>Page {page} of {pages}</span>
    <button disabled={page >= pages} onClick={() => navigate(page + 1)}>Next</button>
  </nav>
}

function MatchCard({ item }) {
  const opportunity = item.opportunity
  return <article className="panel match-card">
    <div className="match-card__top">
      <span className={`match-status match-status--${item.eligibility}`}>{eligibilityLabels[item.eligibility]}</span>
      <strong className="match-score">{item.relevance_score}<small>/100 fit</small></strong>
    </div>
    <p className="kicker">{opportunity.category_name || 'Opportunity'}</p>
    <h2><Link to={`/dashboard/matched/${opportunity.id}`}>{opportunity.title}</Link></h2>
    <p>{opportunity.organization}{opportunity.location ? ` · ${opportunity.location}` : ''}</p>
    <p className="match-deadline">{opportunity.deadline ? `Deadline: ${opportunity.deadline}` : 'No deadline stated'}</p>
    {item.reasons.slice(0, 2).map(reason => <p className="match-reason" key={reason}>{reason}</p>)}
    <Link className="btn btn--gold" to={`/dashboard/matched/${opportunity.id}`}>View match details</Link>
  </article>
}

export function MatchedOpportunities() {
  const [params, setParams] = useSearchParams()
  const query = params.toString()
  const resource = useResource('/matches/' + (query ? `?${query}` : ''))
  useMatchPolling(resource)
  return <Page title="Matched opportunities" back={['/dashboard', 'Dashboard']}>
    <p>Recommendations compare your profile with current published listings. Relevance is not a probability of success.</p>
    <Resource state={resource}>{data => <>
      {data.status === 'needs_profile' && <article className="panel">
        <h2>Add profile details to get recommendations</h2>
        <p>Skills, education, experience and career interests help MISALA compare opportunities.</p>
        {!!data.completion?.missing_sections?.length && <ul>
          {data.completion.missing_sections.map(item => <li key={item.key}>{item.label}</li>)}
        </ul>}
        <Link className="btn btn--gold" to="/profile/edit">Complete your profile</Link>
      </article>}
      {data.status === 'queued' || data.status === 'processing'
        ? <p className="notice" role="status">Calculating recommendations locally. This page will refresh automatically.</p> : null}
      {data.status === 'failed' && <p className="notice error" role="alert">
        {data.message || 'Recommendations could not be calculated.'} <button onClick={resource.reload}>Retry</button>
      </p>}
      {data.status === 'completed' && <>
        <Filters params={params} setParams={setParams} />
        <p className="match-count">{data.count} recommendations</p>
        {data.results.length
          ? <div className="match-grid">{data.results.map(item => <MatchCard key={item.opportunity.id} item={item} />)}</div>
          : <article className="panel"><h2>No recommendations match these filters</h2>
            <p>Clear a filter or browse all current opportunities.</p><Link to="/opportunities">Browse opportunities</Link></article>}
        <PageControls data={data} params={params} setParams={setParams} />
      </>}
    </>}</Resource>
  </Page>
}

function EvidenceList({ title, items, className = '' }) {
  if (!items?.length) return <section><h2>{title}</h2><p>No evidence recorded.</p></section>
  return <section className={className}><h2>{title}</h2><ul className="match-evidence-list">
    {items.map(item => <li key={`${item.kind}-${item.label}`}>
      <strong>{item.label}</strong><span className={`requirement-state requirement-state--${item.status}`}>{item.status}</span>
      {item.evidence && <p>Listing: “{item.evidence}”</p>}
    </li>)}
  </ul></section>
}

function Feedback({ opportunityId, value, onChange }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function send(feedback) {
    setBusy(true); setError('')
    try {
      const result = await api(`/matches/${opportunityId}/feedback/`, { method: 'POST', data: { feedback } })
      onChange(result.feedback)
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <section className="panel"><h2>Was this recommendation useful?</h2>
    <div className="actions">
      <button disabled={busy} onClick={() => send('relevant')}>{value === 'relevant' ? 'Marked relevant' : 'Relevant'}</button>
      <button disabled={busy} onClick={() => send('not_relevant')}>{value === 'not_relevant' ? 'Marked not relevant' : 'Not relevant'}</button>
      <button disabled={busy} onClick={() => send('applied')}>{value === 'applied' ? 'Marked applied' : 'I applied'}</button>
      <button disabled={busy} onClick={() => send('not_interested')}>{value === 'not_interested' ? 'Not interested' : 'Not interested'}</button>
    </div><Notice error={error} />
  </section>
}

export function MatchedDetail() {
  const { opportunityId } = useParams()
  const resource = useResource(`/matches/${opportunityId}/explanation/`)
  useMatchPolling(resource)
  const [feedback, setFeedback] = useState('')
  return <Page title="Match details" back={['/dashboard/matched', 'Matched opportunities']}>
    <Resource state={resource}>{data => {
      if (data.status === 'queued' || data.status === 'processing') return <p role="status">Preparing your match details and evidence…</p>
      const { match, explanation } = data
      const opportunity = match.opportunity
      return <>
        <article className="panel match-detail">
          <div className="match-card__top"><span className={`match-status match-status--${match.eligibility}`}>
            {eligibilityLabels[match.eligibility]}</span><strong className="match-score">{match.relevance_score}<small>/100 fit</small></strong></div>
          <p className="kicker">{opportunity.category_name || 'Opportunity'}</p><h2>{opportunity.title}</h2>
          <p>{opportunity.organization}{opportunity.location ? ` · ${opportunity.location}` : ''}</p>
          <p>{opportunity.deadline ? `Deadline: ${opportunity.deadline}` : 'No deadline stated'}</p>
          <p>{explanation.summary}</p><p>{explanation.eligibility_summary}</p>
          <a className="btn btn--gold" href={opportunity.application_url} target="_blank" rel="noreferrer">Open official application</a>
        </article>
        <article className="panel"><h2>Why this match</h2><ul>{explanation.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
          <p>{explanation.safety_note}</p></article>
        <EvidenceList title="Requirements supported by your profile" items={explanation.matched_requirements} />
        <EvidenceList title="Stated requirements not met" items={explanation.missing_requirements} />
        <EvidenceList title="Information to verify" items={explanation.uncertain_requirements} />
        <section className="panel"><h2>Evidence and sources</h2>
          {explanation.citations.map(citation => <article className="match-citation" key={citation.id}>
            <h3>{citation.label}</h3><p className="prose">{citation.excerpt}</p>
            {citation.type === 'profile' && <small>Profile revision {citation.profile_revision} · {citation.profile_source.replaceAll('_', ' ')}</small>}
            {citation.url && <a href={citation.url} target="_blank" rel="noreferrer">View original listing</a>}
            {citation.source_url && <a href={citation.source_url} target="_blank" rel="noreferrer">View source feed</a>}
          </article>)}
        </section>
        <details className="panel"><summary>How the relevance score is calculated</summary>
          <p>Scores use locally calculated skills, education, experience, semantic, location and interest factors. Factors without available data are excluded and the remaining configured weights are normalized.</p>
          <dl className="facts">{Object.entries(match.score_breakdown.factors).map(([name, factor]) =>
            <div key={name}><dt>{name}</dt><dd>{factor.score === null ? 'Not enough data' : `${factor.score}/100 (weight ${factor.weight})`}</dd></div>)}</dl>
          <p>This relevance score is not a probability of selection and never overrides a stated eligibility failure.</p>
        </details>
        <Feedback opportunityId={opportunity.id} value={feedback || match.feedback} onChange={setFeedback} />
      </>
    }}</Resource>
  </Page>
}
