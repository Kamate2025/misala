import { Link } from 'react-router-dom'

export default function Footer() {
  return <footer className="footer"><strong>MISALA</strong><nav className="footer__links" aria-label="Footer">
    <Link to="/opportunities">Browse Opportunities</Link><Link to="/profile">My CV / Profile</Link><Link to="/alerts">Email Alerts</Link>
  </nav><small>© {new Date().getFullYear()} Kamate Group Ltd</small></footer>
}
