// Drawn for Brim on a 24 px grid. One idea each: ice, water, the dam that holds it, and the valley below.
const Svg = ({ size = 24, children, ...p }) => (
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...p}>{children}</svg>
)
const solid = { fill: 'currentColor', stroke: 'none' }


/** The mark: two peaks holding a tarn. The tarn takes the colour of the danger, like the lake on screen. */
export const Mark = ({ size = 34 }) => <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true"><path d="M24 1c17 0 23 6 23 23s-6 23-23 23S1 41 1 24 7 1 24 1z" fill="var(--ice)" /><path d="M6 29 17.500 12.500l6 8.500 4-5L42 29z" fill="var(--ink)" /><path d="M8.500 32.500h31a15.500 10.500 0 0 1-31 0z" fill="var(--s)" stroke="var(--ink)" strokeWidth="2.200" strokeLinejoin="round" /></svg>

export const IBuoy = (p) => <Svg {...p}><path d="M5 14.500h14l-2 4.500H7z" /><path d="m9 14.500 2-8h2l2 8M10 10.500h4" /><path d="M12 6.500V3" /><path d="M2 20.500c1.700-1 3.300-1 5 0s3.300 1 5 0 3.300-1 5 0 3.300 1 5 0" /></Svg>
export const IWalk = (p) => <Svg {...p}><circle cx="10" cy="4" r="1.800" /><path d="m7 20 2.500-6-1-5L6 11M8.500 9l3 2.500 2.500.5M9.500 14l3 2 .5 4" /><path d="M14.500 20h2.500v-4h3v-4h2" /></Svg>
export const IGuide = (p) => <Svg {...p}><path d="M12 21C7 15.500 5 12.500 5 9.500a7 7 0 0 1 14 0c0 3-2 6-7 11.500z" /><path d="m9.500 9.700 1.900 1.900 3.400-3.700" /></Svg>
export const IWave = (p) => <Svg {...p}><circle cx="12" cy="12" r="1.800" {...solid} /><path d="M8.200 15.800a5.400 5.400 0 0 1 0-7.600M15.800 8.200a5.400 5.400 0 0 1 0 7.600M5.300 18.700a9.500 9.500 0 0 1 0-13.400M18.700 5.300a9.500 9.500 0 0 1 0 13.400" /></Svg>
export const IGate = (p) => <Svg {...p}><path d="M4 13.500h16V20H4zM17 13.500V4M7.500 16.700h.01M11 16.700h5" /><path d="M13.800 6.500a4 4 0 0 1 0-4M20.200 2.500a4 4 0 0 1 0 4" /></Svg>
export const IClose = (p) => <Svg {...p}><path d="m6 6 12 12M18 6 6 18" /></Svg>
export const IChev = (p) => <Svg {...p}><path d="m7 10 5 5 5-5" /></Svg>

// navigation
export const IWatch = (p) => <Svg {...p}><path d="M2 20h20" /><path d="m12.5 20 3.7-12h1.6L21 20" /><path d="M2 11c1.8-1.3 3.2-1.3 5 0s3.3 1.3 5.6 0" /><path d="M2 15.5c1.6-1.1 2.9-1.1 4.5 0s3 1.1 4.8.2" /></Svg>
export const IRadar = (p) => <Svg {...p}><path d="m13.5 3.5 3 3M11.2 5.8l3 3 2.3-2.3-3-3z" /><path d="m17.5 2.5 1.8-1M10 10 8.8 11.2" /><path d="M10.5 9.5 3 20h15z" strokeDasharray="2.5 2.4" /><path d="M2 20.5h20" /></Svg>
export const IWeather = (p) => <Svg {...p}><circle cx="16.5" cy="6.5" r="3" /><path d="M16.5 1.3v.7M21.7 6.5H21M20.2 2.8l-.5.5" /><path d="m2 19 6-9.5L11.5 15l2-2.5L18 19z" /><path d="M9 21.5v.5M13 21v1.5" /></Svg>
export const IDown = (p) => <Svg {...p}><path d="M2 4.5h4c3 0 1.5 5 5 5.5s2 5.5 5 6" /><path d="M2 8h2c3 0 1.5 5 5 5.5s2 5.5 5 6" /><path d="M16.5 11.5V8l3-2.5 3 2.5v3.5z" /></Svg>
export const IAlert = (p) => <Svg {...p}><path d="M4 10v4h3l7 4.5v-13L7 10z" /><path d="M17.5 9c1.3 1.8 1.3 4.2 0 6M20 6.5c2.6 3.3 2.6 7.7 0 11" /><path d="M7 14.5 8 20h2.5l-1-4" /></Svg>
export const IProof = (p) => <Svg {...p}><path d="M4 3v18M4 6h3M4 10h5M4 14h3M4 18h5" /><path d="m12.5 13 3 3.5L21.5 8" /></Svg>

// alert stages: the same dam, with the water in four positions
const Dam = () => <path d="m13 20 3-12.5h2L21.5 20z" />
export const SCalm = (p) => <Svg {...p}><Dam /><path d="M2 16.5h11.5" /><path d="M2 20h11" /></Svg>
export const SWatch = (p) => <Svg {...p}><Dam /><path d="M2 12.5c1.7-1.4 3.2-1.4 4.9 0s3.4 1.4 5.2 0" /><path d="M2 16.5h11.5M2 20h11" /></Svg>
export const SWarning = (p) => <Svg {...p}><Dam /><path d="M2 7.5c1.9-1.7 3.6-1.7 5.5 0s4 1.7 7.8.2" /><path d="M2 12h12.5M2 16h11.7M2 20h11" /></Svg>
export const SOutburst = (p) => <Svg {...p}><path d="m13 20 1.2-5M19.5 13.5 21.5 20" /><path d="M2 8c4.5-1.5 9 0 11.5 4.5S18.5 19 22.5 18" /><path d="M2 12.5c3.5-1 6.5.5 8.5 4M2 17c1.8-.5 3.5.5 4.5 3" /></Svg>
export const SNoData = (p) => <Svg {...p}><Dam /><path d="M2 20h11M2 15.5h2.5M7 15.5h2.5" /><path d="m4 5 5 5M9 5l-5 5" /></Svg>
export const StageIcon = ({ stage, ...p }) => { const I = { calm: SCalm, watch: SWatch, warning: SWarning, outburst: SOutburst, nodata: SNoData }[stage]; return <I {...p} /> }

// drills
export const DrillIcon = ({ id, ...p }) => ({
  normal: <Svg {...p}><path d="M2 12c1.7-1 3.3-1 5 0s3.3 1 5 0 3.3-1 5 0 3.3 1 5 0" /><path d="M5 17h14" /></Svg>,
  piping: <Svg {...p}><path d="m4 20 5-15h5l6 15z" /><path d="M2 14h6.5c2 0 2 1.7 4 1.7H22" strokeWidth="2.3" /></Svg>,
  impulse_wave: <Svg {...p}><path d="M2 3v11L9 9 6 6z" /><path d="m10 10 2 1.5M12.5 7.5l1.5 1" /><path d="M2 20c3-5 6-6 8.5-6 3 0 1.5 4 5 4s3-2 6.5-2" /></Svg>,
  overtopping: <Svg {...p}><path d="m9 20 3-10h3l5 10z" /><path d="M2 8.5h11.5c3.5 0 5 3.5 8.5 10" /><path d="M5 2.5 4.3 4.5M10 2.5l-.7 2M15 2.5l-.7 2" /></Svg>,
  seepage_heals: <Svg {...p}><path d="m4 20 5-15h5l6 15z" /><path d="M2 14h6.5" strokeWidth="2.3" /><path d="m10.5 13 2 2 3-3.5" /></Svg>,
  quake: <Svg {...p}><path d="M2 12h4l1.5-4 2.5 10 3-15 2.5 13 1.5-4h5" /></Svg>,
  sensor_fault: <Svg {...p}><path d="M12 21v-9" /><circle cx="12" cy="9.5" r="2" /><path d="M7.5 13.5a6 6 0 0 1 0-8M4.5 16a10 10 0 0 1-.5-12.5" /><path d="m16.5 6 5 5M21.5 6l-5 5" /></Svg>,
}[id])

export const IPlay = (p) => <Svg {...p}><path d="M7 4.5v15l12-7.5z" {...solid} /></Svg>
export const IPause = (p) => <Svg {...p}><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" {...solid} /></Svg>
export const IDownload = (p) => <Svg {...p}><path d="M12 3v11M7.5 10 12 14.5 16.5 10M3.5 19.5c2-1.3 3.7-1.3 5.7 0s3.7 1.3 5.7 0 3.7-1.3 5.7 0" /></Svg>
export const ICopy = (p) => <Svg {...p}><path d="M8 8h12v12H8z" /><path d="M16 4H4v12" /></Svg>
