import { useState } from 'react'
import { num, useApi } from '../api'
import { Num, Reliability, Runs, Scale } from '../charts'
import { Sec, Seg } from '../ui'

const ci = (m) => `likely between ${num(m.ci95[0], 2)} and ${num(m.ci95[1], 2)}`
export default function Proof() {
  const { data: e, error } = useApi('/api/evidence'), [who, setWho] = useState('us')
  if (!e) return <div className="body"><h1>{error || 'Loading results'}</h1></div>
  const { sensor: s, sar, sar_water: w, weather: t, susceptibility: q } = e, a = s.alarms, r = who === 'us' ? [a.caught, a.quiet_runs_with_false_alarm] : [a.fixed_threshold_rule.caught, a.fixed_threshold_rule.false_alarm_runs], by = who === 'us' ? 'Brim' : 'A plain level and tilt limit'
  const real = [sar && ['Radar from orbit', sar, `Reads up to four passes and asks whether an outburst follows within 14 days. Tested on ${sar.outbursts} real outbursts at places left out of training. Lake area alone scores ${num(sar.area_only_auroc, 2)}.`, w && `The water outline overlaps mapped lakes by ${num(w.test_iou, 2)}, against ${num(w.dark_threshold_iou, 2)} for a plain darkness limit.`], ['Trigger weather', t, `Compares the month before ${t.events} real outbursts with the same place and season in six other years. The signal is real but weak.`], q && ['Lake and terrain', q, `Learns which kinds of lakes have burst before from their size, shape and slopes: ${num(q.positives, 0)} burst lakes among ${num(q.lakes, 0)}.`]].filter(Boolean)
  return (
    <div className="body">
      <div className="intro"><h1>Warned before {a.caught} of {a.outbursts} simulated outbursts</h1><p>Every result here comes from lakes or years the models never saw in training. The station readings are simulated, so expect lower scores in the field until the models learn from real ones.</p></div>
      <Sec title="Every test run, one square each" note={`${a.outbursts + a.quiet_runs} runs, each ${a.run_days} days long.`} tools={<Seg label="Rule" value={who} onPick={setWho} items={[['us', 'Brim'], ['plain', 'Plain limits']]} />}>
        <div className="runs"><div><p className="read"><b><Num v={r[0]} /></b> of {a.outbursts} outbursts warned in time</p><Runs n={a.outbursts} hit={r[0]} color="var(--water)" label={`${by} warned before ${r[0]} of ${a.outbursts} outbursts`} /></div>
          <div><p className="read"><b><Num v={r[1]} /></b> of {a.quiet_runs} quiet runs gave a false alarm</p><Runs n={a.quiet_runs} hit={r[1]} color="var(--c-warning)" label={`${by} raised a false alarm in ${r[1]} of ${a.quiet_runs} quiet runs`} /></div></div>
        <p>{a.by_scenario.seepage_heals.false_runs} of Brim's {a.quiet_runs_with_false_alarm} false alarms are leaks that later sealed themselves. While they run, they look like the real thing.</p></Sec>
      <Sec title="How much notice it gives" note="Half of the warnings came earlier than this, half later." className="c6"><table><thead><tr><th>How the dam failed</th><th className="n">Warned</th><th className="n">Typical notice</th></tr></thead><tbody>{[['overtopping', 'Water over the crest'], ['piping', 'Leak through the dam'], ['impulse_wave', 'Avalanche wave']].map(([k, n]) => { const x = a.by_scenario[k]; return <tr key={k}><td>{n}</td><td className="n">{x.caught} of {x.outbursts}</td><td className="n"><b>{num(x.median_lead_h)} h</b></td></tr> })}</tbody></table><p>AUROC is the chance that a model ranks a real case above an ordinary one. The sensor model reaches {num(s['6h'].auroc, 2)} for the next 6 hours and {num(s['24h'].auroc, 2)} for 24 hours.</p></Sec>
      <Sec title="Does 50% mean 50%?" note="On the dotted line, the forecast percentages mean what they say." className="c6"><Reliability rows={s['6h'].reliability} /></Sec>
      <Sec title="Models tested on real outbursts" note="These can raise a lake to Watch, never to Warning."><div className="models">{real.map(([n, m, x, y]) => <article key={n}><div><h3>{n}</h3><p className="read"><b>{num(m.auroc, 2)}</b> AUROC</p></div><div><Scale v={m.auroc} ci={m.ci95} name={n} /></div><p>{x} {ci(m).replace('likely', 'The true score is likely')}. {y}</p></article>)}</div>
        <p>When these three were allowed to trigger warnings, false alarms rose from {a.quiet_runs_with_false_alarm} to {s.with_lift['1.0'].quiet_runs_with_false_alarm} and no extra outburst was caught.</p></Sec>
      <footer>Research prototype, not an official warning service. Station readings are simulated. Real data: Copernicus Sentinel-1 and Sentinel-2, ERA5 and forecasts through Open-Meteo (CC BY 4.0), glacial lake outlines by Kumar and Vijay (CC BY 4.0), HMAGLOFDB (CC BY 4.0), the Glacial Lake Outburst Flood Database (CC BY 4.0) and OpenStreetMap contributors (ODbL). Copernicus DEM: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved.</footer>
    </div>)
}
