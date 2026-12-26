import { useState } from 'react'
import { STAGE, clock, day, mins, useApi } from '../api'
import { ICopy, IDownload, StageIcon } from '../icons'
import { Ladder } from '../figures'
import { Sec, Seg } from '../ui'

const LANG = [['en', 'English'], ['hi', 'हिन्दी', null, { lang: 'hi' }], ['ne', 'नेपाली', null, { lang: 'ne' }]], ST = ['watch', 'warning', 'outburst']
export default function Warnings({ lake, live }) {
  const [stage, setStage] = useState(ST.includes(live.stage) ? live.stage : 'warning'), [lang, setLang] = useState('en'), [said, setSaid] = useState('')
  const { data: m } = useApi(`/api/alerts/${lake.id}/message?stage=${stage}`, stage === 'outburst' ? 5000 : 0), { data: log } = useApi('/api/alerts', 3000), text = m?.messages[lang]
  const copy = () => (!navigator.clipboard ? Promise.reject() : navigator.clipboard.writeText(text)).then(() => setSaid('Copied'), () => setSaid('Select the text to copy it')).finally(() => setTimeout(() => setSaid(''), 2500))
  return (<div className="body">
    <Sec title={`Public message for ${lake.name}`} note="Written for phones and loudspeakers: what is happening, what to do, and when water could arrive." className="c7" tools={<Seg label="Language" value={lang} onPick={setLang} items={LANG} />}>
      <Seg label="Alert stage" value={stage} onPick={setStage} items={ST.map((s) => [s, STAGE[s].word])} />
      <div className="msg" data-stage={stage} lang={lang}><StageIcon stage={stage} size={40} /><p key={stage + lang}>{text || 'Writing the message.'}</p></div>
      <div className="row"><a className="btn solid" href={`/api/alerts/${lake.id}/cap.xml?stage=${stage}`} download><IDownload size={18} />Alert file</a><button className="btn" onClick={copy} disabled={!text}><ICopy size={18} />{said || 'Copy text'}</button></div><span role="status" className="sr">{said}</span>
      <p className="note">Nothing is sent from here. The file follows the Common Alerting Protocol and is marked as an exercise. Native speakers should check the Hindi and Nepali first.</p></Sec>
    <Sec title="When each stage starts" note="Two readings in a row raise a lake one stage. Six bring it back down." className="c5"><Ladder stage={live.stage} /></Sec>
    <Sec title="Who the message is for" note="Settlements on the river, in the order the water would reach them." className="c5"><div className="scroll"><table><thead><tr><th>Settlement</th><th className="n">Water after</th><th className="n">Walk to safety</th></tr></thead><tbody>{live.places.slice(0, 12).map((p) => <tr key={p.name + p.minutes}><td>{p.name}</td><td className="n">{mins(p.minutes)}</td><td className="n">{p.walk_min == null ? 'none mapped' : `${p.walk_min} min`}</td></tr>)}</tbody></table></div></Sec>
    <Sec title="Stage changes at all lakes" note="Newest first, on the simulated clock." className="c7">{log?.length ? <ol className="log">{log.slice(0, 14).map((r, i) => <li key={r.at + r.lake + i} data-stage={r.stage}><StageIcon stage={r.stage} size={26} /><b>{r.name}</b><span>{STAGE[r.was].word} to {STAGE[r.stage].word.toLowerCase()}</span><small>{day(r.at)}, {clock(r.at)}</small></li>)}</ol> : <p>All lakes have stayed calm. Run a drill to see stages change here.</p>}</Sec>
  </div>)
}
