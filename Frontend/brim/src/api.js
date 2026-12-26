import { useEffect, useRef, useState } from 'react'

export async function get(path) {
  const r = await fetch(path)
  if (!r.ok) {
    const body = await r.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : 'The Brim server did not answer')
  }
  return r.json()
}

export const post = (path, body) =>
  fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }).then((r) => {
    if (!r.ok) throw new Error('The server refused that')
    return r.json()
  })

/** Fetch once per path, or repeatedly when `every` is set. Keeps the last good data while offline. */
export function useApi(path, every) {
  const [state, set] = useState({ data: null, error: null, path: null })
  const live = useRef(0)
  useEffect(() => {
    if (!path) return
    const id = ++live.current
    let timer
    const run = async () => {
      try {
        const data = await get(path)
        if (live.current === id) set({ data, error: null, path })
      } catch (e) {
        if (live.current === id) set((s) => ({ data: s.path === path ? s.data : null, error: e.message, path }))
      }
      if (every && live.current === id) timer = setTimeout(run, every)
    }
    run()
    return () => { live.current++; clearTimeout(timer) }
  }, [path, every])
  return state.path === path ? state : { data: null, error: null }
}

export const STAGE = {
  calm: { word: 'Calm', line: 'No sign of an outburst' },
  watch: { word: 'Watch', line: 'Signals are drifting from normal' },
  warning: { word: 'Warning', line: 'An outburst is likely. Clear the river banks' },
  nodata: { word: 'No data', line: 'The stations have gone silent' },
  outburst: { word: 'Outburst', line: 'The lake has broken through. Go to high ground' },
}
export const pct = (v) => (v >= 0.995 ? '99' : v < 0.01 ? '<1' : String(Math.round(v * 100)))
export const num = (v, d = 1) => (v == null ? 'n/a' : Number(v).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d }))
export const day = (s, o = { day: 'numeric', month: 'short' }) => new Date(s).toLocaleDateString('en-GB', o)
export const clock = (s) => new Date(s).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
export const mins = (m) => (m < 60 ? `${Math.round(m)} min` : `${Math.floor(m / 60)} h ${String(Math.round(m % 60)).padStart(2, '0')}`)
