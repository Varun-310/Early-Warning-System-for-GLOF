import { day, num } from '../api'
import { Chart, Push } from '../charts'
import { Facts, Sec } from '../ui'

export default function Weather({ lake, weather: w, weatherError }) {
  if (!w) return <aside className="side"><h1>Weather at {lake.name}</h1><p>{weatherError ? `${weatherError}. The rest of the forecast keeps working without it.` : 'Asking for the last month and the week ahead.'}</p></aside>
  const d = w.days.slice(-38), split = Math.max(0, d.findIndex((q) => q.forecast) - 1), s = w.scores, sp = Math.max(0, s.findIndex((q) => q.forecast) - 1), ahead = s.filter((q) => q.forecast)
  const peak = ahead.reduce((a, b) => (b.percentile > a.percentile ? b : a), ahead[0] || s.at(-1)), p = w.now.percentile, days = d.map((q) => day(q.day)), t = d.map((q) => q.t), at = d.filter((q) => !q.forecast).at(-1), tv = t.filter((q) => q != null), month = d.filter((q) => !q.forecast).slice(-30), sum = (k) => month.reduce((a, q) => a + (q[k] ?? 0), 0)
  return (<>
    <aside className="side"><h1>{w.now.frozen ? 'Frozen, so no melt feeds the lake' : p >= 80 ? 'Weather that has come before outbursts' : p >= 50 ? 'Slightly restless weather' : 'Ordinary weather for a glacial lake'}</h1>
      <p>Trigger score {Math.round(p)} of 100 today. It peaks at {Math.round(peak.percentile)} on {day(peak.day)}.</p>
      <Facts rows={[['Mean today', `${num(at?.t, 1)} °C`], ['Rain and snow, 30 days', `${num(sum('p'), 0)} mm`], ['Days above zero', `${month.filter((q) => q.tmax > 0).length} of ${month.length}`]]} /></aside>
    <section className="strip"><div className="strip-top"><h2>Trigger score by day</h2><p className="quiet">Paler bars are forecast.</p></div><Chart data={s.map((q) => q.percentile)} xs={s.map((q) => day(q.day))} y1={100} h={innerHeight < 820 ? 150 : 190} from={sp} color="var(--sky)" fmt={(v) => String(Math.round(v))} refs={[{ v: 80, label: 'top fifth' }]} label="Trigger score by day" /></section>
    <div className="body">
      <Sec title="What makes today's score" note="The score ranks this month against 3,479 month-long windows, 497 of them just before a real outburst. On its own this model ranks an outburst month above an ordinary one about 61 times in 100." className="c6"><Push rows={w.now.drivers} /></Sec>
      <Sec title="What it can and cannot do" className="c6"><p>{w.now.frozen ? 'It has stayed below freezing for two weeks, so today the weather adds nothing to the forecast.' : 'Weather primes a lake but does not pick the day, so it can raise a lake to Watch, never to Warning.'}</p><p className="note">Real weather and forecast for this lake. The station clock at the top is simulated.</p></Sec>
      <Sec title="Temperature" note="Daily mean. Above zero, ice melts and the lake fills. The dotted part is forecast." className="c6"><Chart line data={t} xs={days} from={split} color="var(--c-warning)" y0={Math.floor(Math.min(...tv, 0))} y1={Math.ceil(Math.max(...tv, 2))} fmt={(v) => `${num(v, 0)}°`} refs={[{ v: 0, label: 'melting starts' }]} label="Daily mean temperature" /></Sec>
      <Sec title="Rain and snow" note="Millimetres of water each day. Paler bars are forecast." className="c6"><Chart data={d.map((q) => q.p)} xs={days} from={split} color="var(--sky)" y1={Math.max(5, Math.ceil(Math.max(...d.map((q) => q.p ?? 0))))} fmt={(v) => num(v, 0)} label="Rain and snow by day, in millimetres" /></Sec>
    </div></>)
}
