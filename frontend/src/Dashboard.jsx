import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api, useResource } from './api'
import { useSession } from './session'
import { Notice, Resource } from './ui'

const userGroups = [
  { title: 'Main', links: [
    { to: '/dashboard', label: 'Overview', icon: '⌂', end: true },
    { to: '/opportunities', label: 'Browse Opportunities', icon: '⌕' },
    { to: '/dashboard/matched', label: 'Matched Opportunities', icon: '✳', end: true },
    { label: 'Saved Opportunities', icon: '♡', disabled: true },
  ] },
  { title: 'My career', links: [
    { to: '/profile/edit', label: 'My Profile', icon: '◉' },
    { to: '/profile', label: 'My CV', icon: '▤', end: true },
  ] },
  { title: 'Communication', links: [
    { to: '/alerts', label: 'Alerts & Notifications', icon: '✉', end: true },
    { to: '/dashboard/ask-misala', label: 'Ask MISALA', icon: '✧', end: true },
  ] },
  { title: 'Account', links: [
    { to: '/settings', label: 'Settings', icon: '⚙', end: true },
  ] },
]

const adminGroups = [
  { title: 'Main', links: [
    { to: '/manage', label: 'Overview', icon: '⌂', end: true },
    { to: '/opportunities', label: 'Browse Opportunities', icon: '⌕' },
    { to: '/manage/opportunities', label: 'Manage Opportunities', icon: '▤' },
    { to: '/manage/review', label: 'Review Queue', icon: '✓' },
  ] },
  { title: 'Catalogue', links: [
    { to: '/manage/sources', label: 'Source Registry', icon: '◎' },
    { to: '/manage/categories', label: 'Categories', icon: '▦', end: true },
  ] },
  { title: 'My account', links: [
    { to: '/profile/edit', label: 'My Profile', icon: '◉' },
    { to: '/profile', label: 'My CV', icon: '▤', end: true },
    { to: '/alerts', label: 'Email Alerts', icon: '✉', end: true },
    { to: '/settings', label: 'Settings', icon: '⚙', end: true },
  ] },
]

function readCollapsed() {
  try {
    return localStorage.getItem('misala-sidebar-collapsed') === 'true'
  } catch {
    return false
  }
}

function SidebarLink({ item, close }) {
  if (item.disabled) return <span className="sidebar-link is-disabled" title="Coming soon" aria-disabled="true">
    <span className="sidebar-icon" aria-hidden="true">{item.icon}</span>
    <span className="sidebar-label">{item.label}<small>Coming soon</small></span>
  </span>
  return <NavLink to={item.to} end={item.end} title={item.label} aria-label={item.label}
    onClick={close} className={({ isActive }) =>
    'sidebar-link' + (isActive ? ' is-active' : '')}>
    <span className="sidebar-icon" aria-hidden="true">{item.icon}</span>
    <span className="sidebar-label">{item.label}</span>
  </NavLink>
}

export function DashboardShell({ admin = false }) {
  const { user, setUser } = useSession()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(readCollapsed)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const groups = admin ? adminGroups : userGroups

  useEffect(() => {
    try {
      localStorage.setItem('misala-sidebar-collapsed', String(collapsed))
    } catch {
      return
    }
  }, [collapsed])

  async function signOut() {
    setBusy(true)
    setError('')
    try {
      await api('/auth/logout/', { method: 'POST' })
      setUser(null)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const closeMobile = () => setMobileOpen(false)
  return <div className={`dashboard-shell${collapsed ? ' is-collapsed' : ''}${mobileOpen ? ' mobile-open' : ''}`}>
    {mobileOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={closeMobile} />}
    <aside className="dashboard-sidebar" aria-label="Dashboard sidebar">
      <div className="sidebar-brand">
        <Link to={admin ? '/manage' : '/dashboard'} onClick={closeMobile}>
          <img src="/misala-mark.svg" width="32" height="32" alt="" />
          <span className="sidebar-label">MISALA</span>
        </Link>
        <button className="sidebar-collapse" onClick={() => setCollapsed(value => !value)}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
          {collapsed ? '»' : '«'}
        </button>
      </div>
      <nav className="sidebar-navigation" aria-label="Dashboard navigation">
        {groups.map(group => <section className="sidebar-group" key={group.title}>
          <h2 className="sidebar-group-title">{group.title}</h2>
          {group.links.map(item => <SidebarLink item={item} close={closeMobile} key={item.label} />)}
        </section>)}
      </nav>
      <div className="sidebar-account">
        <span className="sidebar-user">{user.first_name || user.email}</span>
        <button className="sidebar-link sidebar-signout" disabled={busy} onClick={signOut}
          title="Sign out" aria-label="Sign out">
          <span className="sidebar-icon" aria-hidden="true">↪</span><span className="sidebar-label">Sign out</span>
        </button>
      </div>
    </aside>
    <section className="dashboard-content">
      <header className="dashboard-topbar">
        <button className="mobile-menu-toggle" aria-expanded={mobileOpen} aria-label="Open dashboard navigation"
          onClick={() => setMobileOpen(true)}>☰</button>
        <span>{admin ? 'Administration' : 'Your MISALA workspace'}</span>
        <Link to="/" className="dashboard-home-link">Visit public site</Link>
      </header>
      <main className="dashboard-main">
        <Notice error={error} />
        <Outlet />
      </main>
    </section>
  </div>
}

function Stat({ label, children }) {
  return <article className="dashboard-stat"><span>{label}</span>{children}</article>
}

export function DashboardOverview({ admin = false }) {
  const { user } = useSession()
  const profile = useResource(admin ? null : '/profile/')
  const alerts = useResource(admin ? null : '/alerts/')
  const opportunities = useResource(admin ? '/manage/opportunities/?status=pending_review' : '/opportunities/')
  const sources = useResource(admin ? '/manage/sources/' : null)

  return <div className="dashboard-overview">
    <header className="dashboard-heading">
      <p className="eyebrow">{admin ? 'Catalogue administration' : 'Your career workspace'}</p>
      <h1>{admin ? 'Admin dashboard' : `Welcome${user.first_name ? `, ${user.first_name}` : ''}`}</h1>
      <p>{admin ? 'Review listings and manage the sources that keep the catalogue current.' : 'Your profile, CV, opportunities and email preferences in one place.'}</p>
    </header>
    <div className="dashboard-stat-grid">
      {admin ? <>
        <Stat label="Listings awaiting review"><Resource state={opportunities}>{data => <strong>{data.count}</strong>}</Resource></Stat>
        <Stat label="Registered sources"><Resource state={sources}>{data => <strong>{data.length}</strong>}</Resource></Stat>
      </> : <>
        <Stat label="Profile status"><Resource state={profile}>{data =>
          <strong>{data.complete ? 'Complete' : 'In progress'}</strong>}</Resource></Stat>
        <Stat label="CV status"><Resource state={profile}>{data =>
          <strong>{data.has_active_cv ? 'Active CV' : data.candidate?.status === 'processing' ? 'Processing' : 'No active CV'}</strong>}
        </Resource></Stat>
        <Stat label="Email alerts"><Resource state={alerts}>{data =>
          <strong>{data.enabled ? 'On' : 'Off'}</strong>}</Resource></Stat>
        <Stat label="Published opportunities"><Resource state={opportunities}>{data =>
          <strong>{data.count}</strong>}</Resource></Stat>
      </>}
    </div>
    <section className="dashboard-quick-actions">
      <h2>Quick actions</h2>
      <div className="dashboard-action-grid">
        {admin ? <>
          <Link to="/manage/review">Review pending listings</Link>
          <Link to="/manage/sources">Run or schedule imports</Link>
          <Link to="/manage/opportunities/new">Create an opportunity</Link>
        </> : <>
          <Link to="/profile/edit">Complete your profile</Link>
          <Link to="/profile">Build or upload a CV</Link>
          <Link to="/opportunities">Browse opportunities</Link>
          <Link to="/alerts">Manage email alerts</Link>
        </>}
      </div>
    </section>
    {!admin && <section className="dashboard-recent">
      <div className="section-heading"><h2>Latest opportunities</h2><Link to="/opportunities">Browse all</Link></div>
      <Resource state={opportunities}>{data => data.results.length
        ? <div className="dashboard-opportunity-list">{data.results.slice(0, 3).map(item =>
          <article key={item.id}>
            <span>{item.category_name}</span><h3><Link to={`/opportunities/${item.id}`}>{item.title}</Link></h3>
            <p>{item.organization}{item.location ? ` · ${item.location}` : ''}</p>
          </article>)}</div>
        : <div className="empty-state"><p>No published opportunities are available right now.</p>
          <Link to="/opportunities">Check the catalogue</Link></div>}</Resource>
    </section>}
  </div>
}

export function AccountSettings() {
  const { user } = useSession()
  return <section className="dashboard-page">
    <header className="dashboard-heading"><p className="eyebrow">Account</p><h1>Settings</h1>
      <p>Review your account information and manage the available preferences.</p></header>
    <article className="panel settings-card"><h2>Account information</h2>
      <dl className="facts"><dt>Name</dt><dd>{[user.first_name, user.last_name].filter(Boolean).join(' ') || 'Not provided'}</dd>
        <dt>Email</dt><dd>{user.email}</dd></dl>
    </article>
    <article className="panel settings-card"><h2>Password management</h2>
      <p>Request a password reset link to choose a new password.</p>
      <Link className="btn btn--gold" to="/forgot-password">Reset password</Link>
    </article>
    <article className="panel settings-card"><h2>Email alerts</h2><p>Choose categories and locations for your daily digest.</p>
      <Link to="/alerts">Manage alert preferences</Link></article>
  </section>
}

export function ComingSoon({ feature, stage }) {
  return <section className="dashboard-page">
    <header className="dashboard-heading"><p className="eyebrow">Coming soon</p><h1>{feature}</h1>
      <p>This feature is planned for {stage}. For now, browse current listings and use the catalogue filters.</p>
      <Link className="btn btn--gold" to="/opportunities">Browse Opportunities</Link></header>
  </section>
}
