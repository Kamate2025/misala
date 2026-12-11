import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useResource } from './api'

const opportunityTypes = [
  { name: 'Jobs', aliases: ['job', 'jobs', 'employment'], image: 'weAreHiring.png',
    description: 'Explore open roles and apply directly with the organization.' },
  { name: 'Scholarships', aliases: ['scholarship', 'scholarships'], image: 'sholarshipGif1.gif',
    description: 'Find education funding and scholarship announcements.' },
  { name: 'Internships', aliases: ['internship', 'internships'], image: 'internship1.jpeg',
    description: 'Discover practical experience and graduate opportunities.' },
  { name: 'Fellowships', aliases: ['fellowship', 'fellowships'], image: 'bigCompanyIMage1.png',
    description: 'Browse fellowships and structured professional programmes.' },
  { name: 'Training', aliases: ['training', 'trainings', 'workshops'], image: 'trainings1.jpeg',
    description: 'Build skills through training and learning opportunities.' },
  { name: 'Grants & development', aliases: ['grant', 'grants', 'development'], image: 'jobSeeker.webp',
    description: 'Search for grants and other development opportunities.' },
]

function opportunityPath(type, category) {
  const query = new URLSearchParams(category ? { category: String(category.id) } : { search: type.name })
  return `/opportunities?${query}`
}

function LatestOpportunities({ state }) {
  if (state.loading) return <p role="status">Loading current opportunities…</p>
  if (state.error) return <p role="alert">Could not load opportunities. <button onClick={state.reload}>Retry</button></p>
  if (!state.data.results.length) return <div className="empty-opportunities">
    <p>There are no published opportunities to feature right now.</p>
    <Link className="btn btn--outline" to="/opportunities">Browse the catalogue</Link>
  </div>
  return <div className="latest-grid">{state.data.results.slice(0, 3).map(item =>
    <article className="latest-card" key={item.id}>
      <span className="kicker">{item.category_name}</span>
      <h3><Link to={`/opportunities/${item.id}`}>{item.title}</Link></h3>
      <p>{item.organization}</p>
      <p className="opportunity-meta">{item.location || 'Location not stated'} · {item.deadline || 'Deadline not stated'}</p>
      <Link className="text-link" to={`/opportunities/${item.id}`}>View opportunity →</Link>
    </article>)}</div>
}

export default function Welcome() {
  const categories = useResource('/categories/')
  const opportunities = useResource('/opportunities/')
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [location, setLocation] = useState('')
  const categoryRows = categories.data || []

  function searchOpportunities(event) {
    event.preventDefault()
    const query = new URLSearchParams()
    if (search.trim()) query.set('search', search.trim())
    if (category) query.set('category', category)
    if (location.trim()) query.set('location', location.trim())
    navigate(`/opportunities${query.size ? `?${query}` : ''}`)
  }

  return <main className="welcome">
    <section className="hero-section">
      <div className="hero-copy">
        <p className="eyebrow">Opportunities for every next step</p>
        <h1>Discover Opportunities. Build Your Future.</h1>
        <p className="hero-lede">Find jobs, scholarships, internships, training programmes and other opportunities. Explore public listings and apply directly with the organization.</p>
        <form className="opportunity-search" role="search" onSubmit={searchOpportunities}>
          <label><span>Keywords</span><input value={search} onChange={event => setSearch(event.target.value)}
            placeholder="Role, skill or organization" /></label>
          <label><span>Category</span><select value={category} onChange={event => setCategory(event.target.value)}>
            <option value="">All categories</option>{categoryRows.map(row =>
              <option value={row.id} key={row.id}>{row.name}</option>)}
          </select></label>
          <label><span>Location</span><input value={location} onChange={event => setLocation(event.target.value)}
            placeholder="City or region" /></label>
          <button className="btn btn--gold">Search opportunities</button>
        </form>
        <div className="hero-actions">
          <Link className="text-link" to="/opportunities">Browse all opportunities →</Link>
          <Link className="text-link" to="/register">Create an account</Link>
        </div>
        <small>Browse the public catalogue without signing in.</small>
      </div>
      <div className="hero-image">
        <img src="/posters/discovery.webp" width="800" height="600" alt="Illustration of a person exploring opportunities"
          fetchPriority="high" decoding="async" />
        <span className="image-caption">Discover · Prepare · Apply</span>
      </div>
    </section>

    <section id="opportunities" className="home-section latest-section">
      <div className="section-heading">
        <div><p className="eyebrow">Current listings</p><h2>Latest opportunities</h2>
          <p>Browse published listings and check their requirements before applying.</p></div>
        <Link className="text-link" to="/opportunities">View catalogue →</Link>
      </div>
      <LatestOpportunities state={opportunities} />
    </section>

    <section className="home-section category-section">
      <div className="section-heading">
        <div><p className="eyebrow">Explore by interest</p><h2>Find the right opportunity type</h2>
          <p>Choose a category to see matching catalogue results. Listings appear when available.</p></div>
      </div>
      {categories.error && <p className="notice error" role="alert">Could not load categories. <button onClick={categories.reload}>Retry</button></p>}
      <div className="opportunity-type-grid">{opportunityTypes.map(type => {
        const category = categoryRows.find(row => type.aliases.includes(row.name.toLowerCase().trim()))
        return <Link className="type-card" key={type.name} to={opportunityPath(type, category)}>
          <img src={`/images/${type.image}`} alt="" width="420" height="210" loading="lazy" decoding="async" />
          <span className="type-card-copy"><strong>{category?.name || type.name}</strong>
            <span>{type.description}</span><span className="text-link">Explore →</span></span>
        </Link>
      })}</div>
    </section>

    <section id="how-it-works" className="home-section process-section">
      <div className="section-heading">
        <div><p className="eyebrow">Getting started</p><h2>How MISALA works</h2>
          <p>Use the tools available today, and return as new capabilities are added.</p></div>
      </div>
      <ol className="process-grid">
        <li><span>01</span><h3>Create your account</h3><p>Registration is quick. You can browse opportunities without an account.</p></li>
        <li><span>02</span><h3>Build or upload a CV</h3><p>Use the CV editor or upload a PDF or DOCX, then review the extracted details.</p></li>
        <li><span>03</span><h3>Complete your profile</h3><p>Add your country, interests, skills, education and experience.</p></li>
        <li><span>04</span><h3>Explore opportunities</h3><p>Search current listings by keyword, category and location.</p></li>
        <li><span>05</span><h3>Receive email alerts</h3><p>Choose categories and locations for a daily digest. A CV is not required.</p></li>
      </ol>
    </section>

    <section id="career" className="home-section cv-promo">
      <div className="cv-promo-image">
        <img src="/images/buildLightManInside.png" width="396" height="437" alt="Illustration of a person developing an idea"
          loading="lazy" decoding="async" />
      </div>
      <div className="cv-promo-copy"><p className="eyebrow">Make your experience count</p>
        <h2>Build a CV that reflects your journey</h2>
        <p>Create a structured CV, or upload a PDF or DOCX and review the extracted information before confirming it. Your uploaded document remains private to your account.</p>
        <ul><li>Update skills, education and experience.</li><li>Review extracted fields before confirming.</li>
          <li>Preview and print or save your CV as a PDF.</li></ul>
        <Link className="btn btn--gold" to="/profile">Create a CV or Complete My Profile</Link>
      </div>
    </section>

    <section id="about" className="home-section value-section">
      <div className="section-heading">
        <div><p className="eyebrow">One place to get started</p><h2>Opportunity discovery made more practical</h2>
          <p>MISALA brings together public listings, private CV tools and flexible email alerts for people planning their next step.</p></div>
      </div>
      <div className="value-grid">
        <article><span aria-hidden="true">⌕</span><h3>Browse openly</h3><p>Search the public catalogue without creating an account.</p></article>
        <article><span aria-hidden="true">▤</span><h3>Prepare privately</h3><p>Build your profile and manage your CV in your own account.</p></article>
        <article><span aria-hidden="true">✉</span><h3>Choose your alerts</h3><p>Set category and location preferences for a daily email digest.</p></article>
      </div>
    </section>

    <section id="matching" className="home-section future-section">
      <img src="/images/jobSeeker.webp" width="1198" height="996" alt="A job seeker using a laptop"
        loading="lazy" decoding="async" />
      <div><p className="eyebrow">Personalized recommendations</p><h2>Find opportunities that fit your profile</h2>
        <p>MISALA compares your saved profile with current listings, keeps explicit eligibility separate from relevance, and shows the evidence behind each recommendation. A fit score is not a probability of selection.</p>
        <Link className="text-link" to="/dashboard/matched">View matched opportunities →</Link></div>
    </section>

    <section id="ask-misala" className="home-section assistant-section">
      <div><p className="eyebrow">Planned for a later stage</p><h2>Ask MISALA</h2>
        <p>A future career and opportunity assistant is planned to help explain requirements and application instructions. No chat or AI advice is available yet.</p></div>
      <Link className="btn btn--outline" to="/dashboard/ask-misala">Learn about planned features</Link>
    </section>

    <section id="alerts" className="home-section alerts-promo">
      <div><p className="eyebrow">Your preferences, your inbox</p><h2>Stay informed with email alerts</h2>
        <p>Pick opportunity categories and locations to receive a daily digest of newly published listings. Subscribe without uploading a CV or completing your profile. SMS alerts are not currently available.</p>
        <Link className="btn btn--gold" to="/alerts">Get Email Alerts</Link></div>
      <img src="/images/internship1.jpeg" width="680" height="400" alt="Internship and learning opportunities"
        loading="lazy" decoding="async" />
    </section>

    <section id="faq" className="home-section faq-section">
      <div className="section-heading"><div><p className="eyebrow">Helpful details</p><h2>Frequently asked questions</h2></div></div>
      <details><summary>Can I browse opportunities without an account?</summary><p>Yes. The public catalogue and listing details are open to everyone.</p></details>
      <details><summary>Do I need a CV to receive email alerts?</summary><p>No. Choose categories and locations in Email Alerts; a CV or completed profile is not required.</p></details>
      <details><summary>Can MISALA match me to opportunities today?</summary><p>Yes. Add profile details and open Matched Opportunities to see local recommendations with separate eligibility results and evidence. You can also browse the public catalogue without an account.</p></details>
      <details><summary>What happens to an uploaded CV?</summary><p>It is stored privately in your account. You can review extracted fields before confirming them and delete the upload later.</p></details>
      <details><summary>Does MISALA send SMS alerts or deadline reminders?</summary><p>Email digests are available. SMS alerts and deadline reminders are not currently supported.</p></details>
    </section>

    <section className="final-cta">
      <div><p className="eyebrow">Your next step starts here</p><h2>Discover opportunities. Prepare with confidence.</h2>
        <p>Explore the catalogue or create an account to build your profile and manage alerts.</p></div>
      <div className="actions"><Link className="btn btn--light" to="/opportunities">Browse Opportunities</Link>
        <Link className="btn btn--outline-light" to="/register">Create Account</Link></div>
    </section>
  </main>
}
