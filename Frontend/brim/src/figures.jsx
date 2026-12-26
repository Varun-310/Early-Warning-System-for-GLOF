import { useState } from 'react'
import { STAGE, mins, num, pct } from './api'
import { useWidth } from './charts'
import { StageIcon } from './icons'

/** The river from the lake to the last mapped place, drawn from the 30 m height model. Heights and distances are real. */
export function LongSection({ lake, places, front, h = 330, onWalk }) {
  const [ref, W] = useWidth(1100), [i, set] = useState(null), P = lake.path, small = W < 620, basin = small ? 46 : 104, L = 52 + basin, R = W - 14, T = small ? 92 : 104, B = h - 28
  const km = P.at(-1)[2], top = P[0][3], low = Math.min(...P.map((p) => p[3])), pad = (top - low) * .1, x = (k) => L + (k / km) * (R - L), y = (e) => B - ((e - low + pad) / (top - low + pad)) * (B - T)
  const line = P.map((p, k) => `${k ? 'L' : 'M'}${x(p[2]).toFixed(1)} ${y(p[3]).toFixed(1)}`).join(''), wet = front > 0 ? P.filter((p) => p[2] <= front).map((p, k) => `${k ? 'L' : 'M'}${x(p[2]).toFixed(1)} ${y(p[3]).toFixed(1)}`).join('') : ''
  const y0 = y(top), step = top - low > 2400 ? 1000 : 500, ticks = []; for (let e = Math.ceil(low / step) * step; e < top; e += step) ticks.push(e)
  const at = (k) => P.reduce((a, b) => (Math.abs(b[2] - k) < Math.abs(a[2] - k) ? b : a)), order = { city: 0, town: 1, village: 2, hamlet: 3 }, gap = small ? 74 : 86
  // label the biggest places that fit; every place still gets its tick
  const named = []; for (const p of [...places].sort((a, b) => order[a.kind] - order[b.kind] || a.km - b.km)) if (/^[\x20-\x7e]+$/.test(p.name) && named.every((q) => Math.abs(x(q.km) - x(p.km)) > gap)) named.push(p)
  const move = (e) => { const k = ((e.clientX - ref.current.getBoundingClientRect().left - L) / (R - L)) * km; set(k < 0 || k > km ? null : at(k)) }
  return <div className="chart" ref={ref} style={{ height: h }} onPointerMove={move} onPointerDown={move} onPointerLeave={() => set(null)} role="img" aria-label={`Height profile from ${lake.name} at ${num(top, 0)} metres down ${num(km, 0)} kilometres of river. ${named.map((p) => `${p.name}, ${num(p.km, 0)} km, water after ${mins(p.minutes)}`).join('. ')}`}>
    <svg width={W} height={h}>
      <defs><linearGradient id="fall" gradientUnits="userSpaceOnUse" x1={L} x2={R} y1="0" y2="0"><stop stopColor="var(--water)" /><stop offset=".45" stopColor="var(--sky)" /><stop offset="1" stopColor="var(--land)" /></linearGradient><pattern id="rock" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><path d="M0 0V9" stroke="var(--land)" strokeOpacity=".28" /></pattern><pattern id="till" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="var(--land)" /><circle cx="6" cy="6" r=".8" fill="var(--land)" /></pattern></defs>
      {ticks.map((e) => <g key={e}><path d={`M${L - basin} ${Math.round(y(e)) + .5}H${R}`} stroke="var(--line)" /><text className="ax" x={L - basin - 8} y={y(e) + 4} textAnchor="end">{num(e, 0)}</text></g>)}
      <path d={`M${L - basin} ${y0 - 40}Q${L - basin * .72} ${y0 + 26} ${L - basin * .4} ${y0 + 26}Q${L - 14} ${y0 + 26} ${L - 9} ${y0 - 12}L${L + 5} ${y0 - 12}L${L + 12} ${y(at(12 / (R - L) * km)[3]).toFixed(1)}${line.replace(/^M[^L]*L/, 'L')}V${B}H${L - basin}Z`} fill="var(--rise)" />
      <path d={`M${L} ${y0}${line.slice(1).replace(/^[^L]*/, '')}V${B}H${L - basin}V${y0 + 26}H${L}Z`} fill="url(#rock)" />
      <path d={`M${L - basin * .86} ${y0 - 4}H${L - 11}Q${L - 14} ${y0 + 26} ${L - basin * .4} ${y0 + 26}Q${L - basin * .68} ${y0 + 26} ${L - basin * .86} ${y0 - 4}Z`} fill="var(--s)" className="tide" />
      <path d={`M${L - 16} ${y0 + 24}L${L - 9} ${y0 - 12}H${L + 5}L${L + 15} ${y0 + 24}Z`} fill="url(#till)" stroke="var(--land)" />
      <path d={line} fill="none" stroke="url(#fall)" strokeWidth="3.500" strokeLinejoin="round" /><path d={line} className="flow" fill="none" stroke="var(--ice)" strokeWidth="2.500" />
      {wet && <path d={wet} fill="none" stroke="var(--c-outburst)" strokeWidth="5" strokeLinejoin="round" strokeLinecap="round" />}
      <text className="ax" x={L - basin * .5} y={y0 - 46} textAnchor="middle" style={{ fill: 'var(--ice)', fontWeight: 600 }}>{small ? 'Lake' : lake.name}</text>{!small && <text className="ax" x={L - basin * .5} y={y0 - 30} textAnchor="middle">{num(lake.elevation, 0)} m</text>}
      {places.map((p) => <circle key={p.name + p.km} cx={x(p.km)} cy={y(at(p.km)[3])} r={named.includes(p) ? 5 : 3} fill={front >= p.km ? 'var(--c-outburst)' : 'var(--land)'} stroke="var(--ink)" strokeWidth="1.500" />)}
      {named.map((p) => { const px = x(p.km), end = px > R - 80, hit = front >= p.km; return <g key={p.name + p.km}><path d={`M${px} 56V${y(at(p.km)[3]) - 7}`} stroke={hit ? 'var(--c-outburst)' : 'var(--dim)'} strokeOpacity=".6" strokeDasharray="2 4" /><text className="ax" x={end ? R : px} y="14" textAnchor={end ? 'end' : 'middle'} style={{ fill: hit ? 'var(--c-outburst)' : 'var(--ice)', fontWeight: 600 }}>{p.name}</text><text className="ax" x={end ? R : px} y="30" textAnchor={end ? 'end' : 'middle'}>{mins(p.minutes)}</text>{p.walk_min != null && !small && <text className="ax" x={end ? R : px} y="46" textAnchor={end ? 'end' : 'middle'}>walk {p.walk_min} min</text>}</g> })}
      {(small ? [0, .5, 1] : [0, .25, .5, .75, 1]).map((f) => <text key={f} className="ax" x={x(f * km)} y={h - 6} textAnchor={f === 1 ? 'end' : f ? 'middle' : 'start'}>{num(f * km, 0)} km</text>)}
      {i && <><path d={`M${x(i[2])} ${T}V${B}`} stroke="var(--dim)" strokeOpacity=".5" /><circle cx={x(i[2])} cy={y(i[3])} r="5" fill="var(--water)" stroke="var(--ink)" strokeWidth="2" /></>}
    </svg>
    {i && <div className="tip" style={{ transform: `translate(${Math.max(80, Math.min(W - 80, x(i[2])))}px, ${B - 34}px) translateX(-50%)` }}><b>{num(i[3], 0)} m</b> {num(i[2], 0)} km from the lake</div>}
  </div>
}

/** For each place: when the water comes against how long the walk to safety takes. */
export function Spare({ places, max = 12 }) {
  const [ref, W] = useWidth(560), rows = places.filter((p) => p.walk_min != null).sort((a, b) => a.spare_min - b.spare_min).slice(0, max), H = 27, name = Math.min(120, W * .3), L = name + 10, R = W - 70, hi = Math.max(60, ...rows.map((p) => p.minutes)), lo = 3, x = (m) => L + (Math.log(Math.max(lo, m) / lo) / Math.log(hi / lo)) * (R - L)
  if (!rows.length) return <p className="quiet">No walking times are mapped for this river.</p>
  return <div className="chart" ref={ref} role="img" aria-label={rows.map((p) => `${p.name}: water in ${mins(p.minutes)}, walk ${p.walk_min} minutes`).join('. ')}><svg width={W} height={rows.length * H + 26}>
    {[5, 15, 30, 60, 120, 240].filter((m) => m <= hi * 1.02).map((m) => <g key={m}><path d={`M${x(m)} 0V${rows.length * H}`} stroke="var(--line)" /><text className="ax" x={x(m)} y={rows.length * H + 18} textAnchor="middle">{m < 60 ? `${m} min` : `${m / 60} h`}</text></g>)}
    {rows.map((p, k) => { const y = k * H + H / 2, bad = p.spare_min < 1, c = bad ? 'var(--c-outburst)' : 'var(--water)'; return <g key={p.name + p.km}><text className="ax" x={name} y={y + 4} textAnchor="end" style={{ fill: 'var(--ice)' }}>{p.name.length > 15 ? `${p.name.slice(0, 14)}.` : p.name}</text><path className="reveal" d={`M${x(p.walk_min)} ${y}H${x(p.minutes)}`} stroke={c} strokeWidth="4" strokeOpacity=".5" /><rect x={x(p.walk_min) - 5} y={y - 5} width="10" height="10" fill="var(--land)" /><circle cx={x(p.minutes)} cy={y} r="6" fill={c} /><text className="ax" x={W} y={y + 4} textAnchor="end" style={{ fill: bad ? c : 'var(--ice)', fontWeight: 600 }}>{bad ? 'too late' : mins(p.spare_min)}</text></g> })}
  </svg></div>
}

const RULE = { outburst: 'Two stations agree the dam has gone', warning: '75% or more, from stations alone', watch: '25% or more, from any signal', calm: 'Below 25%', nodata: 'Too few readings' }
/** The alert stages as a depth gauge. The filled step is where this lake stands. */
export const Ladder = ({ stage }) => <ol className="ladder">{[...(stage === 'nodata' ? ['nodata'] : []), 'outburst', 'warning', 'watch', 'calm'].map((s) => <li key={s} data-stage={s} data-now={s === stage || undefined} aria-current={s === stage || undefined}><StageIcon stage={s} size={24} /><span><b>{STAGE[s].word}</b><small>{RULE[s]}</small></span></li>)}</ol>

/** Forecast risk at every watched lake, side by side. */
export const LakeBars = ({ lakes, id }) => <ul className="lakes">{[...lakes].sort((a, b) => (b.risk ?? 0) - (a.risk ?? 0)).map((l) => <li key={l.id} data-stage={l.stage} data-now={l.id === id || undefined}><span>{l.name}</span><i><u style={{ transform: `scaleX(${l.risk ?? 0})` }} /></i><b>{l.stage === 'nodata' ? 'no data' : l.stage === 'outburst' ? 'burst' : `${pct(l.risk)}%`}</b></li>)}</ul>

/** A small trend without axes; the number beside it carries the value. */
export function Spark({ data, color, bars, h = 54, label }) {
  const [ref, W] = useWidth(220), v = data.filter((d) => d != null), lo = bars ? 0 : Math.min(...v), hi = Math.max(...v, lo + 1e-6), y = (d) => h - 3 - ((d - lo) / (hi - lo)) * (h - 8), n = data.length
  return <div ref={ref} role="img" aria-label={label}><svg width={W} height={h} style={{ display: 'block' }}><path d={`M0 ${h - .5}H${W}`} stroke="var(--line)" />{bars ? data.map((d, k) => d != null && <rect key={k} x={(k + .19) * W / n} width={W / n * .62} y={y(d)} height={h - y(d)} fill={color} />) : <path className="reveal" d={data.map((d, k) => (d == null ? '' : `${k && data[k - 1] != null ? 'L' : 'M'}${(k / (n - 1) * W).toFixed(1)} ${y(d).toFixed(1)}`)).join('')} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />}</svg></div>
}
