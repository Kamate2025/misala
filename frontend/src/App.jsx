import { useEffect, useState } from 'react'
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './App.css'
import './workspace.css'
import Nav from './components/Nav'
import Welcome from './Welcome'
import Footer from './components/Footer'
import { AccountPage } from './Accounts'
import { Catalogue, PublicDetail } from './Catalogue'
import { Categories, EditorialDetail, ManagementList, NewListing, Sources } from './Management'
import { Access, dashboardFor, SessionProvider, useSession } from './session'
import { ProfileEditor, ProfileHome, Preview } from './Profile'
import { AlertPreferences, Unsubscribe } from './Alerts'
import { AccountSettings, ComingSoon, DashboardOverview, DashboardShell } from './Dashboard'
import { MatchedDetail, MatchedOpportunities } from './Matching'
import { api } from './api'
import { Notice, Page } from './ui'

function AccountLinks() {
  const { user, loading, setUser } = useSession()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  async function signOut() {
    setBusy(true); setError('')
    try {
      await api('/auth/logout/', { method: 'POST' })
      setUser(null); navigate('/', { replace: true })
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  if (loading) return null
  if (!user) return <><Link to="/sign-in" className="btn btn--ghost">Sign In</Link>
    <Link to="/register" className="btn btn--gold">Create Account</Link></>
  return <><Link className="btn btn--ghost" to={dashboardFor(user)}>Dashboard</Link>
    <button disabled={busy} className="btn btn--outline" onClick={signOut}>Sign Out</button><Notice error={error} /></>
}

function Site() {
  const location = useLocation()
  const dashboardPath = /^\/(dashboard|profile|alerts|settings|manage)(\/|$)/.test(location.pathname)
  useEffect(() => {
    if (location.pathname === '/' && location.hash) {
      document.getElementById(location.hash.slice(1))?.scrollIntoView()
    } else {
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
  }, [location.pathname, location.hash])
  return <div id="top">
    {!dashboardPath && <Nav accountLinks={<AccountLinks />} />}
    {location.state?.message && <p className="flash" role="status">{location.state.message}</p>}
    <Routes>
      <Route path="/" element={<Welcome />} />
      <Route path="/opportunities" element={<Catalogue />} />
      <Route path="/opportunities/:id" element={<PublicDetail />} />
      <Route path="/about" element={<Page title="About MISALA"><p>MISALA helps people discover opportunities, prepare a CV and receive relevant email alerts. It is a product of Kamate Group Ltd.</p></Page>} />
      <Route path="/sign-in" element={<AccountPage key="login" mode="login" />} />
      <Route path="/register" element={<AccountPage key="register" mode="register" />} />
      <Route path="/forgot-password" element={<AccountPage key="forgot" mode="forgot" />} />
      <Route path="/reset-password" element={<AccountPage key="reset" mode="reset" />} />
      <Route element={<Access />}>
        <Route element={<DashboardShell />}>
          <Route path="/dashboard" element={<DashboardOverview />} />
          <Route path="/dashboard/matched" element={<MatchedOpportunities />} />
          <Route path="/dashboard/matched/:opportunityId" element={<MatchedDetail />} />
          <Route path="/dashboard/ask-misala" element={<ComingSoon feature="Ask MISALA" stage="Stage 8" />} />
          <Route path="/profile" element={<ProfileHome />} />
          <Route path="/profile/edit" element={<ProfileEditor />} />
          <Route path="/profile/review" element={<ProfileEditor review />} />
          <Route path="/profile/preview" element={<Preview />} />
          <Route path="/alerts" element={<AlertPreferences />} />
          <Route path="/settings" element={<AccountSettings />} />
        </Route>
      </Route>
      <Route path="/unsubscribe" element={<Unsubscribe />} />
      <Route element={<Access admin />}>
        <Route element={<DashboardShell admin />}>
          <Route path="/manage" element={<DashboardOverview admin />} />
          <Route path="/manage/opportunities" element={<ManagementList />} />
          <Route path="/manage/review" element={<ManagementList queue />} />
          <Route path="/manage/opportunities/new" element={<NewListing />} />
          <Route path="/manage/opportunities/:id" element={<EditorialDetail />} />
          <Route path="/manage/sources" element={<Sources />} />
          <Route path="/manage/categories" element={<Categories />} />
        </Route>
      </Route>
      <Route path="*" element={<Page title="Page not found"><p>This address doesn’t match a MISALA page.</p><Link to="/">Return to the homepage</Link></Page>} />
    </Routes>
    {!dashboardPath && <Footer />}
  </div>
}

export default function App() {
  return <BrowserRouter><SessionProvider><Site /></SessionProvider></BrowserRouter>
}
