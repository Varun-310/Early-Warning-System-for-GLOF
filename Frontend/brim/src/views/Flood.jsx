import { useEffect, useMemo, useState } from 'react'
import { mins, num, useApi } from '../api'
import { Chart } from '../charts'
import { IPause, IPlay, IWalk } from '../icons'
import { LongSection, Spare } from '../figures'
import { Facts, Sec } from '../ui'

const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches
const rank = { city: 0, town: 1, village: 2, hamlet: 3 }
export default function Flood({ lake, live, put }) {
  const [rel, setRel] = useState(60), { data } = useApi(`/api/flood/${lake.id}?released=${rel / 100}`), [f, setF] = useState(null)
  if (data && data !== f) setF(data)
  const real = live.outburst_minutes, [t, setT] = useState(0), [play, setPlay] = useState(real == null && !calm()), [own, setOwn] = useState(false)
  const end = f?.minutes.at(-1) || 1, km = lake.path.at(-1)[2], shown = real != null && !own ? Math.min(real, end) : t
  useEffect(() => { if (!play || !f) return; let id, last = performance.now(); const go = (n) => { id = requestAnimationFrame(go); if (n - last < 45) return; const d = Math.min(.25, (n - last) / 1000); last = n; setT((v) => { const q = v + d * end / 16; return q > end * 1.12 ? 0 : q }) }; id = requestAnimationFrame(go); return () => cancelAnimationFrame(id) }, [play, f, end])
  const at = useMemo(() => { if (!f) return 0; const i = f.minutes.findIndex((m) => m >= shown); if (i < 0) return km; if (!i) return 0; const k = (shown - f.minutes[i - 1]) / (f.minutes[i] - f.minutes[i - 1] || 1); return lake.path[i - 1][2] + k * (lake.path[i][2] - lake.path[i - 1][2]) }, [f, shown, km, lake])
  const pins = useMemo(() => { const out = []; for (const p of [...(f?.places || [])].sort((a, b) => rank[a.kind] - rank[b.kind])) if (/^[\x20-\x7e]+$/.test(p.name) && out.length < 7 && out.every((o) => Math.abs(o.km - p.km) > km / 9)) out.push(p); return out.map((p) => ({ ...p, id: `${p.name}${p.km}`.replace(/\W/g, ''), f: p.km / km })) }, [f, km])
  useEffect(() => { put({ front: at / km }) }, [at, km, put])
  // once the dam has broken, only places the water has not reached yet still have time
  const gone = real ?? 0, ahead = (f?.places || []).filter((p) => real == null || p.minutes > real), least = ahead.filter((p) => p.spare_min != null).reduce((a, b) => (!a || b.spare_min < a.spare_min ? b : a), null), tight = least || ahead[0], left = tight ? tight.minutes - gone : null
  useEffect(() => { if (f) put({ places: pins, firstMin: left }) }, [f, pins, left, put])
  useEffect(() => () => put({ firstMin: undefined }), [put])
  if (!f) return <aside className="side"><h1>Working out the flood path</h1></aside>
  const first = f.places[0], spare = tight?.spare_min == null ? null : tight.spare_min - gone, late = spare != null && spare < 1, sooner = f.places.filter((p) => p.spare_min != null && p.spare_min < 1).length
  return (<>
    <aside className="side"><h1 aria-label={tight ? `${mins(left)} until water reaches ${tight.name}` : undefined}>{tight ? `until water reaches ${tight.name}` : first ? 'The water has passed every mapped place' : 'No towns are mapped on this river'}</h1>
      {tight && <p>{late ? `Walking to ground 40 m higher takes ${tight.walk_min} min, so the water wins.${real == null ? ' Only a warning before the dam breaks helps there.' : ''}` : spare == null ? 'This counts from the moment the dam breaks.' : `Walking to ground 40 m higher takes ${tight.walk_min} min. That leaves ${mins(spare)} to spare, the least on this river.`}</p>}
      <label className="range"><span>Share of the lake released</span><b>{rel}%</b><input type="range" min="10" max="100" step="5" value={rel} style={{ '--v': (rel - 10) / 90 }} onChange={(e) => setRel(+e.target.value)} /></label>
      <Facts rows={[['Water released', `${num(f.volume_m3 / 1e6, 0)} M m³`], ['Peak at the dam', `${num(f.peak_m3s, 0)} m³/s`], ['Places in the way', f.places.length]]} />
    </aside>
    <section className="strip"><div className="player"><button className="btn icon" aria-label={play ? 'Pause the flood' : 'Play the flood'} onClick={() => { setOwn(true); setPlay(!play) }}>{play ? <IPause size={18} /> : <IPlay size={18} />}</button><p className="read"><b>{shown < 1 ? 'Dam breaks' : mins(shown)}</b> {shown < 1 ? '' : 'after the dam breaks'}</p>
        <input type="range" aria-label="Time since the dam broke" min="0" max={end} step="1" value={Math.min(end, shown)} aria-valuetext={mins(shown)} style={{ '--v': Math.min(1, shown / end) }} onChange={(e) => { setOwn(true); setPlay(false); setT(+e.target.value) }} /></div>{real != null && own && <button className="btn" onClick={() => { setOwn(false); setPlay(false) }}>Follow the live drill</button>}<LongSection lake={lake} places={f.places} front={at} h={innerHeight < 820 ? 250 : 300} /></section>
    <div className="body">
      <Sec title="Can people walk clear in time?" note={sooner ? `Squares show the walk to safety, circles the water. In ${sooner} ${sooner > 1 ? 'places' : 'place'} the water arrives first.` : 'Squares show the walk to safety, circles the water. The number is the time to spare.'} className="c6"><Spare places={f.places} /></Sec>
      <Sec title="Peak flow along the river" note="Thousands of cubic metres a second. The flood weakens as it spreads." className="c6"><Chart line data={f.q} pos={lake.path.map((p) => p[2] / km)} xs={lake.path.map((p) => `${Math.round(p[2])} km`)} h={300} color="var(--sky)" y0={0} fmt={(v) => `${num(v / 1000, 1)}k`} label="Peak flow in thousands of cubic metres per second, by distance from the lake" /></Sec>
      <Sec title="Every place on the river" note="Published formulas on 30 m height data, scaled to the highest estimate of the 2023 South Lhonak flood so the times err early. A real evacuation map needs a hydraulic model. Places © OpenStreetMap contributors."><div className="scroll"><table><thead><tr><th>Settlement</th><th className="n">Distance</th><th className="n">Height</th><th className="n">Peak flow</th><th className="n">Water arrives</th><th className="n"><IWalk size={16} /> Walk</th><th className="n">To spare</th></tr></thead><tbody>{f.places.map((p) => <tr key={p.name + p.km}><td>{p.name}</td><td className="n">{num(p.km, 0)} km</td><td className="n">{num(p.elev, 0)} m</td><td className="n">{num(p.peak_m3s, 0)} m³/s</td><td className="n">{mins(p.minutes)}</td><td className="n">{p.walk_min == null ? 'none' : `${p.walk_min} min`}</td><td className="n"><b data-bad={(p.spare_min != null && p.spare_min < 20) || undefined}>{p.spare_min == null ? 'unknown' : p.spare_min < 1 ? 'none' : mins(p.spare_min)}</b></td></tr>)}</tbody></table></div></Sec>
    </div></>)
}
