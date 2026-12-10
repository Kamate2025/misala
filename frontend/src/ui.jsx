import { Link, useSearchParams } from 'react-router-dom'

export function Page({ title, children, back, narrow = false }) {
  return <main className={'workspace' + (narrow ? ' narrow' : '')}>
    {back && <Link className="back" to={back[0]}>← {back[1]}</Link>}
    <h1>{title}</h1>{children}
  </main>
}

export function Field({ label, children, ...input }) {
  return <label className="field"><span>{label}</span>{children || <input {...input} />}</label>
}

export function Notice({ error, children }) {
  if (error) return <p className="notice error" role="alert">{error.message || error}</p>
  return children ? <p className="notice" role="status">{children}</p> : null
}

export function Resource({ state, children }) {
  if (state.loading) return <p role="status">Loading…</p>
  if (state.error) return <div><Notice error={state.error} /><button onClick={state.reload}>Retry</button></div>
  return children(state.data)
}

export function Pagination({ data }) {
  const [params] = useSearchParams()
  function destination(link) {
    const next = new URLSearchParams(params)
    next.set('page', new URL(link, window.location.origin).searchParams.get('page') || '1')
    return '?' + next.toString()
  }
  return <nav className="pagination" aria-label="Pages">
    {data.previous && <Link to={destination(data.previous)}>← Previous</Link>}
    <span>{data.count} {data.count === 1 ? 'listing' : 'listings'}</span>
    {data.next && <Link to={destination(data.next)}>Next →</Link>}
  </nav>
}
