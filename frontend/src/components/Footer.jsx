import { Link } from 'react-router-dom'

export default function Footer() {
  return <footer className="site-footer">
    <div className="footer-main">
      <div className="footer-about"><Link to="/" className="footer-brand">MISALA</Link>
        <p>Discover opportunities, prepare your CV and choose the alerts that matter to you.</p>
        <small>A Kamate Group Ltd product</small></div>
      <nav className="footer-column" aria-label="Explore">
        <strong>Explore</strong><Link to="/opportunities">Browse opportunities</Link>
        <Link to="/opportunities?search=scholarships">Scholarships</Link>
        <Link to="/opportunities?search=training">Training</Link>
      </nav>
      <nav className="footer-column" aria-label="Get started">
        <strong>Get started</strong><Link to="/profile">My CV / Profile</Link>
        <Link to="/alerts">Email alerts</Link><Link to="/register">Create account</Link>
      </nav>
      <nav className="footer-column" aria-label="About MISALA">
        <strong>About</strong><Link to="/about">About MISALA</Link>
        <a href="https://kamategroup.online/contact" target="_blank" rel="noopener noreferrer">Contact</a>
        <Link to="/sign-in">Sign in</Link>
      </nav>
    </div>
    <div className="footer-bottom"><small>© {new Date().getFullYear()} Kamate Group Ltd</small>
      <small>Opportunity details and application terms are provided by their respective sources.</small></div>
  </footer>
}
