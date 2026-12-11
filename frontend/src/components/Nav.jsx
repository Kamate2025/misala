import { useState } from 'react'
import { Link } from 'react-router-dom'

const links = [
  ['Home', '/'],
  ['Browse Opportunities', '/opportunities'],
  ['Jobs', '/opportunities?search=jobs'],
  ['Scholarships', '/opportunities?search=scholarships'],
  ['Training', '/opportunities?search=training'],
  ['About MISALA', '/#about'],
]

export default function Nav({ accountLinks }) {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  return <header className={`site-nav${open ? ' is-open' : ''}`}>
    <Link to="/" className="site-brand" onClick={close}>
      <img src="/misala-mark.svg" width="32" height="32" alt="" /><span>MISALA</span>
    </Link>
    <button className="site-menu-toggle" aria-controls="primary-navigation" aria-expanded={open}
      aria-label={open ? 'Close navigation menu' : 'Open navigation menu'}
      onClick={() => setOpen(value => !value)}>{open ? '×' : '☰'}</button>
    <div className="site-nav-content" id="primary-navigation">
      <nav className="site-links" aria-label="Main navigation">
        {links.map(([label, to]) => <Link key={label} to={to} onClick={close}>{label}</Link>)}
        <a href="https://kamategroup.online/contact" target="_blank" rel="noopener noreferrer" onClick={close}>Contact</a>
      </nav>
      <div className="site-account-links" onClick={close}>{accountLinks}</div>
    </div>
  </header>
}
