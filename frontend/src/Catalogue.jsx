import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useResource } from './api'
import { Field, Page, Pagination, Resource } from './ui'

export function Catalogue() {
  const [params, setParams] = useSearchParams()
  const rows = useResource('/opportunities/?' + params)
  const categories = useResource('/categories/')
  function filter(event) {
    event.preventDefault()
    const values = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget)) if (value.trim()) values.set(key, value.trim())
    setParams(values)
  }
  return <Page title="Opportunity catalogue">
    <form className="filters panel" key={params.toString()} onSubmit={filter}>
      <Field label="Search" name="search" defaultValue={params.get('search') || ''} placeholder="Title, organization or keyword" />
      <Field label="Category"><select name="category" key={!!categories.data} defaultValue={params.get('category') || ''}>
        <option value="">All categories</option>
        {categories.data?.map(c => <option value={c.id} key={c.id}>{c.name}</option>)}
      </select></Field>
      <Field label="Location" name="location" defaultValue={params.get('location') || ''} />
      <button className="btn btn--gold">Search</button>
      {params.size > 0 && <Link to="/opportunities">Clear filters</Link>}
    </form>
    {categories.error && <p role="alert">Could not load categories. <button onClick={categories.reload}>Retry</button></p>}
    <Resource state={rows}>{data => <>
      {!data.results.length && <p>No published opportunities match this search.</p>}
      <div className="listing-grid">{data.results.map(item => <article className="panel listing" key={item.id}>
        <span className="kicker">{item.category_name}</span>
        <h2><Link to={'/opportunities/' + item.id}>{item.title}</Link></h2>
        <p>{item.organization}{item.location && ' · ' + item.location}</p>
        <small>{item.deadline ? 'Deadline ' + item.deadline : 'Deadline not stated'}</small>
      </article>)}</div>
      <Pagination data={data} />
    </>}</Resource>
  </Page>
}

export function PublicDetail() {
  const { id } = useParams()
  const item = useResource('/opportunities/' + id + '/')
  if (item.error?.status === 404) return <Page title="Opportunity unavailable" back={['/opportunities', 'Browse Opportunities']} />
  return <main className="workspace reading"><Link className="back" to="/opportunities">← Browse Opportunities</Link>
    <Resource state={item}>{row => <>
      <p className="kicker">{row.category_name}</p><h1>{row.title}</h1>
      <p className="byline">{row.organization}</p>
      <dl className="facts">
        <dt>Deadline</dt><dd>{row.deadline || 'Deadline not stated'}</dd>
        {row.location && <><dt>Location</dt><dd>{row.location}</dd></>}
      </dl>
      <h2>Description</h2><p className="prose">{row.description}</p>
      {row.eligibility && <><h2>Eligibility</h2><p className="prose">{row.eligibility}</p></>}
      <div className="actions"><a className="btn btn--gold" href={row.application_url} target="_blank" rel="noopener noreferrer">Apply</a>
        {row.announcement_url && <a href={row.announcement_url} target="_blank" rel="noopener noreferrer">Original announcement</a>}
      </div>
    </>}</Resource>
  </main>
}
