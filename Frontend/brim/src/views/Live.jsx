import { Link } from 'react-router-dom'
import { STAGE, day, mins, num, pct, useApi } from '../api'
import { Chart, Push } from '../charts'
import { Ladder, LakeBars, LongSection, Spark } from '../figures'
import { Facts, Sec } from '../ui'

const SLOW = { radar: 'Radar passes', weather: 'Weather this month', terrain: 'Lake and terrain' }, DAY = 145
const BANDS = [[0, 'var(--c-calm)'], [.25, 'var(--c-calm)'], [.25, 'var(--c-watch)'], [.75, 'var(--c-watch)'], [.75, 'var(--c-warning)'], [1, 'var(--c-warning)']]
export default function Live({ lake, lakes, live, weather, radar }) {
  const { data: f } = useApi(`/api/flood/${lake.id}?released=0.6`), burst = live.stage === 'outburst', blind = live.stage === 'nodata', c = live.channels, lvl = c.c_level_m.now, gone = live.outburst_minutes
  const first = live.places[0], next = live.places.find((p) => p.minutes > (gone ?? -1))
  const rows = [...live.why, ...Object.entries(live.factors).filter(([, v]) => v > 0).map(([k, v]) => ({ label: SLOW[k], push: v }))].sort((a, b) => Math.abs(b.push) - Math.abs(a.push))
  const past = live.risk_series.slice(-DAY), risk = [...Array(DAY - past.length).fill(null), ...past], me = lakes?.find((l) => l.id === lake.id)
  const front = burst && f ? lake.path[Math.max(0, f.minutes.findLastIndex((m) => m <= gone))][2] : 0, last = radar?.series?.at(-1), odds = (v) => `${num(Math.exp(v), 1)}×`
  return (<>
    <aside className="side">
      <h1>{STAGE[live.stage].line}</h1>
      <p>{burst ? (next ? `The dam broke ${mins(gone)} ago. Water reaches ${next.name} in ${mins(next.minutes - gone)}.` : 'The water has passed every mapped place.') : blind ? 'Too few readings for a forecast. Treat this as a fault to fix, not as calm.' : `${pct(live.risk)}% chance that ${lake.name} bursts in the next 24 hours, learned from simulated events.`}</p>
      <Facts rows={[...(burst || blind ? [] : [['Next 6 hours', `${pct(live.p6)}%`]]), [burst ? 'Lake below outlet' : 'Water to dam crest', lvl == null ? 'unknown' : `${num(Math.max(0, burst ? -lvl : live.crest_m - lvl), 1)} m`], ...(burst ? [] : [[first ? `Flood to ${first.name}` : 'Nearest town', first ? mins(first.minutes) : 'none mapped']])]} />
    </aside>
    <section className="strip"><div className="strip-top"><h2>Risk over the last 24 hours</h2></div>
      <Chart line data={risk} y0={0} y1={1} h={innerHeight < 820 ? 150 : 196} fmt={(v) => `${pct(v)}%`} axis={(v) => `${v * 100}%`} bands={BANDS} refs={[{ v: .25, label: 'Watch', color: 'var(--c-watch)' }, { v: .75, label: 'Warning', color: 'var(--c-warning)' }]} hours pulse label="Outburst risk over the last 24 hours" /></section>
    <div className="body">
      <Sec title="The four alert stages" note="The filled step is where this lake stands. Two readings in a row must agree before it climbs." className="c6"><Ladder stage={live.stage} /></Sec>
      <Sec title="Why the forecast stands here" note={burst ? 'The dam has gone, so the forecast has done its work.' : 'What pushes the odds up or down right now.'} className="c6">{!burst && <Push rows={rows.slice(0, 6)} />}</Sec>
      <Sec title="Four signals feed the forecast" note="Stations at the lake lead. The other three change slowly and can raise a lake to Watch, never to Warning.">
        <div className="feeds">
          <Link to="/sensors" data-zone="water"><h3>Stations</h3><Spark data={c.c_pore_kpa.series} color="var(--water)" label="Water pressure in the dam, last 24 hours" /><p><b>{blind ? 'No data' : `${pct(live.p24)}%`}</b> risk in 24 h from ten sensors alone. Drawn: water pressure in the dam.</p></Link>
          <Link to="/radar-images" data-zone="sky"><h3>Radar</h3>{radar?.series ? <Spark bars data={radar.series.map((q) => Math.exp(q.lift))} color="var(--sky)" label="Outburst odds by radar pass" /> : <span />}<p>{last ? <><b>{odds(last.lift)}</b> the usual odds on {day(last.day, { day: 'numeric', month: 'short', year: 'numeric' })}. {live.factors.radar > 0 ? 'Counted now.' : 'Not raising the forecast now.'}</> : 'No passes processed for this lake.'}</p></Link>
          <Link to="/weather" data-zone="sky"><h3>Weather</h3>{weather ? <Spark bars data={weather.scores.map((q) => q.percentile)} color="var(--sky)" label="Trigger score by day" /> : <span />}<p>{weather ? <><b>{Math.round(weather.now.percentile)} of 100</b> trigger score today. Real weather, while the station clock is simulated.</> : 'The weather service has not answered.'}</p></Link>
          <Link to="/how" data-zone="land"><h3>Lake and terrain</h3><span className="rank"><i style={{ left: `${me?.susceptibility.percentile ?? 0}%` }} /></span><p><b>Higher than {num(Math.min(99.9, me?.susceptibility.percentile ?? 0), 0)}%</b> of 9,027 mapped lakes, by size, shape and slopes. {me?.susceptibility.recorded ? 'This lake has burst before.' : ''}</p></Link>
        </div></Sec>
      <Sec title={`From ${lake.name} to the towns below`} note="Real heights along the river. Times count from the moment the dam breaks, with 60% of the lake released. The lake itself is not to scale." tools={<Link className="btn" to="/flood">Open the flood path</Link>}>
        {f ? <LongSection lake={lake} places={f.places} front={front} /> : <p>Working out the flood path.</p>}</Sec>
      <Sec title="All eight lakes now" note="Chance of an outburst in 24 hours. Change lake at the top of the screen." className="c6">{lakes && <LakeBars lakes={lakes} id={lake.id} />}</Sec>
      <Sec title={(() => { const g = Math.round((lake.area_2023_m2 / lake.area_2016_m2 - 1) * 100); return g > 2 ? `The lake grew ${g}% in about six years` : g < -2 ? `The lake shrank ${-g}% in about six years` : 'The lake has kept its size' })()} note="Open water mapped from satellites. More water behind the same dam means a bigger flood if it fails." className="c6"><Growth lake={lake} /></Sec>
    </div></>)
}

function Growth({ lake }) {
  const P = [...lake.outline_2016, ...lake.outline_2023], k = Math.cos(lake.lat * Math.PI / 180), xs = P.map((p) => p[0] * k), ys = P.map((p) => -p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0, h = Math.max(...ys) - y0, z = 400 / Math.max(w, h * 2.1), d = (o) => o.map((p) => `${((p[0] * k - x0) * z + 10).toFixed(1)},${((-p[1] - y0) * z + 10).toFixed(1)}`).join(' '), ch = (lake.area_2023_m2 / lake.area_2016_m2 - 1) * 100
  return <div className="growth"><svg viewBox={`0 0 ${w * z + 20} ${h * z + 20}`} role="img" aria-label="Lake outline in 2016-17 and in 2022-24"><polygon points={d(lake.outline_2023)} fill="var(--water)" fillOpacity=".28" stroke="var(--water)" strokeWidth="2" /><polygon points={d(lake.outline_2016)} fill="none" stroke="var(--land)" strokeWidth="2" strokeDasharray="5 5" /></svg>
    <dl className="facts"><div><dt><i className="key-dash" />2016 to 2017</dt><dd>{num(lake.area_2016_m2 / 1e6, 2)} km²</dd></div><div><dt><i className="key-fill" />2022 to 2024</dt><dd>{num(lake.area_2023_m2 / 1e6, 2)} km²</dd></div><div><dt>Change</dt><dd>{ch > 0 ? '+' : ''}{num(ch, 0)}%</dd></div><div><dt>Water held, estimated</dt><dd>{num(lake.volume_m3 / 1e6, 0)} million m³</dd></div><div><dt>Height above sea level</dt><dd>{num(lake.elevation, 0)} m</dd></div></dl></div>
}
