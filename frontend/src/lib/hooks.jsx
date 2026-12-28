import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api, errorText } from './api'

export const AppContext = createContext(null)
/** Signed-in user, toast(), theme and sign-in helpers. */
export const useApp = () => useContext(AppContext)

/** Load data from the API. Pass null as the URL to skip loading. */
export function useFetch(url, params) {
  const [state, setState] = useState({ data: null, error: null, loading: Boolean(url) })
  const latest = useRef(0)
  const key = JSON.stringify(params ?? {})

  const reload = useCallback(async () => {
    if (!url) return
    const request = ++latest.current // ignore answers that arrive out of order
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const { data } = await api.get(url, { params: JSON.parse(key) })
      if (request === latest.current) setState({ data, error: null, loading: false })
    } catch (error) {
      if (request === latest.current) setState((s) => ({ ...s, error: errorText(error), loading: false }))
    }
  }, [url, key])

  useEffect(() => {
    setState((s) => ({ ...s, data: null }))
  }, [url])
  useEffect(() => {
    reload()
    return () => { latest.current++ }
  }, [reload])
  return { ...state, reload }
}

/** Run a change, show a toast, and report whether it worked. */
export function useAction() {
  const { toast } = useApp()
  const [busy, setBusy] = useState(false)
  const run = async (task, success) => {
    setBusy(true)
    try {
      const result = await task()
      if (success) toast(success)
      return result?.data ?? true
    } catch (error) {
      toast(errorText(error), 'error')
      return false
    } finally {
      setBusy(false)
    }
  }
  return [run, busy]
}

export function useDebounced(value, delay = 300) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return settled
}
