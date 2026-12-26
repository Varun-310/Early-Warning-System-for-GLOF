import { useState } from 'react'
import { Link } from 'react-router-dom'
import { num, useApi } from '../api'
import { Ladder } from '../figures'
import { Sec, Seg } from '../ui'

const MODE = {
  calm: ['Quiet lake', 'Meltwater collects behind a wall of loose rock that the glacier left behind, called a moraine. The lake drains through a small outlet. Nothing is wrong, but nothing solid holds the water either.', null],
  leak: ['A leak', 'Water finds a path through the loose rock and carries grains away. The path widens until the dam collapses. First signs: rising pressure in the dam, muddy water at the outlet, then tilt.', 'piping'],
  wave: ['An avalanche', 'Ice or rock falls into the lake and throws a wave over the dam, which can cut it open. This is how South Lhonak burst in 2023. First signs: a jolt and a jump in the lake level.', 'impulse_wave'],
  over: ['Overflow', 'Heavy rain or a blocked outlet lifts the lake until water runs over the top and cuts down through the dam. First signs: hours of steady rise.', 'overtopping'],
}
export default function How({ live }) {
  const { data: e } = useApi('/api/evidence'), [mode, setMode] = useState('calm'), [, text, key] = MODE[mode], s = e?.sensor, lead = key && s?.alarms.by_scenario[key].median_lead_h
  return (<div className="body">
    <div className="intro"><h1>Brim predicts when a glacial lake will burst, and how long people downstream have</h1><p>A glacial lake outburst flood can empty a lake in hours and reach the first village in minutes. A siren that starts when the dam breaks is often too late. Brim looks for the signs before that.</p><p className="quiet">The brim is the edge of a full lake. Brim exists to warn people before the water breaks out, while there is still time to leave.</p></div>
    <Sec title="How a lake bursts" note="Choose a way for the dam to fail and see where the first signs appear." tools={<Seg label="How the dam fails" value={mode} onPick={setMode} items={Object.entries(MODE).map(([k, v]) => [k, v[0]])} />}>
      <div className="scroll"><Valley mode={mode} /></div>
      <div className="cap"><p aria-live="polite">{text}</p>{lead != null && <p><b>{num(lead)} h</b> typical notice in {s.alarms.by_scenario[key].outbursts} simulated outbursts of this kind</p>}</div></Sec>
    <Sec title="What it reads, and what each signal may do" note="Weak signals are kept in their place. That rule came from testing: letting them trigger warnings added false alarms and caught nothing extra."><div className="scroll"><table><thead><tr><th>Signal</th><th>The question it answers</th><th>Learned from</th><th className="n">Score</th><th>May raise a lake to</th></tr></thead><tbody>
      <tr><td><Link to="/sensors">Stations</Link></td><td>Will the dam fail within 6 or 24 hours?</td><td>3,000 simulated runs driven by real weather</td><td className="n">{num(s?.['6h'].auroc, 2)} and {num(s?.['24h'].auroc, 2)}</td><td><b className="tag" data-stage="outburst">Outburst</b></td></tr>
      <tr><td><Link to="/radar-images">Radar</Link></td><td>Do the last four satellite passes look like the two weeks before an outburst?</td><td>{num(e?.sar?.outbursts, 0)} real outbursts and quiet periods at the same lakes</td><td className="n">{num(e?.sar?.auroc, 2)}</td><td><b className="tag" data-stage="watch">Watch</b></td></tr>
      <tr><td><Link to="/weather">Weather</Link></td><td>Is this the kind of month that has come before outbursts?</td><td>{num(e?.weather.events, 0)} real outbursts, each against six other years</td><td className="n">{num(e?.weather.auroc, 2)}</td><td><b className="tag" data-stage="watch">Watch</b></td></tr>
      <tr><td>Lake and terrain</td><td>Is this the kind of lake that has burst before?</td><td>{num(e?.susceptibility?.lakes, 0)} mapped lakes, {num(e?.susceptibility?.positives, 0)} with a recorded outburst</td><td className="n">{num(e?.susceptibility?.auroc, 2)}</td><td><b className="tag" data-stage="watch">Watch</b></td></tr>
    </tbody></table></div><p className="quiet">The score is AUROC: 0.5 is a coin toss, 1.0 is perfect. Stations are scored on simulated data, the other three on real outbursts.</p></Sec>
    <Sec title="From a reading to a warning" className="c7"><ol className="steps">
      <li><b>Measure</b><span>Three stations send ten readings every 10 minutes by long-range radio.</span></li>
      <li><b>Compare</b><span>125 features describe the last 24 hours: levels, trends, jumps and gaps.</span></li>
      <li><b>Forecast</b><span>Two models give the chance of an outburst in the next 6 and 24 hours.</span></li>
      <li><b>Check</b><span>Two readings in a row must agree before a stage goes up. A single faulty sensor cannot declare an outburst.</span></li>
      <li><b>Warn</b><span>Each settlement gets its own arrival time and the walk to safe ground, in three languages.</span></li></ol></Sec>
    <Sec title="The four stages" note="The step that is filled in is where this lake stands now." className="c5"><Ladder stage={live.stage} /></Sec>
    <Sec title="Real today" className="c6"><ul className="plain"><li>Sentinel-1 radar images of every lake shown</li><li>Weather of the last month and the week ahead</li><li>Heights, rivers, lake outlines and settlements</li><li>The outburst records that three of the models learned from</li></ul></Sec>
    <Sec title="Simulated until stations are built" className="c6"><ul className="plain"><li>All ten station readings, and the clock at the top</li><li>The outbursts that the station model learned from</li><li>The drills, which run through the same models and alert rules</li></ul><p className="quiet">Brim is a research prototype. It needs seasons of real measurements before anyone relies on it.</p></Sec>
  </div>)
}

/** A slice through the valley. Drawn, not to scale. */
function Valley({ mode }) {
  const T = ({ x, y, a = 'middle', b, children }) => <text x={x} y={y} textAnchor={a} className={`ax ${b ? 'strong' : ''}`}>{children}</text>
  return <svg className="valley" data-mode={mode} viewBox="0 0 1200 430" role="img" aria-label="A slice through the valley: glacier, lake, moraine dam with three stations, river and village">
    <defs><pattern id="vr" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><path d="M0 0V12" stroke="var(--land)" strokeOpacity=".3" /></pattern><pattern id="vt" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1.800" fill="var(--land)" /><circle cx="9" cy="8" r="1.200" fill="var(--land)" /></pattern><clipPath id="vb"><path d="M196 150 262 236C290 300 330 318 420 318H575L640 176H196Z" /></clipPath></defs>
    <path d="M0 26 70 40 150 104 262 236C290 300 330 318 420 318H760C860 326 930 366 1010 374L1200 382V430H0Z" fill="var(--rise)" /><path d="M0 60 70 78 150 140 250 256C284 312 330 326 420 326H760C860 334 930 374 1010 382L1200 390V430H0Z" fill="url(#vr)" />
    <path d="M0 26 70 40 150 104 262 236 292 268C262 262 236 238 206 200L120 132 60 86 0 74Z" fill="#d6ebec" /><path d="M70 62l26 34M126 108l22 30M182 160l20 28" stroke="var(--ink)" strokeOpacity=".4" strokeWidth="2" />
    <g clipPath="url(#vb)"><g className="water"><path d="M190 226q24-7 48 0t48 0 48 0 48 0 48 0 48 0 48 0 48 0 48 0V330H190Z" fill="var(--water)" fillOpacity=".85" /></g></g>
    <path d="M520 320 590 196H640L740 320Z" fill="var(--ink)" /><path d="M520 320 590 196H640L740 320Z" fill="url(#vt)" stroke="var(--land)" strokeWidth="2" />
    <path className="berg" d="M150 60l34-8 22 26-12 30-36 2-20-24z" fill="#d6ebec" stroke="var(--ink)" strokeWidth="2" />
    <path className="path-leak" d="M548 276C590 268 640 300 726 304" /><path className="path-over" d="M560 194C600 178 640 182 664 208L748 314" />
    <path d="M735 318C850 322 930 366 1010 374L1200 382" fill="none" stroke="var(--water)" strokeWidth="6" strokeLinecap="round" /><path className="path-flood" d="M735 318C850 322 930 366 1010 374L1200 382" />
    <g className="st" style={{ color: 'var(--water)' }}><g className="float"><path d="M424 218h40l-6 14h-28z" fill="currentColor" /><path d="M444 218v-34M434 200h20" stroke="currentColor" strokeWidth="3" /><circle cx="444" cy="180" r="5" fill="currentColor" /></g><T x={444} y={140} b>Floating station</T><T x={444} y={158}>level, rain, dam pressure</T></g>
    <g className="st" style={{ color: 'var(--land)' }}><path d="M615 196v-44M603 196l12-20 12 20" stroke="currentColor" strokeWidth="3" fill="none" /><circle cx="615" cy="148" r="5" fill="currentColor" /><T x={626} y={110} b>Dam station</T><T x={626} y={128}>tilt, vibration, air</T></g>
    <g className="st" style={{ color: 'var(--sky)' }}><path d="M790 322v-46" stroke="currentColor" strokeWidth="3" /><circle cx="790" cy="272" r="5" fill="currentColor" /><T x={802} y={234} b>Outlet station</T><T x={802} y={252}>flow, mud, water</T></g>
    <g className="orbit"><path d="M960 56h22v14h-22zM926 58h28v10h-28zM988 58h28v10h-28z" fill="var(--ice)" /><path d="M966 74 420 226M970 74 640 196" stroke="var(--ice)" strokeOpacity=".4" strokeDasharray="4 7" /></g><T x={972} y={96} b>Sentinel-1 radar</T><T x={972} y={114}>a pass about every 12 days</T>
    <path d="M1056 372v-22l16-14 16 14v22zM1096 374v-18l13-11 13 11v18zM1132 376v-24l17-14 17 14v24z" fill="var(--ice)" /><T x={1110} y={322} b>Villages</T>
    <T x={60} y={20} a="start" b>Glacier</T><T x={360} y={290} b><tspan fill="var(--ink)">Lake</tspan></T><T x={630} y={350} b>Moraine dam</T><T x={630} y={368}>loose rock, no concrete</T>
  </svg>
}
