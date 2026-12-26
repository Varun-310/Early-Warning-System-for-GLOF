import { useEffect, useState } from 'react'
import { day, num } from '../api'
import { Chart } from '../charts'
import { IPause, IPlay } from '../icons'
import { Facts, Sec } from '../ui'

const long = { day: 'numeric', month: 'long', year: 'numeric' }
const Outline = ({ shape, id, w = 1.4 }) => shape?.map((a, k) => <polygon key={`${id}${k}`} points={a.map((q) => q.join(',')).join(' ')} fill="none" stroke="var(--water)" strokeWidth={w} strokeLinejoin="round" />)
export default function Radar({ lake, radar: data, scene, put }) {
  const s = data?.series, [play, setPlay] = useState(false), i = s ? scene.pass ?? data.focus ?? s.length - 1 : 0, now = s?.[i], go = (k) => { setPlay(false); put({ pass: k }) }
  useEffect(() => () => put({ pass: undefined }), [put])
  useEffect(() => { if (now) put({ radar: now.img }) }, [now, put])
  useEffect(() => { if (!play || !s) return; const t = setTimeout(() => { if (i >= s.length - 1) setPlay(false); else put({ pass: i + 1 }) }, 4300); return () => clearTimeout(t) }, [play, i, s, put])
  if (!s) return <aside className="side"><h1>Radar images of {lake.name}</h1><p>No radar passes have been processed for this lake yet.</p></aside>
  const ev = data.event && s.findIndex((q) => q.day >= data.event), old = Math.round((Date.now() - new Date(s.at(-1).day)) / 864e5), odds = s.map((q) => Math.exp(q.lift)), days = s.map((q) => day(q.day)), marks = ev > 0 ? [{ i: ev - .5, label: data.event_label }] : [], ch = Math.round(now.area_change * 100) || 0
  const same = { xs: days, picked: i, onPick: go, marks }
  return (<>
    <aside className="side"><h1>Radar pass of {day(now.day, long)}</h1>
      <figure className="scope"><img key={now.img} src={now.img} alt={`Radar image of ${lake.name}, ${day(now.day, long)}`} /><svg viewBox="0 0 160 160" aria-hidden="true"><Outline shape={now.shape} id={i} /><path d="M8 152h25" stroke="#fff" strokeWidth="1.500" /><text x="8" y="148" fontSize="6.500" fill="#fff">500 m</text></svg></figure>
      <Facts rows={[['Open water', `${num(now.area_km2, 2)} km²`], ['Since last pass', ch === 0 ? 'no change' : `${ch > 0 ? '+' : ''}${ch}%`], ['Pass', `${i + 1} of ${s.length}`]]} />
      <button className="btn" onClick={() => { if (!play && i === s.length - 1) put({ pass: 0 }); setPlay(!play) }}>{play ? <IPause size={18} /> : <IPlay size={18} />}{play ? 'Stop the replay' : 'Replay every pass'}</button></aside>
    <section className="strip"><div className="strip-top"><h2>Outburst odds, pass by pass</h2><p className="quiet">1× is the usual level. Click a bar to open that pass.</p></div><Chart data={odds} {...same} h={innerHeight < 820 ? 150 : 190} color="var(--sky)" y1={Math.max(3, Math.ceil(Math.max(...odds)))} fmt={(v) => `${num(v, 1)}×`} refs={[{ v: 1, label: 'usual odds' }]} label="Outburst odds, pass by pass" /></section>
    <div className="body">
      <Sec title="Every pass, oldest first" note="Real Sentinel-1 radar images. Radar sees through cloud and darkness. Still water sends no echo back, so it looks black. The line is the open water the model measured."><div className="film">{s.map((q, k) => <button key={q.day} aria-pressed={k === i} onClick={() => go(k)}><span><img src={q.img} alt="" loading="lazy" /><svg viewBox="0 0 160 160" aria-hidden="true"><Outline shape={q.shape} id={k} w={3} /></svg></span>{day(q.day)}</button>)}</div></Sec>
      <Sec title="Open water, pass by pass" note="Square kilometres. A sudden drop means the lake has drained." className="c6"><Chart line data={s.map((q) => q.area_km2)} {...same} color="var(--water)" y0={0} fmt={(v) => num(v, 2)} label="Open water in square kilometres, pass by pass" /></Sec>
      <Sec title={data.note ? 'What radar saw in 2023' : 'How much weight radar has today'} className="c6">{data.note ? <p>{data.note}</p> : <p>The model compares up to four passes and looks 14 days ahead. {old > 14 ? `The newest pass here is from ${day(s.at(-1).day, long)}. The model looks 14 days ahead, so radar adds nothing to today's forecast.` : 'The newest pass is recent enough to count in the forecast.'}</p>}</Sec>
    </div></>)
}
