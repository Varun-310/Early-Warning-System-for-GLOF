import * as THREE from 'three'

const V = (x, y, z) => new THREE.Vector3(x, y, z)
const mat = (color, roughness = .5, metalness = 0, more) => new THREE.MeshStandardMaterial({ color, roughness, metalness, ...more })
const M = {
  orange: () => new THREE.MeshPhysicalMaterial({ color: '#eef4f5', roughness: .38, clearcoat: .7, clearcoatRoughness: .25 }),
  white: () => mat('#eceeea', .45), steel: () => mat('#b9c1c2', .28, .9), dark: () => mat('#1a2122', .55, .3), gold: () => mat('#9fb0b6', .34, .85),
}
const add = (g, geo, m, p, r) => { const o = new THREE.Mesh(geo, m); if (p) o.position.set(...p); if (r) o.rotation.set(...r); o.castShadow = true; o.receiveShadow = true; g.add(o); return o }
/** A round bar between two points. */
const rod = (g, a, b, r, m) => { const d = b.clone().sub(a), o = add(g, new THREE.CylinderGeometry(r, r, d.length(), 10), m); o.position.copy(a).addScaledVector(d, .5); o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); return o }

function cells(nx, ny, frame = '#d5dad8') {
  const c = document.createElement('canvas'); c.width = 256; c.height = 256
  const x = c.getContext('2d'), w = 256 / nx, h = 256 / ny
  x.fillStyle = frame; x.fillRect(0, 0, 256, 256)
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
    const g = x.createLinearGradient(i * w, j * h, (i + 1) * w, (j + 1) * h); g.addColorStop(0, '#16314f'); g.addColorStop(1, '#0a1a30'); x.fillStyle = g; x.fillRect(i * w + 3, j * h + 3, w - 6, h - 6)
    x.strokeStyle = 'rgba(190,210,225,.28)'; x.lineWidth = 1; for (let k = 1; k < 4; k++) { x.beginPath(); x.moveTo(i * w + (k * w) / 4, j * h + 3); x.lineTo(i * w + (k * w) / 4, (j + 1) * h - 3); x.stroke() }
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8
  return new THREE.MeshPhysicalMaterial({ map: t, roughness: .22, metalness: .25, clearcoat: 1, clearcoatRoughness: .08 })
}
const beacon = (g, y, s = .05) => {
  const m = new THREE.MeshStandardMaterial({ color: '#fff', emissive: '#1d7d6b', emissiveIntensity: 2.5, roughness: .3 })
  add(g, new THREE.CylinderGeometry(s * 1.25, s * 1.4, s * .6, 20), M.dark(), [0, y - s * .8, 0]); add(g, new THREE.CapsuleGeometry(s, s * .9, 6, 18), m, [0, y, 0]); return m
}

/** The floating station. One unit is about the width of the float. */
export function buoy() {
  const g = new THREE.Group(), orange = M.orange(), white = M.white(), steel = M.steel(), dark = M.dark()
  const prof = [[0, -.30], [.26, -.30], [.40, -.24], [.49, -.10], [.50, .02], [.47, .11], [.40, .16], [0, .16]].map((p) => new THREE.Vector2(...p))
  add(g, new THREE.LatheGeometry(new THREE.SplineCurve(prof).getPoints(40), 64), orange)
  add(g, new THREE.CylinderGeometry(.505, .505, .05, 64, 1, true), white, [0, -.03, 0])
  add(g, new THREE.TorusGeometry(.43, .018, 12, 64), dark, [0, .155, 0], [Math.PI / 2, 0, 0])
  add(g, new THREE.CylinderGeometry(.36, .38, .05, 48), dark, [0, .18, 0])
  add(g, new THREE.CylinderGeometry(.17, .19, .22, 32), white, [0, .31, 0])
  for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + Math.PI / 4; add(g, new THREE.TorusGeometry(.045, .012, 8, 20), steel, [Math.cos(a) * .41, .2, Math.sin(a) * .41], [0, -a, 0]) }
  const legs = [0, 1, 2].map((i) => { const a = i * Math.PI * 2 / 3; return [V(Math.cos(a) * .3, .2, Math.sin(a) * .3), V(Math.cos(a) * .07, 1.12, Math.sin(a) * .07)] })
  legs.forEach(([a, b], i) => {
    rod(g, a, b, .013, steel); const [c, d] = legs[(i + 1) % 3]
    for (const t of [.34, .62, .86]) rod(g, a.clone().lerp(b, t), c.clone().lerp(d, t), .007, steel)
    rod(g, a.clone().lerp(b, .34), c.clone().lerp(d, .62), .005, steel)
  })
  const solar = cells(3, 4)
  for (let i = 0; i < 3; i++) {
    const a = i * Math.PI * 2 / 3 + Math.PI / 3, h = new THREE.Group(); h.rotation.y = -a; h.position.set(Math.cos(a) * .235, .60, Math.sin(a) * .235)
    const p = add(h, new THREE.BoxGeometry(.018, .36, .29), [solar, dark, dark, dark, dark, dark]); p.rotation.z = .42; g.add(h)
  }
  add(g, new THREE.CylinderGeometry(.115, .115, .03, 32), dark, [0, 1.13, 0])
  add(g, new THREE.CylinderGeometry(.052, .044, .13, 24, 1, true), mat('#dfe4e2', .4, 0, { side: THREE.DoubleSide }), [.085, 1.21, .03])            // rain gauge
  rod(g, V(-.08, 1.14, 0), V(-.08, 1.72, 0), .006, dark); rod(g, V(0, 1.14, -.08), V(0, 1.5, -.08), .006, dark)                                  // LoRa and GPS masts
  add(g, new THREE.CapsuleGeometry(.03, .02, 6, 16), white, [0, 1.52, -.08])
  const lamp = beacon(g, 1.24, .036)
  // Below the surface: cable, level sensor and mooring
  rod(g, V(0, -.3, 0), V(0, -1.65, 0), .008, dark); add(g, new THREE.CapsuleGeometry(.045, .2, 8, 20), steel, [0, -1.75, 0])
  rod(g, V(.2, -.28, .1), V(1.1, -2.2, .6), .006, steel)
  g.userData.lamp = lamp
  return g
}

/** Station on the moraine: tilt meter, geophone and weather screen on a tripod. */
export function damStation() {
  const g = new THREE.Group(), steel = M.steel(), dark = M.dark(), white = M.white()
  for (let i = 0; i < 3; i++) { const a = i * Math.PI * 2 / 3 + .5, f = V(Math.cos(a) * .46, -.12, Math.sin(a) * .46); rod(g, V(0, .86, 0), f, .02, steel); add(g, new THREE.CylinderGeometry(.075, .085, .035, 20), dark, [f.x, -.05, f.z]) }
  rod(g, V(0, 0, 0), V(0, 1.75, 0), .026, steel)
  add(g, new THREE.BoxGeometry(.3, .4, .19), M.orange(), [0, .62, .12]); add(g, new THREE.BoxGeometry(.22, .3, .012), white, [0, .62, .222])
  for (let i = 0; i < 6; i++) add(g, new THREE.CylinderGeometry(.095, .11, .016, 28), white, [.27, 1.16 + i * .036, 0]); rod(g, V(0, 1.24, 0), V(.27, 1.24, 0), .012, steel)
  const p = add(g, new THREE.BoxGeometry(.56, .022, .4), [M.dark(), M.dark(), cells(6, 4), M.dark(), M.dark(), M.dark()], [-.02, 1.5, .18]); p.rotation.x = .62
  g.userData.lamp = beacon(g, 1.82, .036)
  add(g, new THREE.CylinderGeometry(.07, .05, .13, 20), M.gold(), [-.36, -.01, .32])
  return g
}

/** Outlet station: a radar gauge held out over the stream. */
export function outletStation() {
  const g = new THREE.Group(), steel = M.steel(), dark = M.dark()
  rod(g, V(0, -.2, 0), V(0, 1.5, 0), .036, steel); rod(g, V(0, 1.3, 0), V(.95, 1.36, 0), .022, steel); rod(g, V(0, .85, 0), V(.55, 1.33, 0), .014, steel)
  add(g, new THREE.CylinderGeometry(.075, .13, .15, 28), M.white(), [.95, 1.26, 0]); add(g, new THREE.CylinderGeometry(.09, .09, .06, 28), dark, [.95, 1.37, 0])
  const cone = add(g, new THREE.ConeGeometry(.34, 1.05, 40, 1, true), new THREE.MeshBasicMaterial({ color: '#eef4f5', transparent: true, opacity: .13, side: THREE.DoubleSide, depthWrite: false }), [.95, .66, 0]); cone.castShadow = false
  add(g, new THREE.BoxGeometry(.27, .36, .18), M.orange(), [0, .55, .11])
  const p = add(g, new THREE.BoxGeometry(.5, .022, .36), [dark, dark, cells(6, 4), dark, dark, dark], [0, 1.6, .06]); p.rotation.x = .6
  g.userData.lamp = beacon(g, 1.88, .034); g.userData.cone = cone
  return g
}

/** Sentinel-1: a gold body, the long flat C-band antenna and two solar wings. */
export function satellite() {
  const g = new THREE.Group(), gold = M.gold(), dark = M.dark(), white = M.white()
  gold.flatShading = true
  const body = new THREE.BoxGeometry(.34, .32, .5, 7, 7, 9), p = body.attributes.position
  for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) + Math.sin(i * 12.9) * .005, p.getY(i) + Math.sin(i * 7.7) * .005, p.getZ(i) + Math.sin(i * 3.1) * .005)
  body.computeVertexNormals(); add(g, body, gold); add(g, new THREE.BoxGeometry(.36, .05, .52), dark, [0, .17, 0])
  const ant = new THREE.Group(); ant.position.set(.19, -.14, 0); ant.rotation.z = .52
  for (let i = 0; i < 5; i++) { add(ant, new THREE.BoxGeometry(.03, .17, .335), white, [0, 0, (i - 2) * .345]); for (let j = 0; j < 6; j++) add(ant, new THREE.BoxGeometry(.006, .15, .035), dark, [.018, 0, (i - 2) * .345 + (j - 2.5) * .052]) }
  g.add(ant)
  const solar = cells(8, 3, '#8d8a78')
  for (const s of [-1, 1]) { rod(g, V(0, .06, s * .2), V(0, .06, s * .62), .012, dark); for (let i = 0; i < 4; i++) { const w = add(g, new THREE.BoxGeometry(.36, .012, .42), [dark, dark, solar, dark, dark, dark], [0, .06, s * (.84 + i * .44)]); w.rotation.z = -.3 } }
  add(g, new THREE.ConeGeometry(.075, .06, 28, 1, true), mat('#e7eae8', .4, 0, { side: THREE.DoubleSide }), [-.12, -.2, .1])
  return g
}
