import { Link } from 'react-router-dom'

export default function Nav({ accountLinks }) {
  return <header className="nav"><Link to="/" className="nav__brand"><img src="/misala-mark.svg" width="30" height="30" alt="" />MISALA</Link>
    <nav className="nav__links" aria-label="Main navigation"><Link to="/opportunities">Opportunities</Link>
      <Link to="/profile">My CV / Profile</Link><Link to="/alerts">Email Alerts</Link></nav>
    <div className="nav__cta">{accountLinks}</div></header>
}
