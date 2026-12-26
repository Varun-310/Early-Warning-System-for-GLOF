import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { STAGE, clock, day, mins, num, pct, post, useApi } from './api'
import { DrillIcon, IAlert, IBuoy, IChev, IClose, IDown, IGuide, IPause, IPlay, IProof, IRadar, IWatch, IWeather, Mark, StageIcon } from './icons'
import { Seg } from './ui'
import Stage from './Stage'
import Flood from './views/Flood'
import How from './views/How'
import Live from './views/Live'
import Proof from './views/Proof'
import Radar from './views/Radar'
import Sensors from './views/Sensors'
import Warnings from './views/Warnings'
import Weather from './views/Weather'

const PAGES = { '/': Live, '/sensors': Sensors, '/radar-images': Radar, '/weather': Weather, '/flood': Flood, '/warnings': Warnings, '/how': How, '/proof': Proof }
// in the order the water falls: sky, lake, valley
const NAV = [['/radar-images', 'Radar', IRadar, 'sky'], ['/weather', 'Weather', IWeather, 'sky'], ['/', 'Overview', IWatch, 'water'], ['/sensors', 'Sensors', IBuoy, 'water'], ['/flood', 'Flood path', IDown, 'land'], ['/warnings', 'Alerts', IAlert, 'land'], ['/how', 'How it works', IGuide, 'water'], ['/proof', 'Results', IProof, 'water']]
const FLAT = ['/warnings', '/how', '/proof']
const DRILL = { piping: 'Water eats a tunnel through the dam', impulse_wave: 'Falling ice throws a wave at the dam', overtopping: 'The lake rises until it spills over', seepage_heals: 'A leak starts, then closes', quake: 'Shaking, but nothing breaks', sensor_fault: 'Readings go wrong, the lake is fine' }

export default function App() {
  const [id, setId] = useState(() => localStorage.getItem('lake') || 'south-lhonak')
  const { data: lakes, error } = useApi('/api/lakes', 3000)
  const lakeId = !lakes || lakes.some((l) => l.id === id) ? id : lakes[0].id
  const { data: lake } = useApi(`/api/lakes/${lakeId}`), { data: live } = useApi(`/api/live/${lakeId}`, 1000), { data: weather, error: weatherError } = useApi(`/api/weather/${lakeId}`), { data: radar } = useApi(`/api/radar/${lakeId}`)
  const { pathname } = useLocation(), Page = PAGES[pathname], flat = !Page || FLAT.includes(pathname)
  const [scene, setScene] = useState({}), put = useCallback((s) => setScene((o) => ({ ...o, ...s })), [])
  useEffect(() => { localStorage.setItem('lake', lakeId) }, [lakeId])
  useEffect(() => { document.title = `${NAV.find(([to]) => to === pathname)?.[1] || 'Not found'}, ${lake?.name || 'Brim'}: Brim`; scrollTo(0, 0) }, [pathname, lake?.name])
  const today = weather?.days.find((d) => d.day === weather.now.day) || weather?.days.filter((d) => !d.forecast).at(-1)
  const stage = live?.stage || 'calm', burst = stage === 'outburst', c = live?.channels, small = innerWidth <= 820, r = (k, d, u) => (c?.[k].now == null ? 'no signal' : `${num(c[k].now, d)} ${u}`)
  const stations = live ? [{ at: 'buoy', title: 'Floating station', text: c.c_level_m.now < 0 ? `${num(-c.c_level_m.now, 2)} m below outlet` : r('c_level_m', 2, 'm above outlet') }, { at: 'dam', title: 'Dam station', text: `tilt ${r('a_tilt_deg', 2, 'degrees')}` }, { at: 'outlet', title: 'Outlet station', text: r('b_flow_m3s', 1, 'm³/s') }] : []
  const labels = pathname === '/flood' ? [...(small ? [] : [{ at: 'far-lake', title: lake?.name }]), ...(scene.places || []).slice(0, small ? 3 : 7).map((p) => ({ at: `p-${p.id}`, title: p.name, text: mins(p.minutes) })), ...(scene.front > 0 && scene.front < 1 ? [{ at: 'front', title: 'Flood front', kind: 'hot' }] : [])] : pathname === '/' ? stations : pathname === '/sensors' ? stations.filter((s) => s.at === (scene.station || 'buoy')) : []
  const camera = { '/sensors': scene.station || 'buoy', '/radar-images': 'radar', '/weather': 'weather', '/flood': 'flood' }[pathname] || (burst ? 'breach' : 'live')
  const odds = radar?.series?.[scene.pass ?? radar.focus ?? radar.series.length - 1]?.lift, zone = NAV.find(([to]) => to === pathname)?.[3] || 'water'
  useEffect(() => { document.documentElement.dataset.zone = zone }, [zone])
  // every 3D screen has one key figure, and it stands behind the mountain
  const key = !live ? '' : { '/': burst ? (live.outburst_minutes < 1440 ? mins(live.outburst_minutes) : `${Math.floor(live.outburst_minutes / 1440)} d`) : stage === 'nodata' ? '' : `${pct(live.risk)}%`, '/radar-images': odds == null ? '' : `${num(Math.exp(odds), 1)}×`, '/weather': weather ? String(Math.round(weather.now.percentile)) : '', '/flood': scene.firstMin != null ? mins(scene.firstMin) : '' }[pathname] || ''
  return (
    <div className="app" data-stage={stage} data-paused={live?.speed === 0 || undefined}>
      <a className="skip" href="#main">Skip to content</a>
      <header className="bar"><Link to="/" className="brand" aria-label="Brim, overview"><Mark size={40} /><b>Brim</b></Link><Places lakes={lakes} id={lakeId} pick={setId} />{live && lake && <Dock live={live} lake={lake} />}</header>
      <Fall pathname={pathname} lake={lake} />
      <p className="sr" role="status">{live && lake ? `${lake.name}: ${STAGE[stage].line}.` : ''}</p>
      <main className="view" id="main">
        <section className="stage" aria-label={`3D view of ${lake?.name || 'the lake'}`} hidden={flat}>
          <p className="key" key={`${pathname}${lakeId}`} data-long={key.length > 3 || undefined} data-risk={pathname === '/' || undefined} aria-hidden="true"><span>{key}</span></p>
          {lake && <Stage lake={lake} live={live} camera={camera} paused={flat} labels={labels} scene={{ ...scene, mm: today?.p, temp: today?.t }} />}
        </section>
        {!lake || !live ? <aside className="side"><h1>{error ? 'Waiting for the Brim server' : 'Reaching the lakes'}</h1></aside>
          : Page ? <Page key={`${lakeId}${pathname}`} {...{ lake, lakes, live, weather, weatherError, radar, scene, put }} />
            : <div className="body"><h1>Nothing at this address</h1><p><Link className="btn" to="/">Back to the overview</Link></p></div>}
      </main>
    </div>)
}

const X = (k) => (k % 2 ? 38 : 24), Y = (k) => k * 60 + 30
const RIVER = NAV.map((_, k) => (k ? `C${X(k - 1)} ${Y(k) - 28} ${X(k)} ${Y(k) - 32} ${X(k)} ${Y(k)}` : `M${X(0)} ${Y(0)}`)).join('')
/** The navigation is the river itself: from the satellite, down through the lake, to the valley. The drop marks where you are. */
function Fall({ pathname, lake }) {
  const at = NAV.findIndex(([to]) => to === pathname), high = { '/radar-images': '693 km up', '/': lake && `${num(lake.elevation, 0)} m`, '/flood': lake && `down to ${num(Math.min(...lake.path.map((p) => p[3])), 0)} m` }
  return <nav className="fall" aria-label="Main"><svg width="64" height={NAV.length * 60} aria-hidden="true"><defs><linearGradient id="river" x1="0" x2="0" y1="0" y2="1"><stop offset=".12" stopColor="var(--sky)" /><stop offset=".34" stopColor="var(--water)" /><stop offset=".48" stopColor="var(--water)" /><stop offset=".64" stopColor="var(--land)" /><stop offset=".76" stopColor="var(--land)" /><stop offset="1" stopColor="var(--ice)" stopOpacity=".4" /></linearGradient></defs><path d={RIVER} fill="none" stroke="url(#river)" strokeWidth="3" strokeLinecap="round" /><path className="flow" d={RIVER} fill="none" stroke="var(--ice)" strokeWidth="3" strokeLinecap="round" /></svg>
    {at >= 0 && <i className="drop" style={{ offsetPath: `path('${RIVER}')`, offsetDistance: `${(at / (NAV.length - 1)) * 100}%` }} />}
    {NAV.map(([to, t, I, z], k) => <NavLink key={to} to={to} end data-zone={z} style={{ '--x': `${X(k)}px` }}><i><I size={21} /></i><span>{t}{high[to] && <small>{high[to]}</small>}</span></NavLink>)}</nav>
}

/** Closes on Escape or a click outside, and hands the focus back to the button that opened it. */
function useOutside(open, close) {
  const box = useRef(null), was = useRef(false)
  useEffect(() => { if (!open) { if (was.current) box.current?.querySelector('[data-opener]')?.focus(); was.current = false; return } was.current = true; const off = (e) => { if (e.key === 'Escape' || (e.type === 'pointerdown' && !box.current?.contains(e.target))) close() }; addEventListener('keydown', off); addEventListener('pointerdown', off); return () => { removeEventListener('keydown', off); removeEventListener('pointerdown', off) } }, [open])
  return box
}

/** The one place to choose a lake. */
function Places({ lakes, id, pick }) {
  const [open, setOpen] = useState(false), box = useOutside(open, () => setOpen(false)), now = lakes?.find((l) => l.id === id)
  const alert = lakes?.filter((l) => l.id !== id && l.stage !== 'calm').length
  return <div className="places" ref={box}>
    <button className="pick" data-opener aria-expanded={open} onClick={() => setOpen(!open)}><span className="flag">{now && <StageIcon stage={now.stage} size={26} />}</span><span><b>{now?.name || 'Lakes'}</b><small>{now ? `${now.region}, ${now.country}` : 'Choose a lake'}</small></span>{alert > 0 && <span className="count">{alert} other {alert > 1 ? 'alerts' : 'alert'}</span>}<IChev size={20} data-up={open || undefined} /></button>
    {open && <div className="atlas" role="group" aria-label="Choose a lake">{lakes.map((l) => <button key={l.id} data-stage={l.stage} aria-pressed={l.id === id} onClick={() => { pick(l.id); setOpen(false) }}><img src={`/scene/${l.id}.jpg`} alt="" loading="lazy" /><span><b>{l.name}</b><small>{l.region}, {l.country}</small></span><em><StageIcon stage={l.stage} size={18} />{STAGE[l.stage].word}</em></button>)}</div>}
  </div>
}

/** The clock and the drills. Same place on every screen. */
function Dock({ live, lake }) {
  const { data: drills } = useApi('/api/drills'), [open, setOpen] = useState(false), [fail, setFail] = useState(null), box = useOutside(open, () => setOpen(false))
  const act = (p, b) => { setFail(null); post(p, b).catch((e) => setFail(e.message)) }, field = Object.keys(live.hardware).length, idle = live.scenario === 'normal'
  return <div className="dock">
    <p className="when"><b>{clock(live.clock)}</b> {day(live.clock)}<span>{field ? `${field} real sensors, rest simulated` : 'Simulated stations'}. Prototype, not a warning service</span></p>
    <Seg label="Simulation speed" value={live.speed === 0 ? 0 : live.speed > 1 ? 4 : 1} onPick={(v) => act('/api/speed', { speed: v })} items={[[0, '', IPause, { 'aria-label': 'Pause', title: 'Stop the clock' }], [1, '1×', null, { title: 'One second shows 10 minutes' }], [4, '4×', null, { title: 'One second shows 40 minutes' }]]} />
    <div className="drill" ref={box}>
      {idle ? <button className="btn solid" data-opener aria-expanded={open} onClick={() => setOpen(!open)}><IPlay size={18} />Run a drill</button>
        : <button className="btn solid" data-opener onClick={() => act(`/api/live/${lake.id}/drill`, { scenario: 'normal' })}><IClose size={18} />End drill<span className="what">{drills?.[live.scenario]}</span></button>}
      {open && <div className="menu" role="group" aria-label="Drills">{Object.entries(drills || {}).filter(([k]) => k !== 'normal').map(([k, t]) => <button key={k} aria-pressed={live.scenario === k} onClick={() => { act(`/api/live/${lake.id}/drill`, { scenario: k }); setOpen(false) }}><DrillIcon id={k} size={24} /><span><b>{t}</b><small>{DRILL[k]}</small></span></button>)}</div>}
    </div>
    {fail && <p role="alert">{fail}</p>}
  </div>
}
