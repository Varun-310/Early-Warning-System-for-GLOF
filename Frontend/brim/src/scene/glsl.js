/** First light on the mountain: shadows take the blue of the sky, lit snow the rose of sunrise. The lake keeps its own colour. */
export const NOISE = /* glsl */`
vec3 grade(vec3 c){ float l = dot(c, vec3(.3,.59,.11)); vec3 g = mix(vec3(.010,.022,.060), vec3(.17,.25,.46), smoothstep(-.02, .66, l)); g = mix(g, vec3(.80,.40,.43), smoothstep(.36, 1.25, l) * .85); return mix(g, c * .55, .12); }
float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; for(int i=0;i<4;i++){ s += a*vnoise(p); p = p*2.03 + 17.1; a *= .5; } return s; }
`

/** Adds radar draping, a scan line, a drained lake bed and close-up rock detail to the lit terrain material. */
export function terrainShader(m, u) {
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u)
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvW = (modelMatrix * vec4(position, 1.)).xyz;')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vW; uniform sampler2D uSarA, uSarB; uniform float uSar, uScan, uScanOn, uBed, uSarHalf, uGrey; uniform vec3 uScanCol;
${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
float grain = fbm(vW.xz * 26.) * .55 + fbm(vW.xz * 120.) * .45;
float near = smoothstep(5.5, .8, distance(cameraPosition, vW));
diffuseColor.rgb *= mix(1., .62 + grain * .78, near * .75 + .12);
float bed = smoothstep(.0, .03, uBed - vW.y);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.30,.285,.26) * (.6 + grain * .8), bed);
float l = dot(diffuseColor.rgb, vec3(.3,.59,.11));
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(l) * vec3(.82,.88,.9), uGrey);
vec2 q = vW.xz / uSarHalf;
float inside = step(max(abs(q.x), abs(q.y)), 1.);
vec2 suv = vec2(q.x, -q.y) * .5 + .5;
float sar = mix(texture2D(uSarA, suv).r, texture2D(uSarB, suv).r, step(vW.z, uScan));
vec3 sarCol = mix(vec3(.02,.05,.06), vec3(.93,.96,.95), pow(sar, 1.15));
diffuseColor.rgb = mix(diffuseColor.rgb, sarCol * .40, inside * uSar);
float edge = inside * step(.985, max(abs(q.x), abs(q.y)));
diffuseColor.rgb = mix(diffuseColor.rgb, uScanCol, edge * uSar);`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
float d = abs(vW.z - uScan);
totalEmissiveRadiance += uScanCol * uScanOn * (exp(-d * 45.) * .95 + exp(-d * 7.) * .14 * step(vW.z, uScan));
totalEmissiveRadiance += sarCol * inside * uSar * .20;`)
      .replace('#include <opaque_fragment>', `#include <opaque_fragment>
gl_FragColor.rgb = mix(grade(gl_FragColor.rgb), gl_FragColor.rgb, inside * uSar);
float rim = max(length(vW.xz) + (fbm(vW.xz * 1.6) - .5) * .9, max(abs(vW.x), abs(vW.z)) * 1.02);
gl_FragColor.a = 1. - smoothstep(3.3, 4.5, rim);`)
  }
}

export const waterVert = /* glsl */`
varying vec3 vW; varying vec2 vXZ;
#include <common>
#include <logdepthbuf_pars_vertex>
void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vXZ = w.xz; gl_Position = projectionMatrix * viewMatrix * w; }`

export const waterFrag = /* glsl */`
#include <common>
uniform sampler2D uDepth; uniform float uTime, uHalf, uRing, uDark; uniform vec3 uSun, uTint; uniform vec2 uRingAt;
varying vec3 vW; varying vec2 vXZ;
${NOISE}
vec2 grad(vec2 p){ float e = .35; float a = fbm(p); return vec2(fbm(p + vec2(e,0)) - a, fbm(p + vec2(0,e)) - a) / e; }
void main(){
  float dist = distance(cameraPosition, vW);
  float close = smoothstep(4.5, .5, dist);
  vec2 g = grad(vXZ * 9. + vec2(uTime * .22, uTime * .12)) * .10
         + grad(vXZ * 34. - vec2(uTime * .5, uTime * .3)) * .085 * (.5 + close)
         + grad(vXZ * 130. + vec2(-uTime * .9, uTime * .7)) * .06 * close + grad(vXZ * 420. + vec2(uTime * 1.6, -uTime * 1.1)) * .05 * smoothstep(1.6, .4, dist);
  float r = distance(vXZ, uRingAt), front = uRing * .55;
  float ring = exp(-pow((r - front) * 9., 2.)) * exp(-uRing * .22) * step(.001, uRing);
  g += normalize(vXZ - uRingAt + 1e-4) * ring * 1.6 * sin((r - front) * 60.);
  vec3 n = normalize(vec3(-g.x, 1., -g.y));
  vec3 v = normalize(cameraPosition - vW);
  float depth = texture2D(uDepth, vXZ / (2. * uHalf) + .5).r;
  float fres = .03 + .97 * pow(1. - max(dot(n, v), 0.), 5.);
  vec3 hue = pow(uTint, vec3(1.12)); float far = smoothstep(.8, 6., dist);
  vec3 body = mix(hue * 1.05, hue * .55, smoothstep(.0, .8, depth)); body = mix(mix(vec3(.006,.02,.027), hue, .025), body, far);
  body *= .82 + .34 * vnoise(vXZ * 3. + uTime * .05);
  vec3 refl = mix(mix(vec3(.16,.22,.26), hue, mix(.08, .35, far)), vec3(.02,.04,.05), clamp(reflect(-v, n).y * 1.4, 0., 1.));
  vec3 col = mix(body, refl, fres * .62);
  float spec = pow(max(dot(reflect(-uSun, n), v), 0.), 420.) * 1.3 + pow(max(dot(reflect(-uSun, n), v), 0.), 40.) * .12;
  col += spec;
  float foam = smoothstep(.10, .0, depth) * smoothstep(.38, .72, fbm(vXZ * 60. + uTime * .25));
  col = mix(col, vec3(.90,.95,.94), foam * .3 + ring * .8);
  col = mix(col, col * vec3(.62,.6,.6), uDark);
  gl_FragColor = vec4(col, mix(.90, .985, smoothstep(.0, .35, depth)));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`

/** Ribbon that carries the river, and the flood when it comes. aSide is -1 to 1 across, aKm is 0 to 1 along. */
export const riverVert = /* glsl */`
attribute vec2 aAcross; attribute float aSide, aAlong; uniform float uWide; uniform float uFront; varying float vSide, vAlong; varying vec3 vW;
void main(){ vSide = aSide; vAlong = aAlong; float w = mix(.013, uWide, smoothstep(uFront + .015, uFront - .05, aAlong));
  vec3 p = position + vec3(aAcross.x, 0., aAcross.y) * aSide * w; p.y += (w - .013) * .10; vec4 q = modelMatrix * vec4(p, 1.); vW = q.xyz; gl_Position = projectionMatrix * viewMatrix * q; }`
export const riverFrag = /* glsl */`
uniform float uTime, uFront, uLen; uniform vec3 uTint; varying float vSide, vAlong; varying vec3 vW;
${NOISE}
void main(){
  float fl = smoothstep(uFront + .015, uFront - .03, vAlong), s = vAlong * uLen;
  float a = fbm(vec2(vSide * 2.2, s * 5. - uTime * mix(.9, 5.5, fl))), b = fbm(vec2(vSide * 7. + 4., s * 15. - uTime * mix(1.6, 9., fl)));
  vec3 calm = mix(uTint * .8, vec3(.9,.97,1.), smoothstep(.56,.78,b) * .6);
  vec3 flood = mix(uTint * .45, uTint, a); flood = mix(flood, vec3(1., .93, .93), smoothstep(.55,.76,b) * .7);
  flood = mix(flood, vec3(.95,.92,.88), smoothstep(.05, 0., abs(vAlong - uFront)) * smoothstep(.3,.6,b));
  vec3 col = mix(calm, flood, fl);
  float al = 1. - smoothstep(.62 + (a - .5) * .5, 1., abs(vSide));
  gl_FragColor = vec4(col, al * (1. - smoothstep(3.2, 4.3, length(vW.xz))));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`

export const farVert = /* glsl */`
varying vec3 vN; varying vec3 vW; varying float vH; attribute float aH;
void main(){ vN = normalize(mat3(modelMatrix) * normal); vH = aH; vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`
export const farFrag = /* glsl */`
uniform vec3 uSun; uniform vec2 uSize; varying vec3 vN, vW; varying float vH;
${NOISE}
void main(){
  float slope = 1. - normalize(vN).y; float g = fbm(vW.xz * 30.);
  vec3 c = mix(vec3(.24,.30,.235), vec3(.40,.42,.33), smoothstep(400., 2600., vH));
  c = mix(c, vec3(.50,.47,.42), smoothstep(3000., 4300., vH + g * 500.));
  c = mix(c, vec3(.93,.955,.96), smoothstep(4500., 5300., vH + g * 700. - slope * 900.));
  c *= .86 + g * .3;
  float li = max(dot(normalize(vN), uSun), 0.);
  vec3 col = c * (li * 1.55 * vec3(1.,.97,.92) + vec3(.44,.52,.58) * (.55 + .45 * normalize(vN).y));
  vec2 e = smoothstep(vec2(0.), vec2(.9), uSize - abs(vW.xz) + (g - .5) * .5);
  gl_FragColor = vec4(grade(col), e.x * e.y);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`
export const routeVert = /* glsl */`varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`
export const routeFrag = /* glsl */`
uniform float uFront, uTime; uniform vec3 uCalm, uHot; varying vec2 vUv;
void main(){ float f = step(vUv.x, uFront); float p = smoothstep(.75, 1., fract(vUv.x * 14. - uTime * mix(.25, 1.1, f)));
  vec3 c = mix(uCalm, uHot, f) + p * .22; c = mix(c, vec3(1.), smoothstep(.012, 0., abs(vUv.x - uFront)) * step(.0005, uFront));
  gl_FragColor = vec4(c, 1.);
  #include <colorspace_fragment>
}`

export const fallVert = /* glsl */`
attribute float aSeed; uniform float uTime, uSnow, uSize; varying float vA;
void main(){ vec3 p = position; float sp = mix(5.2, .55, uSnow) * (.7 + aSeed * .6);
  p.y = mod(p.y - uTime * sp, 4.2); p.x += mix(.0, sin(uTime * .8 + aSeed * 40.) * .10, uSnow) + uTime * .0; p.z += mix(0., cos(uTime * .6 + aSeed * 31.) * .10, uSnow);
  vA = smoothstep(0., .4, p.y) * smoothstep(4.2, 3.4, p.y);
  vec4 q = modelViewMatrix * vec4(p, 1.); gl_PointSize = uSize * mix(1.5, 1., uSnow) * (.6 + aSeed * .8) / -q.z; gl_Position = projectionMatrix * q; }`
export const fallFrag = /* glsl */`
uniform float uSnow, uAmount; varying float vA;
void main(){ vec2 c = gl_PointCoord - .5; float d = uSnow > .5 ? length(c) : max(abs(c.x) * 9., abs(c.y)); float a = smoothstep(.5, .12, d);
  gl_FragColor = vec4(mix(vec3(.30,.44,.50), vec3(1.), uSnow), a * vA * uAmount * mix(.65, .95, uSnow)); }`
