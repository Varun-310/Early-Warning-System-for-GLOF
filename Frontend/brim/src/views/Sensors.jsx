import { useState } from 'react'
import { num } from '../api'
import { Chart, Num } from '../charts'
import { Facts, Sec, Seg } from '../ui'

const ST = {
  buoy: { key: 'c', name: 'Floating station', short: 'On the lake', color: 'var(--water)', text: 'Rides the water and measures how high it stands, how much rain falls on it and, through a cable, the water pressure inside the dam.', ch: [['c_level_m', 'Lake level', 'm', 2, .6, 'Above the outlet. A steady rise means the outlet cannot keep up.'], ['c_pore_kpa', 'Dam water pressure', 'kPa', 1, 8, 'Rising pressure inside the dam is an early sign of a leak.'], ['c_rain_mm', 'Rain in 10 minutes', 'mm', 1, 1, 'Heavy rain fills the lake and softens the slopes.']] },
  dam: { key: 'a', name: 'Dam station', short: 'On the dam', color: 'var(--land)', text: 'Feels the dam itself. Slow tilt means the ground is giving way. Shaking can be an earthquake, falling ice or water tunnelling through.', ch: [['a_tilt_deg', 'Dam tilt', 'degrees', 2, .8, 'Away from upright. Lasting tilt means the dam is moving.'], ['a_vibration', 'Vibration', 'counts', 0, 120, 'A sharp spike can be falling ice or an earthquake.'], ['a_air_temp_c', 'Air temperature', '°C', 1, 6, 'Above zero, the glacier feeds the lake.'], ['a_humidity_pct', 'Humidity', '%', 0, 20, 'Helps to tell rain from snow.']] },
  outlet: { key: 'b', name: 'Outlet station', short: 'At the outlet', color: 'var(--sky)', text: 'Watches what leaves the lake. More flow, or water turning muddy, can mean the dam is wearing away from inside.', ch: [['b_flow_m3s', 'Water leaving the lake', 'm³/s', 1, 3, 'A jump without rain is a warning sign.'], ['b_turbidity_ntu', 'Murkiness', 'NTU', 0, 30, 'Muddy water carries pieces of the dam.'], ['b_water_temp_c', 'Water temperature', '°C', 1, 2, 'Meltwater runs close to freezing.']] },
}

export default function Sensors({ live, scene, put }) {
  const at = scene.station || 'buoy', s = ST[at], c = live.channels, up = (q) => q.ch.filter(([k]) => c[k].now != null).length, wired = Object.keys(live.hardware).length
  const [pick, setPick] = useState({}), k = pick[at] || s.ch[0][0], [, name, unit, d, min] = s.ch.find((q) => q[0] === k)
  return (<>
    <aside className="side"><Seg label="Stations" value={at} onPick={(q) => put({ station: q })} items={Object.entries(ST).map(([q, r]) => [q, r.short])} /><h1>{s.name}</h1><p>{s.text}</p>
      <Facts rows={[['Sensors reporting', `${up(s)} of ${s.ch.length}`], ['Battery', `${live.battery[s.key]}%`], ['Reports every', '10 min']]} />
      <p className="note">{wired ? `${wired} readings come from real hardware. This is a connection test: the clock here runs faster than real time, so a forecast from real readings is not valid yet.` : 'No hardware is connected yet. A physical model of the lake stands in, driven by real 2023 weather from South Lhonak adjusted for height.'}</p></aside>
    <section className="strip"><div className="strip-top"><Seg label="Reading" value={k} onPick={(q) => setPick({ ...pick, [at]: q })} items={s.ch.map(([q, n]) => [q, n])} /><p className="read"><b>{c[k].now == null ? 'no signal' : <Num v={c[k].now} f={(v) => num(v, d)} />}</b> {c[k].now != null && unit}</p></div>
      <Chart data={c[k].series} line={k !== 'c_rain_mm'} color={s.color} min={min} h={innerHeight < 820 ? 150 : 190} fmt={(v) => num(v, d)} hours pulse={k !== 'c_rain_mm'} label={`${name}, last 24 hours`} /></section>
    <div className="body">{Object.entries(ST).map(([q, r]) => <Sec key={q} title={r.name} note={`Last 24 hours. ${up(r)} of ${r.ch.length} sensors reporting.`} tools={q !== at && <button className="btn" onClick={() => { put({ station: q }); scrollTo({ top: 0, behavior: 'smooth' }) }}>See it in 3D</button>}>
      <div className={`grid n${r.ch.length}`}>{r.ch.map(([k, name, unit, d, min, why]) => <article key={k}><h3>{name}</h3><p className="read"><b>{c[k].now == null ? 'no signal' : <Num v={c[k].now} f={(v) => num(v, d)} />}</b> {c[k].now != null && unit}</p>
        <Chart h={150} data={c[k].series} line={k !== 'c_rain_mm'} color={r.color} min={min} fmt={(v) => num(v, d)} hours pulse={k !== 'c_rain_mm'} label={`${name}, last 24 hours`} /><p className="quiet">{why}</p></article>)}</div></Sec>)}</div>
  </>)
}
