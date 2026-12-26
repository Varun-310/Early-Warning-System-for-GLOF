import { useLayoutEffect, useRef } from 'react'

/** One highlight that slides to whichever child is active. Every switch uses it. */
export function useGlide(dep) {
  const box = useRef(null), pill = useRef(null)
  useLayoutEffect(() => {
    const move = () => { const p = pill.current, a = box.current?.querySelector('[data-on]'); if (!p) return; p.style.opacity = a ? 1 : 0; if (a) { p.style.width = `${a.offsetWidth}px`; p.style.height = `${a.offsetHeight}px`; p.style.transform = `translate(${a.offsetLeft}px, ${a.offsetTop}px)`; const b = box.current; if (b.scrollWidth > b.clientWidth) b.scrollLeft = a.offsetLeft - (b.clientWidth - a.offsetWidth) / 2 } }
    move(); const o = new ResizeObserver(move); o.observe(box.current); document.fonts?.ready.then(move); return () => o.disconnect()
  }, [dep])
  return [box, pill]
}

export function Seg({ items, value, onPick, label, className = '' }) {
  const [box, pill] = useGlide(value)
  return <div className={`seg ${className}`} ref={box} role="group" aria-label={label}><i className="glide" ref={pill} />{items.map(([k, t, I, more]) => <button key={k} type="button" data-on={k === value || undefined} aria-pressed={k === value} onClick={() => onPick(k)} {...more}>{I && <I size={18} />}{t}</button>)}</div>
}

export const Facts = ({ rows }) => <dl className="facts">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>

/** One block of a screen: what it is, one line on how to read it, then the content. */
export const Sec = ({ title, note, tools, children, className = '' }) => <section className={`sec ${className}`}><header><div><h2>{title}</h2>{note && <p>{note}</p>}</div>{tools}</header>{children}</section>
