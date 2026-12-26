import { Component, useEffect, useRef, useState } from 'react'

class Guard extends Component { state = { bad: false }; static getDerivedStateFromError() { return { bad: true } } render() { return this.state.bad ? this.props.fallback : this.props.children } }

/** Holds the 3D scene. If 3D cannot run, a satellite picture takes its place and everything else keeps working. */
export default function Stage(props) {
  const flat = <div className="flat"><img src={`/scene/${props.lake.id}.jpg`} alt={`Satellite picture of ${props.lake.name}`} /><p>3D is not available in this browser, so this is the satellite picture. Every reading and graph still works.</p></div>
  return <Guard fallback={flat}><View {...props} flat={flat} /></Guard>
}

function View({ lake, live, camera, scene, labels, paused, flat }) {
  const host = useRef(null), marks = useRef(null), ref = useRef(null), [bad, setBad] = useState(false), [ready, setReady] = useState(false), [away, setAway] = useState(false)
  useEffect(() => { const o = new IntersectionObserver(([e]) => setAway(!e.isIntersecting)); o.observe(host.current); return () => o.disconnect() }, [])
  useEffect(() => {
    let gone = false
    import('./scene/Scene').then(({ default: Scene }) => {
      if (gone) return
      try { const s = new Scene(host.current, marks, { calm: matchMedia('(prefers-reduced-motion: reduce)').matches }); s.onfail = () => setBad(true); ref.current = s; if (import.meta.env.DEV) window.scene = s; setReady(true) } catch (e) { console.warn('3D is not available', e); setBad(true) }
    }, () => setBad(true))
    return () => { gone = true; ref.current?.dispose(); ref.current = null }
  }, [])
  useEffect(() => { if (ready) ref.current.load(lake.id, lake.path).catch((e) => { console.warn(e); setBad(true) }) }, [ready, lake.id, lake.path])
  useEffect(() => { if (ready) ref.current.go(camera) }, [ready, camera])
  useEffect(() => { if (ready) ref.current.paused = paused || away }, [ready, paused, away])
  useEffect(() => { if (ready && live) ref.current.setLive({ stage: live.stage, level: live.channels.c_level_m.now, crest: live.crest_m, scenario: live.scenario }) }, [ready, live])
  useEffect(() => { if (ready && scene.radar) ref.current.setRadar(scene.radar) }, [ready, scene.radar])
  useEffect(() => { if (ready && scene.places) ref.current.setPlaces(scene.places) }, [ready, scene.places, lake.id])
  useEffect(() => { if (ready) ref.current.setFront(scene.front) }, [ready, scene.front])
  useEffect(() => { if (ready) ref.current.setWeather(scene.mm, scene.temp) }, [ready, scene.mm, scene.temp])
  if (bad) return flat
  return (<>
    <div className="gl" ref={host} />
    {!ready && <p className="gl-wait">Building the terrain of {lake.name}</p>}
    <div className="labels" ref={marks}>{labels.map((l) => <div key={`${l.at}${l.title}`} data-at={l.at} className={`label ${l.kind || ''}`} style={{ opacity: 0 }}><div><b>{l.title}</b>{l.text && <span>{l.text}</span>}</div></div>)}</div>
  </>)
}

