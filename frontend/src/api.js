import { useCallback, useEffect, useState } from 'react'

const base = import.meta.env.VITE_API_BASE || '/api'

export async function api(path, { method = 'GET', data, signal } = {}) {
  const headers = { Accept: 'application/json' }
  let body
  if (method !== 'GET') {
    const cookie = document.cookie.split('; ').find(value => value.startsWith('csrftoken='))
    headers['X-CSRFToken'] = cookie?.slice('csrftoken='.length) || ''
    if (data instanceof FormData) body = data
    else if (data !== undefined) {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(data)
    }
  }
  const response = await fetch(base + path, { method, headers, body, signal, credentials: 'same-origin', cache: 'no-store' })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    const fields = Object.entries(result.errors || result).map(([field, messages]) =>
      (field === 'non_field_errors' ? '' : field.replaceAll('_', ' ') + ': ') +
      (Array.isArray(messages) ? messages.join(' ') : String(messages)))
    const message = result.detail || fields.join(' ') || `Request failed (${response.status}).`
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return result
}

export function useResource(path) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState({})
  const reload = useCallback(() => setVersion(value => value + 1), [])
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    api(path, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setResult({ path, version, data }) })
      .catch(error => { if (!controller.signal.aborted) setResult({ path, version, error }) })
    return () => controller.abort()
  }, [path, version])
  if (result.path !== path || result.version !== version) return { loading: true, reload }
  return { ...result, reload }
}
