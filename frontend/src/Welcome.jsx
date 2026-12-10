import { Link } from 'react-router-dom'
import { useResource } from './api'

const images = '/images/'
const types = [
  ['Jobs', ['job', 'jobs', 'employment'], 'weAreHiring.png'],
  ['Scholarships', ['scholarship', 'scholarships'], 'sholarshipGif1.gif'],
  ['Internships', ['internship', 'internships'], 'internship1.jpeg'],
  ['Training', ['training', 'trainings', 'workshops'], 'trainings1.jpeg'],
]

export default function Welcome() {
  const categories = useResource('/categories/')
  return <main className="welcome">
    <section className="discovery">
      <div><p className="eyebrow">Opportunities for your next step</p>
        <h1>Find an opportunity. Take your next step.</h1>
        <p>Browse jobs, scholarships, internships and training. Read each listing and apply directly with the organization.</p>
        <div className="actions"><Link className="btn btn--gold" to="/opportunities">Browse Opportunities →</Link></div>
        <small>Public catalogue · No sign-in needed to browse</small>
      </div>
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcSet="/posters/discovery.webp" />
        <img src={images + 'opportunityFindingAnimated.gif'} width="800" height="600" alt="Illustration of someone exploring opportunities"
          fetchPriority="high" decoding="async" />
      </picture>
    </section>

    <section id="opportunities" className="home-section">
      <h2>Explore opportunities</h2>
      <p>Find listings by category, location or keyword. Open the catalogue to see what is currently available.</p>
      <div className="category-cards">{types.map(([name, aliases, file]) => {
        const category = categories.data?.find(item => aliases.includes(item.name.toLowerCase().trim()))
        const content = <><picture>
          {file.endsWith('.gif') && <source media="(prefers-reduced-motion: reduce)" srcSet="/posters/scholarship.webp" />}
          <img loading="lazy" decoding="async" width="320" height="160" src={images + file} alt="" />
        </picture><strong>{category?.name || name}</strong></>
        return category
          ? <Link key={name} to={'/opportunities?category=' + category.id}>{content}</Link>
          : <div key={name}>{content}</div>
      })}</div>
      <Link to="/opportunities">See the full catalogue →</Link>
    </section>

    <section id="profile" className="home-section prepare">
      <div><h2>Get ready for your next application</h2>
        <p>Build your profile section by section or upload a CV to review and edit. Your CV stays private.</p>
        <Link className="btn btn--gold" to="/profile">Create a CV or Complete My Profile →</Link></div>
      <img src={images + 'buildLightManInside.png'} width="396" height="437" loading="lazy" decoding="async"
        alt="Illustration of a person with an idea" />
    </section>

    <section className="home-section home-tools">
      <article><img src={images + 'jobSeeker.webp'} width="1198" height="996" loading="lazy" decoding="async"
        alt="Job seeker using a laptop" />
        <div><h2>Get useful alerts</h2>
          <p>Choose categories and locations for a daily email about new listings. Alerts work without a CV or completed profile.</p>
          <Link to="/alerts">Get Email Alerts →</Link></div></article>
      <article><img src={images + 'bigCompanyIMage1.png'} width="724" height="483" loading="lazy" decoding="async"
        alt="" />
        <div><h2>Listings from official sources</h2>
          <p>Review the announcement, check the verified Apply link and apply directly with the organization.</p>
          <Link to="/opportunities">Browse published listings →</Link></div></article>
    </section>
  </main>
}
