import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { buoy, damStation, outletStation, satellite } from './models'
import { fallFrag, fallVert, farFrag, farVert, riverFrag, riverVert, routeFrag, routeVert, terrainShader, waterFrag, waterVert } from './glsl'

const KM = .001, TALL = 1.3, HALF = 4.608, SUN = new THREE.Vector3(-.52, .62, .42).normalize()
/** The same accents as the interface: the lake shows the danger. */
const LIGHT = { calm: '#4fe3cf', watch: '#ffd23f', warning: '#ff8b2e', outburst: '#ff4a3d', nodata: '#9aa8bd' }
const ease = (t) => (t < .5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2)
const lerp = THREE.MathUtils.lerp, clamp = THREE.MathUtils.clamp

/** Everything drawn in 3D. React only calls the set... methods; a failure here never touches the rest of the app. */
export default class Scene {
  constructor(host, labels, { calm = false } = {}) {
    this.host = host; this.labels = labels; this.still = calm; this.anchors = {}; this.stage = 'calm'; this.view = 'live'; this.t = 0; this.alive = true; this.level = 0; this.levelTo = 0
    this.front = 0; this.frontTo = 0; this.far = 0; this.dropped = 0; this.scanFrom = null; this.touched = false
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' })
    this.ratio = 2; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.12
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.shadowMap.autoUpdate = false
    host.appendChild(r.domElement); r.domElement.setAttribute('aria-hidden', 'true')
    const s = this.s = new THREE.Scene(), env = new THREE.PMREMGenerator(r)
    this.envTex = env.fromScene(new RoomEnvironment(), .04).texture; s.environment = this.envTex; s.environmentIntensity = .42; env.dispose()
    this.cam = new THREE.PerspectiveCamera(30, 1, .02, 120)
    this.sun = new THREE.DirectionalLight('#fff1dc', 2.55); this.sun.position.copy(SUN).multiplyScalar(14); this.sun.castShadow = true
    this.sun.shadow.mapSize.set(2048, 2048); Object.assign(this.sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 2, far: 30 }); this.sun.shadow.bias = -.0006; this.sun.shadow.normalBias = .02
    s.add(this.sun, new THREE.HemisphereLight('#d9ecf5', '#6d6a60', .75))
    this.tint = new THREE.Color(LIGHT.calm); this.near = new THREE.Group(); this.farG = new THREE.Group(); this.farG.visible = false; s.add(this.near, this.farG)
    this.sat = satellite(); this.sat.scale.setScalar(.62); this.sat.traverse((o) => { o.castShadow = false }); s.add(this.sat)
    const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3)); bg.setAttribute('a', new THREE.BufferAttribute(new Float32Array([1, .15, .15]), 1))
    this.beam = new THREE.Mesh(bg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { uOn: { value: 0 }, uTint: { value: this.tint } }, vertexShader: 'attribute float a; varying float v; void main(){ v = a; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }', fragmentShader: 'varying float v; uniform float uOn; uniform vec3 uTint; void main(){ gl_FragColor = vec4(uTint, (.06 + v * .4) * uOn); }' })); this.beam.frustumCulled = false; s.add(this.beam)
    const c = this.ctl = new OrbitControls(this.cam, r.domElement); c.enableDamping = true; c.dampingFactor = .07; c.enablePan = false; c.minDistance = .35; c.maxDistance = 24; c.maxPolarAngle = 1.5; c.autoRotateSpeed = .28
    c.addEventListener('start', () => { this.touched = true; this.tween = null })
    this.wheel = (e) => { if (!e.ctrlKey && !this.touched) e.stopImmediatePropagation() }
    this.ro = new ResizeObserver(() => this.size()); this.ro.observe(host); this.size()
    r.domElement.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.onfail?.() })
    this.clock = performance.now(); this.slow = 0
    const loop = (now) => { if (!this.alive) return; this.raf = requestAnimationFrame(loop); if (!document.hidden && !this.paused) this.frame(now) }
    this.raf = requestAnimationFrame(loop)
  }

  size() { const w = this.host.clientWidth || 1, h = this.host.clientHeight || 1; this.w = w; this.h = h; this.r.setPixelRatio(Math.min(this.ratio, devicePixelRatio, Math.sqrt(2.1e6 / (w * h)))); this.r.setSize(w, h); this.cam.aspect = w / h; this.cam.fov = w / h < 1 ? 42 : 30
    // keep the subject in the free part of the screen, clear of the text on the left and the graph below
    const l = w > 820 ? Math.min(w * .42, 640) : 0, b = w > 820 ? h * .23 : -h * .1; this.cam.setViewOffset(w, h, -l / 2, b / 2 - (w > 820 ? 36 : 0), w, h) }

  async load(id, path) {
    const job = this.job = Symbol(), tl = new THREE.TextureLoader(), bin = (f) => fetch(f).then((q) => { if (!q.ok) throw new Error(`${f} is missing`); return q.arrayBuffer() }).then((b) => new Uint16Array(b))
    const [m, z, fz] = await Promise.all([fetch(`/scene/${id}.json`).then((q) => q.json()), bin(`/scene/${id}.bin`), bin(`/scene/${id}-far.bin`)])
    const tex = await tl.loadAsync(`/scene/${id}.jpg`).catch(() => null)
    if (this.job !== job || !this.alive) return
    this.clear(); this.meta = m; this.path = path
    this.buildNear(m, z, tex); this.buildFar(m, fz, path); this.go(this.view, true); this.r.shadowMap.needsUpdate = true
  }

  buildNear(m, z, tex) {
    const n = m.n, base = m.min - 330, Y = (e) => (e - base) * KM * TALL, H = new Float32Array(n * n)
    for (let i = 0; i < z.length; i++) H[i] = m.min + (z[i] / 65535) * (m.max - m.min)
    const at = (x, zz) => { const c = clamp(x / HALF * .5 + .5, 0, 1) * (n - 1), r = clamp(zz / HALF * .5 + .5, 0, 1) * (n - 1), i = Math.min(n - 2, c | 0), j = Math.min(n - 2, r | 0), a = c - i, b = r - j, k = j * n + i; return Y(lerp(lerp(H[k], H[k + 1], a), lerp(H[k + n], H[k + n + 1], a), b)) }
    this.at = at; this.waterY = Y(m.level)
    const P = new Float32Array(n * n * 3), U = new Float32Array(n * n * 2), I = new Uint32Array((n - 1) ** 2 * 6), px = (i) => (i / (n - 1) * 2 - 1) * HALF
    let q = 0
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = j * n + i; P.set([px(i), Y(H[k]), px(j)], k * 3); U.set([i / (n - 1), 1 - j / (n - 1)], k * 2); if (i < n - 1 && j < n - 1) { I.set([k, k + n, k + 1, k + 1, k + n, k + n + 1], q); q += 6 } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeVertexNormals()
    if (tex) { tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 16 }
    const none = new THREE.DataTexture(new Uint8Array([90, 90, 90, 255]), 1, 1); none.needsUpdate = true
    this.u = { uSarA: { value: none }, uSarB: { value: none }, uSar: { value: 0 }, uScan: { value: -99 }, uScanOn: { value: 0 }, uBed: { value: this.waterY }, uSarHalf: { value: m.sar_m * KM / 2 }, uGrey: { value: 0 }, uScanCol: { value: this.tint } }
    const mt = new THREE.MeshStandardMaterial({ map: tex, color: tex ? '#ffffff' : '#9b988c', roughness: .93, envMapIntensity: .55, transparent: true }); terrainShader(mt, this.u)
    const land = new THREE.Mesh(g, mt); land.castShadow = land.receiveShadow = true; land.renderOrder = -1; this.near.add(land)
    // lake
    const dt = new Uint8Array(n * n); for (let i = 0; i < dt.length; i++) dt[i] = clamp((m.level - H[i]) / 120, 0, 1) * 255
    const depth = new THREE.DataTexture(dt, n, n, THREE.RedFormat); depth.minFilter = depth.magFilter = THREE.LinearFilter; depth.needsUpdate = true
    const sh = new THREE.Shape(m.outline.map(([x, y]) => new THREE.Vector2(x * KM, -y * KM))), wg = new THREE.ShapeGeometry(sh); wg.rotateX(-Math.PI / 2)
    this.wu = { uDepth: { value: depth }, uTime: { value: 0 }, uHalf: { value: HALF }, uRing: { value: 0 }, uDark: { value: 0 }, uRingAt: { value: new THREE.Vector2(...this.farShore(m)) }, uSun: { value: SUN }, uTint: { value: this.tint } }
    this.water = new THREE.Mesh(wg, new THREE.ShaderMaterial({ uniforms: this.wu, vertexShader: waterVert, fragmentShader: waterFrag, transparent: true, side: THREE.DoubleSide })); this.water.position.y = this.waterY; this.near.add(this.water)
    this.river(m, at)
    // stations
    const put = (o, [x, zz], s, y) => { o.scale.setScalar(s); o.position.set(x * KM, y ?? at(x * KM, zz * KM), zz * KM); this.near.add(o); return o }
    this.buoy = put(buoy(), m.buoy, .115, this.waterY); this.dam = put(damStation(), m.dam, .115); this.outlet = put(outletStation(), m.outlet, .115)
    const a = m.river[Math.min(8, m.river.length - 1)], b = m.outlet; this.outlet.rotation.y = -Math.atan2(a[1] - b[1], a[0] - b[0]); const off = 60 * KM; this.outlet.position.x -= Math.cos(this.outlet.rotation.y) * off; this.outlet.position.z += Math.sin(this.outlet.rotation.y) * off; this.outlet.position.y = at(this.outlet.position.x, this.outlet.position.z)
    const top = (o, h) => o.position.clone().add(new THREE.Vector3(0, h, 0)); this.anchors = { buoy: top(this.buoy, .25), dam: top(this.dam, .25), outlet: top(this.outlet, .25) }
    // rain or snow
    const N = 5200, fp = new Float32Array(N * 3), fs = new Float32Array(N); for (let i = 0; i < N; i++) { fp.set([(Math.random() * 2 - 1) * HALF, Math.random() * 4.2, (Math.random() * 2 - 1) * HALF], i * 3); fs[i] = Math.random() }
    const fg = new THREE.BufferGeometry(); fg.setAttribute('position', new THREE.BufferAttribute(fp, 3)); fg.setAttribute('aSeed', new THREE.BufferAttribute(fs, 1))
    this.fu = { uTime: { value: 0 }, uSnow: { value: 1 }, uAmount: { value: 0 }, uSize: { value: 52 } }; this.fall = new THREE.Points(fg, new THREE.ShaderMaterial({ uniforms: this.fu, vertexShader: fallVert, fragmentShader: fallFrag, transparent: true, depthWrite: false })); this.fall.position.y = .6; this.near.add(this.fall)
    if (this.want.sar) this.setRadar(this.want.sar, true)
  }

  want = {}
  to = new THREE.Color()

  farShore(m) { const o = m.river[0]; return m.outline.reduce((a, b) => (Math.hypot(b[0] - o[0], b[1] - o[1]) > Math.hypot(a[0] - o[0], a[1] - o[1]) ? b : a)).map((v) => v * KM) }

  river(m, at) {
    const raw = m.river.map(([x, y]) => new THREE.Vector3(x * KM, 0, y * KM)), end = raw.at(-1), prev = raw.at(-2)
    raw[raw.length - 1] = end.clone().add(end.clone().sub(prev).setLength(.03)).clamp(new THREE.Vector3(-HALF, 0, -HALF), new THREE.Vector3(HALF, 0, HALF))
    const pts = new THREE.CatmullRomCurve3(raw.filter((_, i) => i % 2 === 0 || i === raw.length - 1), false, 'centripetal').getSpacedPoints(520)
    let y = this.waterY; for (const p of pts) { p.x = clamp(p.x, -HALF, HALF); p.z = clamp(p.z, -HALF, HALF); y = Math.min(y, at(p.x, p.z) + .012); p.y = Math.max(y, at(p.x, p.z) + .006) }
    const last = pts.at(-1), out = Math.abs(last.x) > Math.abs(last.z) ? [Math.sign(last.x), 0] : [0, Math.sign(last.z)], onEdge = Math.max(Math.abs(last.x), Math.abs(last.z)) > HALF - .08
    if (onEdge) for (let i = 1; i <= 60; i++) { const t = i / 60; pts.push(new THREE.Vector3(last.x + out[0] * (.03 + .16 * Math.sqrt(t)), lerp(last.y, .02, t * t * .55 + t * .45), last.z + out[1] * (.03 + .16 * Math.sqrt(t)))) }
    const n = pts.length, pos = new Float32Array(n * 6), ac = new Float32Array(n * 4), sd = new Float32Array(n * 2), al = new Float32Array(n * 2), ix = []; let len = 0; const L = [0]; for (let i = 1; i < n; i++) L.push(len += pts[i].distanceTo(pts[i - 1]))
    for (let i = 0; i < n; i++) { const d = pts[Math.min(n - 1, i + 3)].clone().sub(pts[Math.max(0, i - 3)]); let ax = -d.z, az = d.x; const l = Math.hypot(ax, az); if (l < .02) { ax = -out[1]; az = out[0] } else { ax /= l; az /= l } for (let s = 0; s < 2; s++) { const k = i * 2 + s; pos.set([pts[i].x, pts[i].y, pts[i].z], k * 3); ac.set([ax, az], k * 2); sd[k] = s * 2 - 1; al[k] = L[i] / len } if (i < n - 1) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 2, i * 2 + 1, i * 2 + 3) }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aAcross', new THREE.BufferAttribute(ac, 2)); g.setAttribute('aSide', new THREE.BufferAttribute(sd, 1)); g.setAttribute('aAlong', new THREE.BufferAttribute(al, 1)); g.setIndex(ix)
    this.ru = { uTime: { value: 0 }, uFront: { value: -.1 }, uWide: { value: .085 }, uLen: { value: len }, uTint: { value: this.tint } }
    const r = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: this.ru, vertexShader: riverVert, fragmentShader: riverFrag, transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 })); r.frustumCulled = false; r.renderOrder = 2; this.near.add(r)
    this.mid = pts[Math.min(60, n - 1)]
  }

  buildFar(m, z, path) {
    const f = m.far, S = 9.2 / Math.max(f.w_km, f.h_km), W = f.w_km * S, D = f.h_km * S, Y = (e) => .25 + (e - f.min) * KM * S * 2.6
    const n = f.w, r = f.h, P = new Float32Array(n * r * 3), A = new Float32Array(n * r), I = []; const px = (i) => (i / (n - 1) - .5) * W, pz = (j) => (j / (r - 1) - .5) * D, e = (k) => f.min + (z[k] / 65535) * (f.max - f.min)
    for (let j = 0; j < r; j++) for (let i = 0; i < n; i++) { const k = j * n + i; P.set([px(i), Y(e(k)), pz(j)], k * 3); A[k] = e(k); if (i < n - 1 && j < r - 1) I.push(k, k + n, k + 1, k + 1, k + n, k + n + 1) }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('aH', new THREE.BufferAttribute(A, 1)); g.setIndex(I); g.computeVertexNormals()
    this.farG.add(new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { uSun: { value: SUN }, uSize: { value: new THREE.Vector2(W / 2, D / 2) } }, vertexShader: farVert, fragmentShader: farFrag, transparent: true })))
    const [x0, y0, x1, y1] = f.bounds, at = (x, zz) => { const i = clamp(Math.round((x / W + .5) * (n - 1)), 0, n - 1), j = clamp(Math.round((zz / D + .5) * (r - 1)), 0, r - 1); let y = 0; for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) y = Math.max(y, Y(e(clamp(j + a, 0, r - 1) * n + clamp(i + b, 0, n - 1)))); return y }
    this.farAt = (lon, lat, up = 0) => { const x = ((lon - x0) / (x1 - x0) - .5) * W, zz = ((y1 - lat) / (y1 - y0) - .5) * D; return new THREE.Vector3(x, at(x, zz) + up, zz) }
    const cur = new THREE.CatmullRomCurve3(path.filter((_, i) => i % 2 === 0 || i === path.length - 1).map((q) => this.farAt(q[0], q[1], .012))); this.route = cur
    this.tu = { uFront: { value: 0 }, uTime: { value: 0 }, uCalm: { value: new THREE.Color('#dcebf0') }, uHot: { value: new THREE.Color(LIGHT.outburst) } }
    this.farG.add(new THREE.Mesh(new THREE.TubeGeometry(cur, 700, .026, 8), new THREE.ShaderMaterial({ uniforms: this.tu, vertexShader: routeVert, fragmentShader: routeFrag })))
    const pin = this.farAt(path[0][0], path[0][1]); const ball = new THREE.Mesh(new THREE.SphereGeometry(.07, 24, 16), new THREE.MeshStandardMaterial({ color: '#dcebf0', roughness: .3 })); ball.position.copy(pin); this.farG.add(ball); this.anchors['far-lake'] = pin.clone().add(new THREE.Vector3(0, .12, 0))
    this.pins = []; if (this.want.places) this.setPlaces(this.want.places)
  }

  setPlaces(places) {
    this.want.places = places; if (!this.farAt) return
    for (const p of this.pins || []) this.farG.remove(p); this.pins = []
    for (const p of places) { const v = this.farAt(p.lon, p.lat), o = new THREE.Mesh(new THREE.CylinderGeometry(.034, .034, .16, 14), new THREE.MeshStandardMaterial({ color: '#dcebf0', roughness: .5 })); o.position.copy(v).add(new THREE.Vector3(0, .08, 0)); o.userData.f = p.f; this.farG.add(o); this.pins.push(o); this.anchors[`p-${p.id}`] = v.clone().add(new THREE.Vector3(0, .2, 0)) }
  }

  setLive({ stage, level, crest, scenario, front }) {
    if (scenario === 'impulse_wave' && this.scenario && this.scenario !== scenario && this.wu) this.wu.uRing.value = .01
    this.scenario = scenario; this.stage = stage
    if (level != null) this.levelTo = level > 0 ? level * .011 * TALL : Math.max(level, -60) * KM * TALL * 1.6
    this.frontTo = front ?? 0
  }

  setWeather(mm, temp) { this.want.mm = mm; this.want.temp = temp }
  setFront(f) { this.farFront = f }

  /** Drape a radar pass. The satellite flies over and the new image appears behind its beam. */
  setRadar(url, now) {
    this.want.sar = url; if (!this.u || this.shown === url) return
    new THREE.TextureLoader().load(url, (t) => { if (!this.alive || this.want.sar !== url || !this.u) return; t.anisotropy = 8; this.u.uSarA.value = this.shown ? this.u.uSarB.value : t; this.u.uSarB.value = t; this.shown = url; if (now || this.still) this.u.uScan.value = 99; else this.scanFrom = this.t })
  }

  shot(view) {
    if (!this.meta) return null
    const V = (x, y, z) => new THREE.Vector3(x, y, z), b = this.buoy.position, d = this.dam.position, o = this.outlet.position, tall = this.w / this.h < 1 ? .95 : 1
    const flow = V(this.meta.river.at(-1)[0], 0, this.meta.river.at(-1)[1]).normalize()
    const look = (p, dist, el, side = .5) => { const a = Math.atan2(flow.z, flow.x) + side; return [V(p.x + Math.cos(a) * dist * Math.cos(el), p.y + dist * Math.sin(el), p.z + Math.sin(a) * dist * Math.cos(el)), p.clone()] }
    // close-ups stand wherever no slope blocks the view of the station
    const close = (p, dist, el, side) => { let best, room = -9; for (const k of [0, .4, -.4, .8, -.8, 1.3, -1.3, 1.9, -1.9, 2.6]) { const s = look(p, dist, el, side + k); let free = 9; for (let i = 3; i <= 14; i++) { const q = p.clone().lerp(s[0], i / 10); free = Math.min(free, q.y - this.at(q.x, q.z)) } if (free > room + .03) { room = free; best = s } if (free > .1) break } return best }
    const mid = b.clone().lerp(d, .4)
    const s = { live: look(V(mid.x * .55, mid.y - .25, mid.z * .55), 16.6 * tall, .46, .5), buoy: close(b.clone().add(V(0, .08, 0)), .84 * tall, .24, .8), dam: close(d.clone().add(V(0, .09, 0)), .85 * tall, .3, .7), outlet: close(o.clone().add(V(0, .09, 0)), .85 * tall, .34, .9), breach: look(d.clone().lerp(b, .55), 6.4 * tall, .5, .55),
      radar: [V(b.x * .4 + .01, this.waterY + 10.6 * tall, 6 * tall), V(0, this.waterY - .1, .15)], weather: look(V(0, this.waterY + .2, 0), 14 * tall, .3, .9), flood: [V(7.6 * tall, 12.2 * tall, 9.4 * tall), V(0, .2, .2)] }
    return s[view] || s.live
  }

  go(view, cut) {
    this.view = view; const to = this.shot(view); if (!to) return
    const far = view === 'flood' ? 1 : 0
    if (cut || this.still || this.farG.visible !== !!far) { this.farG.visible = !!far; this.near.visible = !far; if (!cut && !this.still) { this.cam.position.copy(to[0]).multiplyScalar(1.22); this.ctl.target.copy(to[1]); this.host.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 420, easing: 'ease-out' }); this.start(to, 1500) } else { this.cam.position.copy(to[0]); this.ctl.target.copy(to[1]); this.tween = null } } else this.start(to, 1900)
    this.touched = false
  }
  start(to, ms) { this.tween = { t: 0, ms, a: this.cam.position.clone(), b: to[0], c: this.ctl.target.clone(), d: to[1] } }

  frame(now) {
    const gap = (now - this.clock) / 1000, dt = Math.min(.1, gap); this.clock = now; this.t += dt
    // drop resolution on a slow graphics chip, but not when the browser itself is holding frames back
    if (gap > .045 && gap < .3) this.slow++; else this.slow = Math.max(0, this.slow - .25); if (this.slow > 40 && this.ratio > .8) { this.ratio *= .8; this.size(); this.slow = 0 }
    const run = this.still ? 0 : 1, t = this.t * run
    if (this.tween) { const w = this.tween; w.t += dt * 1000 / w.ms; const k = ease(Math.min(1, w.t)); this.cam.position.lerpVectors(w.a, w.b, k); if (w.a.distanceTo(w.b) > 3) this.cam.position.y += Math.sin(k * Math.PI) * .35; this.ctl.target.lerpVectors(w.c, w.d, k); if (w.t >= 1) this.tween = null }
    this.ctl.autoRotate = !this.still && !this.touched && !this.tween && ['live', 'weather', 'buoy'].includes(this.view); this.ctl.update(dt)
    if (this.meta) {
      const y = this.waterY, u = this.u, radar = this.view === 'radar' ? 1 : 0
      this.level = lerp(this.level, this.levelTo, 1 - Math.exp(-dt * 1.4)); this.water.position.y = y + this.level; u.uBed.value = y + Math.min(0, this.level) - .004
      this.wu.uTime.value = this.ru.uTime.value = this.tu.uTime.value = this.fu.uTime.value = t; if (this.wu.uRing.value) this.wu.uRing.value = this.wu.uRing.value > 14 ? 0 : this.wu.uRing.value + dt
      const bob = Math.sin(t * 1.5) * .0035 + Math.sin(t * 2.3 + 1) * .002, kick = this.wu.uRing.value ? Math.sin(this.wu.uRing.value * 7) * .02 * Math.exp(-Math.abs(this.wu.uRing.value - 2.4)) : 0
      this.buoy.position.y = y + this.level + bob + kick; this.buoy.rotation.set(Math.sin(t * 1.1) * .045 + kick * 6, Math.sin(t * .23) * .5, Math.cos(t * 1.37) * .05)
      this.anchors.buoy.y = this.buoy.position.y + .25; const out = this.stage === 'outburst'; this.front = out ? Math.min(1.1, this.front + dt * .24) : -.1; this.ru.uFront.value = this.front
      this.dam.rotation.z = lerp(this.dam.rotation.z, out ? .42 : 0, 1 - Math.exp(-dt * 2)); const pulse = Math.pow(.5 + .5 * Math.sin(t * (out ? 9 : 2.6)), 3)
      for (const o of [this.buoy, this.dam, this.outlet]) { o.userData.lamp.emissive.set(LIGHT[this.stage] || LIGHT.calm); o.userData.lamp.emissiveIntensity = .6 + pulse * 5 }
      this.water.visible = u.uSar.value < .4
      u.uSar.value = lerp(u.uSar.value, radar && this.shown ? .96 : 0, 1 - Math.exp(-dt * 4)); u.uGrey.value = lerp(u.uGrey.value, radar * .75, 1 - Math.exp(-dt * 4))
      // the satellite: a slow free loop, or a scan on request
      const sweeping = radar && this.scanFrom != null; let z
      if (sweeping) { const k = (this.t - this.scanFrom) / 3.4; z = lerp(3.2, -3.2, k); if (k > 1) { this.scanFrom = null; this.free = this.t } u.uScan.value = z } else { const k = ((this.t - (this.free || -2)) % 26) / 11; z = lerp(6.2, -10, k); if (!radar) u.uScan.value = z; else u.uScan.value = -99 }
      if (radar && !sweeping) u.uSarA.value = u.uSarB.value
      const show = this.view !== 'flood' && !['buoy', 'dam', 'outlet'].includes(this.view) && !this.still && z > -9.5; this.sat.visible = show; this.sat.position.set(radar ? -2.2 : -3.1, y + (radar ? 3.6 : 4.3), z); this.sat.rotation.set(0, 0, 0)
      const on = show && Math.abs(z) < (radar ? 1.75 : HALF); this.beam.visible = on; this.beamOn = lerp(this.beamOn || 0, on ? 1 : 0, .15); this.beam.material.uniforms.uOn.value = this.beamOn * (radar ? .9 : .5); u.uScanOn.value = this.beamOn * (radar ? 1 : .55)
      if (on) { const a = this.beam.geometry.attributes.position, h = radar ? 1.6 : 2.4, s = this.sat.position; a.setXYZ(0, s.x + .16, s.y - .1, z); a.setXYZ(1, -h, this.at(-h, z), z); a.setXYZ(2, h, this.at(h, z), z); a.needsUpdate = true }
      const mm = this.want.mm ?? 0, wet = this.view === 'weather' ? clamp(.35 + mm / 12, .35, 1) * (mm > .1 ? 1 : 0) : clamp(mm / 14, 0, .5); this.fu.uSnow.value = (this.want.temp ?? -1) < 1 ? 1 : 0; this.fu.uAmount.value = lerp(this.fu.uAmount.value, this.still ? 0 : wet, 1 - Math.exp(-dt * 2)); this.fu.uSize.value = 26 * this.ratio * this.h / 600; this.fall.visible = this.fu.uAmount.value > .01
      this.tu.uFront.value = this.farFront ?? 0; for (const p of this.pins) p.material.color.set(this.tu.uFront.value >= p.userData.f && this.tu.uFront.value > 0 ? LIGHT.outburst : '#dcebf0')
      this.anchors.front = this.route.getPointAt(clamp(this.tu.uFront.value, 0, 1)).add(new THREE.Vector3(0, .08, 0))
      if (Math.abs(this.level - this.shadowAt) > .01 || this.shadowAt == null) { this.r.shadowMap.needsUpdate = true; this.shadowAt = this.level }
    }
    this.tint.lerp(this.to.set(LIGHT[this.stage] || LIGHT.calm), 1 - Math.exp(-dt * 2.2))
    this.r.render(this.s, this.cam); this.place()
  }

  /** Move the HTML labels to their 3D anchors; labels near an edge or behind the camera hide. */
  place() {
    const box = this.labels.current; if (!box) return; const v = new THREE.Vector3()
    const put = []
    for (const el of box.children) { const a = this.anchors[el.dataset.at]; if (!a) { el.style.opacity = 0; continue } v.copy(a).project(this.cam); const x = (v.x * .5 + .5) * this.w, y = (-v.y * .5 + .5) * this.h, ok = v.z < 1 && x > 8 && x < this.w - 8 && y > (this.w > 820 ? 130 : 110) && y < this.h * (this.w > 820 ? (this.view === 'flood' ? .52 : .74) : .8); el.style.opacity = ok ? 1 : 0; el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`; const flip = x > this.w - 210; el.dataset.flip = flip ? '1' : ''; if (ok) put.push([y, x, flip, el]) }
    // nearest labels stay low; any that would overlap are lifted on a longer stalk
    const seen = []; for (const [y, x, flip, el] of put.sort((a, b) => b[0] - a[0])) { const w = (el.wide ||= el.firstChild.offsetWidth) + 8, h = (el.tall ||= el.firstChild.offsetHeight) + 6, l = flip ? x - w : x; let up = 22; for (let k = 0; k < 9; k++) { const hit = seen.find((q) => l < q[0] + q[2] && l + w > q[0] && y - up - h < q[1] + q[3] && y - up > q[1]); if (!hit) break; up = y - hit[1] + 2 } seen.push([l, y - up - h, w, h]); if (Math.abs((el.up || 0) - up) > 3) { el.up = up; el.style.setProperty('--up', `${Math.round(up)}px`) } }
  }

  clear() { for (const g of [this.near, this.farG]) { g.traverse((o) => { o.geometry?.dispose(); for (const m of [].concat(o.material || [])) { m.map?.dispose(); m.dispose() } }); g.clear() } this.shown = null; this.anchors = {}; this.pins = []; this.shadowAt = null; this.u = null }
  dispose() { this.alive = false; cancelAnimationFrame(this.raf); this.ro.disconnect(); this.ctl.dispose(); this.clear(); this.envTex.dispose(); this.r.dispose(); this.r.domElement.remove() }
}
