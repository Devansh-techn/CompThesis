/** The moving picture on the front page.
 *
 * Every lamp was rendered on its own, so a room can be lit or dimmed by adding its light back in the right amount, and
 * day can turn to night by taking the sun away. Two small films, the wheels and the belt, play inside their own frames.
 */
import data from './scene.json'
import day from './day.webp'
import depth from './depth.webp'
import shade from './shade.webp'
import gearsDay from './gears-day.webp'
import gearsLamp from './gears-lamp.webp'
import beltDay from './belt-day.webp'
import beltLamp from './belt-lamp.webp'
import sales from './lamp-sales.webp'
import costs from './lamp-costs.webp'
import tax from './lamp-tax.webp'
import plants from './lamp-plants.webp'
import files from './lamp-files.webp'
import cash from './lamp-cash.webp'
import debt from './lamp-debt.webp'
import price from './lamp-price.webp'

export const ROOMS = ['sales', 'costs', 'tax', 'plants', 'files', 'cash', 'debt', 'price'] as const
export type Room = (typeof ROOMS)[number]
export const SCENE = data
const LAMPS = { sales, costs, tax, plants, files, cash, debt, price }

const VS = `#version 300 es
in vec2 p;out vec2 u;uniform float rope;void main(){u=vec2(p.x*.5+.5,(.5-p.y*.5)*(1.+rope)-rope);gl_Position=vec4(p,0,1);}`
const FS = `#version 300 es
precision highp float;in vec2 u;out vec4 o;
uniform sampler2D day,deep,gd,gl1,bd,bl,shade,L[8];uniform float w[8],night,fg,fb;uniform vec2 lean,fall;uniform vec4 gr,br;
vec3 lin(vec3 c){return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c));}
vec3 enc(vec3 c){return mix(c*12.92,1.055*pow(max(c,0.),vec3(1./2.4))-.055,step(.0031308,c));}
void main(){
 vec2 v=u;for(int i=0;i<4;i++)v=u+(texture(deep,v).r-.45)*lean;            // near things move more than far ones
 vec2 g=(v-gr.xy)/(gr.zw-gr.xy);bool G=all(greaterThan(g,vec2(.01)))&&all(lessThan(g,vec2(.99)));vec2 q=vec2(g.x,(g.y+fg)/12.);
 vec2 e=(v-br.xy)/(br.zw-br.xy);bool B=all(greaterThan(e,vec2(.01,.04)))&&all(lessThan(e,vec2(.99,.96)));vec2 k=vec2(e.x,(e.y+fb)/16.);
 vec4 d=texture(day,v);vec3 a0=lin(texture(L[0],v).rgb),a3=lin(texture(L[3],v).rgb);
 if(G){a3=lin(texture(gl1,q).rgb);d.rgb=texture(gd,q).rgb;} if(B){a0=lin(texture(bl,k).rgb);d.rgb=texture(bd,k).rgb;}
 vec3 s=a0*w[0]+lin(texture(L[1],v).rgb)*w[1]+lin(texture(L[2],v).rgb)*w[2]+a3*w[3]+lin(texture(L[4],v).rgb)*w[4]+lin(texture(L[5],v).rgb)*w[5]+lin(texture(L[6],v).rgb)*w[6]+lin(texture(L[7],v).rgb)*w[7];
 vec3 c=lin(d.rgb)*mix(1.,.16,night)+s*mix(1.9,2.3,night)*smoothstep(.9,1.,d.a);
 float m=max(c.r,max(c.g,c.b));c*=1./pow(1.+pow(m,5.),.2);                  // bright lamps keep their colour
 float z=texture(shade,u-fall).r*mix(.26,.42,night)*smoothstep(1.,.90,u.x)*smoothstep(1.,.95,u.y);
 vec3 dark=mix(vec3(.137,.306,.294),vec3(.05,.12,.115),night);
 o=vec4(enc(c)*d.a+dark*z*(1.-d.a),d.a+z*(1.-d.a));}`

export type Light = { rooms: number[]; night: number; lean: [number, number]; fall: [number, number]; gears: number; belt: number }
export type Scene = { draw: (l: Light) => void; size: (w: number, h: number, rope: number) => void; free: () => void }

/** Null when the browser cannot draw it; the page then shows a still picture. */
export async function openScene(canvas: HTMLCanvasElement, wanted: () => boolean): Promise<Scene | null> {
  const gl = canvas.getContext('webgl2', { premultipliedAlpha: true, alpha: true, antialias: false, powerPreference: 'low-power' })
  if (!gl || gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) < 15) return null
  const part = (type: number, text: string) => { const s = gl.createShader(type)!; gl.shaderSource(s, text); gl.compileShader(s); return s }
  const prog = gl.createProgram()
  gl.attachShader(prog, part(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, part(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog)
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { console.error('The front page picture did not compile', gl.getShaderInfoLog(gl.getAttachedShaders(prog)![1])); return null }
  gl.useProgram(prog)
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW)
  const p = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(p); gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0)
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
  const U = Object.fromEntries(['w', 'night', 'lean', 'fall', 'fg', 'fb', 'rope'].map((n) => [n, gl.getUniformLocation(prog, n)]))
  const films = [gearsDay, gearsLamp, beltDay, beltLamp], all = [day, depth, ...films, shade, ...ROOMS.map((r) => LAMPS[r])], kept: WebGLTexture[] = []
  const pictures = await Promise.all(all.map((src) => new Promise<HTMLImageElement>((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error(src)); i.src = src })))
  if (!wanted() || gl.isContextLost()) return null
  pictures.forEach((img, k) => {
    const film = films.includes(all[k]), t = gl.createTexture()
    gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t); kept.push(t)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, film ? gl.LINEAR : gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
    if (!film) gl.generateMipmap(gl.TEXTURE_2D)
  })
  ;['day', 'deep', 'gd', 'gl1', 'bd', 'bl', 'shade'].forEach((n, k) => gl.uniform1i(gl.getUniformLocation(prog, n), k))
  gl.uniform1iv(gl.getUniformLocation(prog, 'L'), ROOMS.map((_, i) => 7 + i))
  gl.uniform4fv(gl.getUniformLocation(prog, 'gr'), data.gears); gl.uniform4fv(gl.getUniformLocation(prog, 'br'), data.belt)
  let last = ''
  return {
    // in a tall window the canvas reaches above the picture; its top row is only the string, so stretching it makes the string longer
    size: (w, h, rope) => { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); gl.uniform1f(U.rope, rope); last = '' },
    draw: (l) => {
      const now = [...l.rooms, l.night, ...l.lean, ...l.fall].map((x) => x.toFixed(3)).join() + l.gears + ',' + l.belt
      if (now === last) return           // nothing moved: leave the graphics card alone
      last = now
      gl.uniform1fv(U.w, l.rooms); gl.uniform1f(U.night, l.night); gl.uniform2f(U.lean, ...l.lean); gl.uniform2f(U.fall, ...l.fall); gl.uniform1f(U.fg, l.gears); gl.uniform1f(U.fb, l.belt)
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)
    },
    free: () => { kept.forEach((t) => gl.deleteTexture(t)); gl.deleteProgram(prog) },
  }
}
