import { useEffect, useId, useRef, useState } from 'react'

const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Real pixel width, so chart text is never stretched and always lines up. */
export function useWidth(start = 320) {
  const ref = useRef(null), [w, set] = useState(start)
  useEffect(() => { const o = new ResizeObserver(([e]) => set(Math.max(120, Math.round(e.contentRect.width)))); o.observe(ref.current); return () => o.disconnect() }, [])
  return [ref, w]
}

/** A number that glides to its next value. */
export function Num({ v, f = (x) => x.toFixed(0) }) {
  const [s, set] = useState(v), at = useRef(v)
  useEffect(() => {
    if (v == null || still()) { at.current = v; set(v); return }
    const a = at.current ?? v, t0 = performance.now(); let id
    const step = (t) => { const k = Math.min(1, (t - t0) / 600), e = 1 - (1 - k) ** 4; at.current = a + (v - a) * e; set(at.current); if (k < 1) id = requestAnimationFrame(step) }
    id = requestAnimationFrame(step); return () => cancelAnimationFrame(id)
  }, [v])
  return s == null ? 'no data' : f(s)
}

const ago = (m) => (m === 0 ? 'now' : m < 60 ? `${m} min ago` : `${(m / 60).toFixed(1).replace('.0', '')} h ago`)
const path = (pts) => { let d = '', pen = false; for (const [x, y] of pts) { if (y == null) { pen = false; continue } d += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true } return d }

const fill = (pts, B) => { const runs = []; let r = []; for (const p of pts) { if (p[1] == null) { if (r.length > 1) runs.push(r); r = [] } else r.push(p) } if (r.length > 1) runs.push(r); return runs.map((q) => `${path(q)}L${q.at(-1)[0].toFixed(1)} ${B}L${q[0][0].toFixed(1)} ${B}Z`).join('') }
const split = (pts, from) => (from > 0 ? [pts.slice(0, from + 1), pts.slice(from)] : [pts])

/**
 * The one chart. Amounts that start at zero are drawn as a row of thin cores; readings that hover
 * around a level are drawn as a line, because bars cut off below would mislead.
 */
export function Chart({ data, xs, pos, h = 190, line, color = 'var(--s)', bands, y0, y1, min = 0, fmt = (v) => v.toFixed(1), axis = fmt, tint, refs = [], marks = [], pins = [], from, picked, onPick, label, pulse, hours }) {
  const [ref, W] = useWidth(900), [i, set] = useState(null), id = useId().replace(/\W/g, ''), n = data.length, v = data.filter((d) => d != null)
  let lo = y0 ?? (line ? Math.min(...v, Infinity) : 0), hi = y1 ?? Math.max(...v, -Infinity)
  if (!v.length) { lo = 0; hi = 1 }
  if (hi - lo < min) { const m = (hi + lo) / 2; if (y0 == null && line) lo = m - min / 2; hi = lo + min }
  if (hi === lo) hi = lo + 1
  const L = 44, R = W - 8, T = pins.length ? 52 : 14, B = h - 26, slot = (R - L) / n
  const x = (k) => (pos ? L + pos[k] * (R - L) : line ? L + (n === 1 ? .5 : k / (n - 1)) * (R - L) : L + (k + .5) * slot), y = (d) => (d == null ? null : B - ((d - lo) / (hi - lo)) * (B - T))
  const near = (px) => { if (pos) { let b = 0; pos.forEach((_, k) => { if (Math.abs(x(k) - px) < Math.abs(x(b) - px)) b = k }); return b } return Math.max(0, Math.min(n - 1, line ? Math.round(((px - L) / (R - L)) * (n - 1)) : Math.floor((px - L) / slot))) }
  const move = (e) => set(near(e.clientX - ref.current.getBoundingClientRect().left))
  const key = (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); onPick(Math.max(0, Math.min(n - 1, (picked ?? n - 1) + d))) } }
  const pts = data.map((d, k) => [x(k), y(d)]), end = data.findLastIndex((q) => q != null), bw = Math.max(1.5, Math.min(14, (pos ? (R - L) / n : slot) * .62)), col = (k) => tint?.(data[k], k) || color
  const every = xs ? Math.max(1, Math.ceil(n / Math.max(2, Math.floor((R - L) / 92)))) : 0, step = W < 560 ? 12 : 6
  return (
    <div className="chart" ref={ref} onPointerMove={move} onPointerDown={move} onPointerLeave={() => set(null)} onClick={(e) => onPick?.(near(e.clientX - ref.current.getBoundingClientRect().left))} style={{ height: h, cursor: onPick ? 'pointer' : undefined }} tabIndex={onPick ? 0 : undefined} onKeyDown={onPick && key} role={onPick ? 'slider' : 'img'} aria-label={label} aria-valuenow={onPick ? picked : undefined} aria-valuemin={onPick ? 0 : undefined} aria-valuemax={onPick ? n - 1 : undefined} aria-valuetext={onPick ? `${xs?.[picked]}: ${data[picked] == null ? 'no data' : fmt(data[picked])}` : undefined}>
      <svg width={W} height={h}>
        {[lo, (lo + hi) / 2, hi].map((t) => <g key={t}><text className="ax" x={L - 10} y={y(t) + 4} textAnchor="end">{t === 0 ? 0 : axis(t)}</text><path d={`M${L} ${Math.round(y(t)) + .5}H${R}`} stroke="var(--line)" /></g>)}
        <defs><linearGradient id={id} gradientUnits="userSpaceOnUse" x1="0" x2="0" y1={B} y2={T}>{(bands || [[0, color], [1, color]]).map(([o, c], k) => <stop key={k} offset={o} stopColor={c} />)}</linearGradient><linearGradient id={`${id}f`} x1="0" x2="0" y1="0" y2="1"><stop stopColor="#fff" stopOpacity=".34" /><stop offset="1" stopColor="#fff" stopOpacity=".03" /></linearGradient><mask id={`${id}m`} maskUnits="userSpaceOnUse" x="0" y="0" width={W} height={h}><rect y={T} width={W} height={B - T} fill={`url(#${id}f)`} /></mask></defs>
        <path d={`M${L} ${B + .5}H${R}`} stroke="var(--line)" />
        {refs.map((r) => <g key={r.label}><path d={`M${L} ${Math.round(y(r.v)) + .5}H${R}`} stroke={r.color || 'var(--dim)'} strokeOpacity=".8" strokeDasharray="4 5" strokeLinecap="round" /></g>)}
        {from > 0 && <g><path d={`M${x(from) + slot / 2} ${T - 4}V${B}`} stroke="var(--line)" /><text className="ax halo" x={x(from) + slot / 2 + 8} y={T + 5}>forecast</text></g>}
        <g className="reveal" key={label}>
          {line ? <><path d={fill(pts, B)} fill={`url(#${id})`} mask={`url(#${id}m)`} />{split(pts, from).map((q, k) => <path key={k} d={path(q)} fill="none" stroke={`url(#${id})`} strokeWidth="2.200" strokeLinejoin="round" strokeLinecap="round" strokeDasharray={k ? '2 6' : undefined} />)}</>
            : pts.map(([px, py], k) => <rect key={k} x={px - bw / 2} y={py == null ? B - 2 : Math.min(py, B - 2)} width={bw} height={py == null ? 2 : Math.max(2, B - py)} rx={Math.min(bw / 2, 3)} fill={py == null ? 'var(--line)' : col(k)} opacity={(i == null || i === k ? 1 : .4) * (from != null && k > from ? .5 : 1)} />)}
        </g>
        {refs.map((r) => <text key={r.label} className="ax halo" x={L + 2} y={y(r.v) - 7} style={{ fill: r.color }}>{r.label}</text>)}
        {marks.map((m) => <g key={m.label}><path d={`M${x(Math.floor(m.i)) + (x(Math.ceil(m.i)) - x(Math.floor(m.i))) * (m.i % 1)} ${T - 8}V${B}`} stroke="var(--c-outburst)" strokeWidth="1.500" /><text className="ax halo" x={x(Math.floor(m.i)) + slot / 2 + 8} y={T - 1} style={{ fill: 'var(--c-outburst)' }}>{m.label}</text></g>)}
        {pins.map((p) => { const px = L + p.f * (R - L), a = px > R - 90 ? 'end' : 'start', dx = a === 'end' ? -8 : 8; return <g key={p.id} style={{ color: p.hit ? 'var(--c-outburst)' : 'var(--ice)' }}><path d={`M${px} 6V${B}`} stroke="currentColor" strokeOpacity=".45" /><text className="ax" x={px + dx} y="15" textAnchor={a} style={{ fill: 'currentColor', fontWeight: 600 }}>{p.name}</text><text className="ax" x={px + dx} y="31" textAnchor={a}>{p.text}</text></g> })}
        {onPick && picked != null && y(data[picked]) != null && <circle cx={x(picked)} cy={y(data[picked])} r="6" fill="var(--s)" stroke="var(--ink)" strokeWidth="3" />}
        {pulse && end >= 0 && <g className="end" style={{ transform: `translate(${pts[end][0]}px, ${pts[end][1]}px)` }}><circle className="ping" r="5" fill="var(--s)" /><circle r="5" fill="var(--s)" stroke="var(--ink)" strokeWidth="2.500" /></g>}
        {every > 0 && xs.map((t, k) => k % every === 0 && x(k) < R - 20 && <text key={k} className="ax" x={x(k)} y={h - 6} textAnchor={k === 0 && line ? 'start' : 'middle'}>{t}</text>)}
        {hours && Array.from({ length: 24 / step + 1 }, (_, k) => k * step).map((q) => <text key={q} className="ax" x={R - (q / 24) * (R - L)} y={h - 6} textAnchor={q === 0 ? 'end' : q === 24 ? 'start' : 'middle'}>{q ? `${q} h ago` : 'now'}</text>)}
        {i != null && line && y(data[i]) != null && <><path d={`M${x(i)} ${T}V${B}`} stroke="var(--dim)" strokeOpacity=".5" /><circle cx={x(i)} cy={y(data[i])} r="4.500" fill={color} stroke="var(--ink)" strokeWidth="2" /></>}
      </svg>
      {i != null && <div className="tip" style={{ transform: `translate(${Math.max(64, Math.min(W - 64, x(i)))}px, ${Math.max(0, (y(data[i]) ?? B) - 42)}px) translateX(-50%)` }}><b>{data[i] == null ? 'no data' : fmt(data[i])}</b> {xs ? xs[i] : ago((n - 1 - i) * 10)}</div>}
    </div>
  )
}

/** What pushes the forecast up or down, as change in the odds. */
export function Push({ rows }) {
  const m = Math.max(.8, ...rows.map((r) => Math.abs(r.push)))
  return <ul className="push">{rows.map((r) => <li key={r.label}><span>{r.label}</span><b>{r.push > 0 ? 'raises' : 'lowers'} the odds {Math.exp(Math.abs(r.push)).toFixed(1)}×</b><i><u style={{ transform: `scaleX(${(Math.abs(r.push) / m).toFixed(3)})`, background: r.push > 0 ? 'var(--s)' : 'var(--dim)' }} /></i></li>)}</ul>
}

/** One small square for every test run, so nothing hides behind a percentage. */
export function Runs({ n, hit, color, label }) {
  const [ref, W] = useWidth(600), s = W < 500 ? 11 : 14, cols = Math.floor(W / s), a = s - 3.5
  const d = (from, to) => { let q = ''; for (let k = from; k < to; k++) q += `M${(k % cols) * s + 1.5} ${((k / cols) | 0) * s}h${a - 3}q1.500 0 1.500 1.500v${a - 3}q0 1.500-1.500 1.500h-${a - 3}q-1.500 0-1.500-1.500v-${a - 3}q0-1.500 1.500-1.500z`; return q }
  return <div ref={ref} role="img" aria-label={label}><svg width={W} height={Math.ceil(n / cols) * s} style={{ display: 'block' }}><path d={d(0, n)} fill="var(--line)" /><path key={hit} className="reveal" d={d(0, hit)} fill={color} /></svg></div>
}

/** AUROC on a common scale with its likely range. */
export function Scale({ v, ci, name }) {
  const p = (a) => `${Math.max(0, (a - .5) / .5) * 100}%`
  return <div className="scale" role="img" aria-label={`${name}: ${v}. 0.5 is a coin toss, 1 is perfect`}><div>{ci && <i style={{ left: p(ci[0]), right: `${100 - Math.max(0, (ci[1] - .5) / .5) * 100}%` }} />}<b style={{ left: p(v) }} /></div><p><span>0.5, a coin toss</span><span>1.0, perfect</span></p></div>
}

/** Forecast against what happened: on the diagonal, the percentages mean what they say. */
export function Reliability({ rows, h = 300 }) {
  const [ref, W] = useWidth(), L = 44, R = W - 12, T = 12, B = h - 44, x = (v) => L + v * (R - L), y = (v) => B - v * (B - T), top = Math.max(...rows.map((r) => r.n))
  return <div className="chart" ref={ref} style={{ height: h }} role="img" aria-label="Forecast risk against how often an outburst followed"><svg width={W} height={h}>
    {[0, .5, 1].map((t) => <g key={t}><path d={`M${L} ${y(t)}H${R}`} stroke="var(--line)" /><text className="ax" x={L - 10} y={y(t) + 4} textAnchor="end">{t * 100}%</text><text className="ax" x={x(t)} y={B + 18} textAnchor={t === 1 ? 'end' : t ? 'middle' : 'start'}>{t * 100}%</text></g>)}
    <path d={`M${x(0)} ${y(0)}L${x(1)} ${y(1)}`} stroke="var(--dim)" strokeDasharray="1 6" strokeLinecap="round" /><path className="reveal" d={path(rows.map((r) => [x(r.predicted), y(r.observed)]))} fill="none" stroke="var(--ice)" strokeWidth="2.200" />
    {rows.map((r) => <circle key={r.predicted} cx={x(r.predicted)} cy={y(r.observed)} r={3 + 5 * Math.sqrt(Math.log(r.n + 1) / Math.log(top + 1))} fill="var(--c-calm)" stroke="var(--ink)" strokeWidth="2.500"><title>{`Forecast ${(r.predicted * 100).toFixed(0)}%, happened ${(r.observed * 100).toFixed(0)}% of ${r.n}`}</title></circle>)}
    <text className="ax" x={(L + R) / 2} y={h - 6} textAnchor="middle">forecast risk, against how often it burst</text></svg></div>
}
