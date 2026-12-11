import { useState } from 'react'
import { Link, Navigate, useNavigate, useLocation } from 'react-router-dom'
import { api } from './api'
import { dashboardFor, useSession } from './session'
import { Field, Notice, Page } from './ui'

const titles = { register: 'Create Account', login: 'Sign In', forgot: 'Forgot Password', reset: 'Reset Password' }
const paths = { register: 'register', login: 'login', forgot: 'forgot-password', reset: 'reset-password' }

function PasswordField({ label, name, autoComplete }) {
  const [visible, setVisible] = useState(false)
  return <div className="password-field">
    <Field label={label} name={name} type={visible ? 'text' : 'password'} autoComplete={autoComplete} required />
    <button type="button" className="password-toggle" aria-pressed={visible}
      onClick={() => setVisible(value => !value)}>{visible ? 'Hide' : 'Show'} password</button>
  </div>
}

export function AccountPage({ mode }) {
  const { user, setUser, loading, error: sessionError } = useSession()
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const [uid, token] = location.hash.slice(1).split('/')
  if (user && (mode === 'login' || mode === 'register')) return <Navigate to={dashboardFor(user)} replace />

  async function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    setError(''); setMessage(''); setBusy(true)
    if (mode === 'reset') { data.set('uid', uid); data.set('token', token) }
    try {
      const result = await api('/auth/' + paths[mode] + '/', { method: 'POST', data })
      if (mode === 'login') {
        setUser(result.user)
        const from = location.state?.from
        navigate(from ? from.pathname + from.search + from.hash : dashboardFor(result.user), { replace: true })
      } else if (mode === 'register' || mode === 'reset') {
        if (mode === 'reset') setUser(null)
        navigate('/sign-in', { replace: true, state: { message: result.detail, from: location.state?.from } })
      } else setMessage(result.detail)
    } catch (err) {
      setError(err.message)
    } finally { setBusy(false) }
  }

  const register = mode === 'register'
  const reset = mode === 'reset'
  return <Page title={titles[mode]} narrow>
    {register && <p>Browse opportunities today. Your account will unlock personalized features as they roll out.</p>}
    {mode === 'forgot' && <p>Enter your account email to request a password reset link.</p>}
    <Notice error={error || sessionError}>{message}</Notice>
    <form className="panel form" onSubmit={submit}>
      {register && <div className="form-row">
        <Field label="First name" name="first_name" maxLength={150} autoComplete="given-name" required />
        <Field label="Last name" name="last_name" maxLength={150} autoComplete="family-name" required />
      </div>}
      {!reset && <Field label="Email" name="email" type="email" autoComplete="email" required />}
      {mode !== 'forgot' && <PasswordField label={reset ? 'New password' : 'Password'}
        name={register ? 'password1' : reset ? 'new_password1' : 'password'}
        autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />}
      {(register || reset) && <PasswordField label="Confirm password" name={reset ? 'new_password2' : 'password2'}
        autoComplete="new-password" />}
      {mode === 'login' && <>
        <Link to="/forgot-password">Forgot Password</Link>
      </>}
      <button className="btn btn--gold" disabled={busy || loading || !!sessionError}>
        {mode === 'forgot' ? 'Send reset link' : titles[mode]}
      </button>
    </form>
    <div className="actions">{mode === 'login'
      ? <Link to="/register" state={location.state}>Create Account</Link>
      : <Link to="/sign-in" state={location.state}>Sign In</Link>}</div>
  </Page>
}
