// Halcyon Ward at dusk: painted sky, instanced neon city, and the rooftop set.
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { toon, outline } from './toon.js';

export const rng = s => () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
export const NOISE = `
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
float vn3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);vec2 a=i.xy+i.z*vec2(37.,17.),b=a+vec2(37.,17.);
  return mix(mix(mix(h21(a),h21(a+vec2(1,0)),f.x),mix(h21(a+vec2(0,1)),h21(a+vec2(1,1)),f.x),f.y),mix(mix(h21(b),h21(b+vec2(1,0)),f.x),mix(h21(b+vec2(0,1)),h21(b+vec2(1,1)),f.x),f.y),f.z);}
float fbm3(vec3 p){float a=.52,s=0.;for(int i=0;i<4;i++){s+=a*vn3(p);p=p.yzx*2.03+7.1;p=p.zxy;a*=.5;}return s;}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*vn(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return s;}`;
export const SUN = new THREE.Vector3(-.42, .16, 1).normalize();
const canvas = (w, h, f) => { const c = Object.assign(document.createElement('canvas'), { width: w, height: h }); f(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };

export function makeWorld(scene) {
  const U = { uT: { value: 0 }, uMute: { value: 0 }, uRift: { value: 0 }, uSun: { value: SUN }, uRiftDir: { value: new THREE.Vector3(.08, .36, 1).normalize() } };
  const g = new THREE.Group(); scene.add(g);
  scene.fog = new THREE.FogExp2('#b0568f', .0052);

  // ---- sky
  const sky = new THREE.Mesh(new THREE.SphereGeometry(900, 48, 32), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: U,
    vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `varying vec3 d;uniform float uT,uMute,uRift;uniform vec3 uSun,uRiftDir;${NOISE}
      void main(){vec3 n=normalize(d);float y=n.y,s=max(dot(n,uSun),0.);
      vec3 top=vec3(.035,.045,.20),mid=vec3(.23,.10,.46),low=vec3(.95,.30,.42),hot=vec3(1.5,.66,.30);
      vec3 c=mix(low,mid,smoothstep(-.02,.24,y));c=mix(c,top,smoothstep(.16,.72,y));
      c=mix(c,hot,pow(s,5.)*smoothstep(.38,-.02,y)*.95);
      c+=vec3(2.2,1.2,.6)*smoothstep(.9965,.9972,s)*1.3+vec3(1.1,.45,.2)*pow(s,60.)*.7;
      vec2 st=n.xz/max(y+.02,.02);vec2 q=floor(st*70.);float r=h21(q);
      c+=vec3(.8,.9,1.2)*step(.988,r)*smoothstep(.22,.6,y)*smoothstep(.45,.0,length(fract(st*70.)-.5))*(.5+.5*sin(uT*3.+r*90.));
      // cumulus: two stepped layers with a sun-side rim, like background plates
      for(int i=0;i<3;i++){float k=float(i);vec3 p=vec3(n.x*2.4,y*8.5,n.z*2.4)*(1.+k*.4)+vec3(uT*.012*(1.+k)+k*7.3,k*3.1,k*5.);
        float base=fbm3(p),e=base-(.47+.07*k+abs(y-.13-.1*k)*(.75-.1*k));
        float m=smoothstep(.0,.018,e);float lit=smoothstep(.0,.05,base-fbm3(p+vec3(uSun.x*.2,.22,uSun.z*.2)));
        vec3 sh=mix(vec3(.30,.13,.45),vec3(.80,.28,.45),smoothstep(.35,.0,y)),hi=mix(vec3(1.05,.50,.62),vec3(1.7,.95,.62),pow(s,3.));
        vec3 cc=mix(sh,hi,lit);cc+=hi*.5*smoothstep(.035,.0,e)*m;c=mix(c,cc,m*(.92-.18*k)*smoothstep(-.05,.03,y));}
      c=mix(c,vec3(.62,.24,.46),smoothstep(.03,-.12,y));
      float g=dot(c,vec3(.3,.55,.15));c=mix(c,vec3(g)*vec3(.55,.56,.78),uMute*.8);
      // rift: a torn hole with crackling rim and a slow inward swirl
      if(uRift>0.){vec3 R=normalize(uRiftDir),X=normalize(cross(vec3(0,1,0),R)),Y=cross(R,X);vec2 p=vec2(dot(n,X),dot(n,Y))/max(dot(n,R),.05);
        float an=atan(p.y,p.x),l=length(p*vec2(1.,.62)),tw=an+l*9.-uT*.7;
        float jag=.34*uRift*(1.+.35*(vn(vec2(an*4.+3.,uT*.6))-.5)+.5*(vn(vec2(an*13.,uT*1.5))-.5));
        float side=step(0.,dot(n,R));float in_=smoothstep(jag,jag-.012,l)*side;float rim=exp(-abs(l-jag)*46.)*side*step(.01,uRift);
        vec3 deep=mix(vec3(.02,.0,.05),vec3(.55,.02,.22),pow(fbm(vec2(cos(tw),sin(tw))*2.2+l*5.),2.)*2.2*smoothstep(.0,jag+.001,l));
        c=mix(c,c*vec3(.45,.35,.6),smoothstep(1.5,.2,l)*uRift*.75*side);
        c=mix(c,deep,in_);c+=vec3(2.6,.06,.30)*rim;
        float cr=abs(sin(an*3.5+vn(vec2(l*14.,2.))*3.6));c+=vec3(1.8,.05,.25)*smoothstep(.045,.0,cr)*smoothstep(jag*1.7,jag,l)*side*step(jag,l)*uRift;}
      
      gl_FragColor=vec4(c,1.);}` }));
  g.add(sky);

  // ---- city
  const R = rng(7), N = 1500, m4 = new THREE.Matrix4(), q0 = new THREE.Quaternion();
  const cityMat = new THREE.ShaderMaterial({
    uniforms: U, vertexShader: `attribute vec4 a;varying vec3 vP,vN,vS;varying vec4 vA;varying float vD;
      void main(){vA=a;vN=normal;vec3 s=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz));vS=s;vP=position*s;
      vec4 w=instanceMatrix*vec4(position,1.);vec4 v=modelViewMatrix*w;vD=length(v.xyz);gl_Position=projectionMatrix*v;}`,
    fragmentShader: `varying vec3 vP,vN,vS;varying vec4 vA;varying float vD;uniform float uT,uMute;uniform vec3 uSun;${NOISE}
      void main(){vec3 n=vN;float lit=smoothstep(.0,.05,dot(n,normalize(uSun*vec3(1.,1.6,1.))));
      vec3 base=mix(vec3(.050,.040,.13),vec3(.10,.065,.20),vA.x);vec3 c=base*mix(vec3(.8,.75,1.35),vec3(3.6,1.75,1.5),lit);
      float up=(vP.y+vS.y*.5);
      if(abs(n.y)<.5){vec2 uv=vec2(abs(n.x)>.5?vP.z:vP.x,up);float cw=mix(1.7,3.2,vA.y),ch=mix(2.2,3.4,vA.z);vec2 id=floor(uv/vec2(cw,ch)),f=fract(uv/vec2(cw,ch));
        float r=h21(id+vA.w*91.),fl=h21(vec2(id.y,vA.w*57.));
        float w=smoothstep(.10,.13,f.x)*smoothstep(.90,.87,f.x)*smoothstep(.20,.24,f.y)*smoothstep(.86,.82,f.y);
        float on=step(.74-.34*step(.86,fl),mix(r,h21(floor(id/vec2(3.,1.))+vA.w*13.),.55)*1.12)*(1.-uMute*step(h21(id*1.7+vA.w),uMute*1.02));
        vec3 wc=r>.93?vec3(.25,1.2,1.5):r>.86?vec3(1.5,.35,.95):mix(vec3(1.5,.78,.32),vec3(1.4,1.08,.72),h21(id+3.));
        float far=smoothstep(190.,55.,vD);w=mix(.34,w,far);
        c=mix(c,mix(c*.55+vec3(.02,.02,.06),wc*(.38+.5*h21(id+9.)),on),w);
        c+=vec3(.9,.18,.5)*exp(-up*.045)*.55*(1.-uMute*.85);
        // vertical light strips at the corners of some towers
        float ex=vS.x*.5-abs(abs(n.x)>.5?vP.z*vS.x/vS.z:vP.x);if(vA.w>.72)c+=(vA.w>.86?vec3(.15,1.5,1.9):vec3(1.9,.25,1.1))*smoothstep(.55,.35,ex)*1.4*(1.-uMute);
      }else c*=1.3;
      vec3 fog=mix(vec3(.62,.24,.46),vec3(.30,.13,.42),smoothstep(-20.,90.,up-60.));
      fog=mix(fog,vec3(.17,.17,.26),uMute*.85);
      c=mix(c,fog,1.-exp(-vD*vD*.0000105-vD*.0016));gl_FragColor=vec4(c,1.);}` });
  const city = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), cityMat, N), at = new Float32Array(N * 4);
  const towers = []; let k = 0;
  for (let ix = -19; ix <= 19 && k < N; ix++) for (let iz = -19; iz <= 19 && k < N; iz++) {
    const x = ix * 23 + (R() - .5) * 8, z = iz * 23 + (R() - .5) * 8, d = Math.hypot(x, z);
    if (d < 30 || (Math.abs(ix) < 2 && iz > 0)) continue;          // keep a boulevard open in front of the rooftop
    const top = d < 75 ? -8 - R() * 22 : -20 + R() ** 2.2 * 95 + (d > 200 ? 18 : 0), w = 10 + R() * 9, dd = 10 + R() * 9, h = top + 95;
    const seed = [R(), R(), R(), R()];
    const put = (px, y, pz, sx, sy, sz) => { if (k >= N) return; m4.compose(new THREE.Vector3(px, y, pz), q0, new THREE.Vector3(sx, sy, sz)); city.setMatrixAt(k, m4); at.set(seed, k * 4); k++; };
    put(x, top - h / 2, z, w, h, dd); towers.push({ x, z, top, w, dd, d });
    if (R() > .45) put(x + (R() - .5) * 3, top + 4, z + (R() - .5) * 3, w * .6, 8 + R() * 6, dd * .6);
  }
  city.count = k; city.geometry.setAttribute('a', new THREE.InstancedBufferAttribute(at, 4)); city.frustumCulled = false; g.add(city);

  // ---- neon signage
  const words = [['響', '#ff2f8e'], ['電気街', '#27e6ff'], ['NOVA', '#ffd23a'], ['夜市', '#ff5a3a'], ['RAMEN', '#ff2f8e'], ['音', '#27e6ff'], ['HALCYON', '#b56bff'], ['スタジオ', '#e6ff2e'], ['24H', '#ff5a3a'], ['BEAT', '#27e6ff'], ['カラオケ', '#ff2f8e'], ['第七区', '#ffd23a']];
  const signs = words.map(([w, c], i) => {
    const vert = /[^\x00-\x7f]/.test(w), n = w.length, W = vert ? 128 : 128 * n * .8, H = vert ? 128 * n : 150;
    const map = canvas(W + 40, H + 40, (x, cw, ch) => {
      x.fillStyle = '#0b0818'; x.fillRect(0, 0, cw, ch); x.strokeStyle = c; x.lineWidth = 7; x.strokeRect(9, 9, cw - 18, ch - 18);
      x.fillStyle = '#fff'; x.shadowColor = c; x.shadowBlur = 24; x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = '96px "Dela Gothic One"';
      const draw = () => vert ? [...w].forEach((ch2, j) => x.fillText(ch2, cw / 2, 20 + 128 * (j + .5))) : x.fillText(w, cw / 2, ch / 2 + 4, cw - 40);
      draw(); draw(); x.globalCompositeOperation = 'multiply'; x.fillStyle = c; x.shadowBlur = 0; x.globalAlpha = .55; x.fillRect(0, 0, cw, ch);
    });
    const mat = new THREE.MeshBasicMaterial({ map, side: THREE.DoubleSide }); mat.color.setScalar(1.9);
    return { mat, asp: (W + 40) / (H + 40) };
  });
  const near = towers.filter(t => t.d < 210 && t.z > -120).sort((a, b) => a.d - b.d);
  near.slice(0, 74).forEach((t, i) => {
    const s = signs[i % signs.length], h = 8 + R() * 11, sg = new THREE.Mesh(new THREE.PlaneGeometry(h * s.asp, h), s.mat);
    const fx = Math.abs(t.x) > Math.abs(t.z), dir = fx ? -Math.sign(t.x) : 0, dz = fx ? 0 : -Math.sign(t.z);
    sg.position.set(t.x + dir * (t.w / 2 + .5) + (fx ? 0 : (R() - .5) * t.w * .5), t.top - h * .55 - R() * 9 + (i % 3 === 0 ? h * .9 : 0), t.z + dz * (t.dd / 2 + .5));
    sg.rotation.y = Math.atan2(dir, dz); g.add(sg);
  });
  // flying traffic on two lanes
  const cars = new THREE.InstancedMesh(new THREE.BoxGeometry(.35, .25, 4.5), new THREE.MeshBasicMaterial({ color: '#fff' }), 130); cars.frustumCulled = false; g.add(cars);
  const carD = Array.from({ length: 130 }, (_, i) => ({ lane: i % 4, o: R() * 520, s: 16 + R() * 16, y: -26 - (i % 4) * 5 + R() * 2, x: -9 + (i % 4) * 6 + R() }));
  carD.forEach((c, i) => cars.setColorAt(i, new THREE.Color(c.lane % 2 ? '#ff3558' : '#ffd9a0').multiplyScalar(3)));

  // ---- rooftop
  const roof = new THREE.Group(); g.add(roof);
  const add = (geo, mat, p, r = [0, 0, 0], ink = .025, parent = roof) => { const m = new THREE.Mesh(geo, mat); m.position.set(...p); m.rotation.set(...r); m.castShadow = m.receiveShadow = true; if (ink) m.add(outline(geo, ink)); parent.add(m); return m; };
  const bx = (x, y, z) => new THREE.BoxGeometry(x, y, z);
  const S = 11, floorTex = canvas(2048, 2048, (x, w) => {
    x.fillStyle = '#8f8ab0'; x.fillRect(0, 0, w, w); const rr = rng(3), u = w / 22;
    for (let i = 0; i < 1400; i++) { x.fillStyle = `rgba(${rr() > .5 ? '20,16,44' : '150,140,190'},${rr() * .07})`; x.beginPath(); x.ellipse(rr() * w, rr() * w, 10 + rr() * 120, 6 + rr() * 50, rr() * 3, 0, 7); x.fill(); }
    x.strokeStyle = '#322e4c'; x.lineWidth = 5; for (let i = 0; i <= 11; i++) { x.beginPath(); x.moveTo(i * w / 11, 0); x.lineTo(i * w / 11, w); x.moveTo(0, i * w / 11); x.lineTo(w, i * w / 11); x.stroke(); }
    x.strokeStyle = '#e8e6f5'; x.lineWidth = 26; x.beginPath(); x.arc(w / 2, w / 2, 4.6 * u, 0, 7); x.stroke(); x.lineWidth = 7; x.beginPath(); x.arc(w / 2, w / 2, 5.1 * u, 0, 7); x.stroke();
    x.save(); x.translate(w / 2, w / 2); x.fillStyle = '#e6ff2e'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = `${3.1 * u}px "Dela Gothic One"`; x.globalAlpha = .9; x.fillText('07', 0, 0); x.font = `${.55 * u}px "Dela Gothic One"`; x.fillStyle = '#e8e6f5'; x.fillText('HALCYON WARD', 0, 2.3 * u); x.restore();
    for (let i = 0; i < 44; i++) for (const y of [0, w - .8 * u]) { x.fillStyle = i % 2 ? '#e6ff2e' : '#1a1826'; x.beginPath(); x.moveTo(i * u / 2, y); x.lineTo((i + 1) * u / 2, y); x.lineTo((i + .4) * u / 2, y + .8 * u); x.lineTo((i - .6) * u / 2, y + .8 * u); x.fill(); }
    x.globalCompositeOperation = 'multiply'; x.strokeStyle = 'rgba(40,30,70,.6)'; for (let i = 0; i < 26; i++) { x.lineWidth = 1 + rr() * 3; x.beginPath(); let a = rr() * w, b = rr() * w; x.moveTo(a, b); for (let j = 0; j < 6; j++) x.lineTo(a += (rr() - .5) * 160, b += (rr() - .5) * 160); x.stroke(); }
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(22, 22), toon('#ffffff', { map: floorTex })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; roof.add(floor);
  const mirror = new Reflector(new THREE.PlaneGeometry(22, 22), {
    textureWidth: 960, textureHeight: 540, multisample: 0, clipBias: .002,
    shader: { name: 'puddle', uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, uT: U.uT, uWet: { value: 1 } },
      vertexShader: 'uniform mat4 textureMatrix;varying vec4 vU;varying vec2 vP;varying vec3 vW;void main(){vU=textureMatrix*vec4(position,1.);vP=position.xy;vW=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `uniform sampler2D tDiffuse;uniform vec3 color;uniform float uT,uWet;varying vec4 vU;varying vec2 vP;varying vec3 vW;${NOISE}
        void main(){float p=fbm(vP*.42+4.),m=smoothstep(.50,.56,p);vec2 r=vec2(vn(vP*3.+uT*.5),vn(vP*3.-uT*.5+9.))-.5;vec2 uv=vU.xy/vU.w;
        vec3 c=vec3(0.);float b=mix(.012,.0025,m);for(int i=-2;i<=2;i++)c+=texture2D(tDiffuse,uv+r*mix(.02,.008,m)+vec2(0.,float(i)*b)).rgb;c/=5.;
        vec3 V=normalize(cameraPosition-vW);float f=pow(1.-max(V.y,0.),2.5);
        gl_FragColor=vec4(c*vec3(.95,.92,1.05),(mix(.10,.62,m)*(.35+.65*f))*uWet);}` } });
  mirror.material.transparent = true; mirror.material.depthWrite = false; mirror.rotation.x = -Math.PI / 2; mirror.position.y = .004; roof.add(mirror);

  const con = toon('#8d86b4'), dark = toon('#3f3b60'), metal = toon('#a9a8cc'), red = toon('#ff4668'), lime = toon('#e6ff2e');
  add(bx(22, 90, 22), con, [0, -45.02, 0], [0, 0, 0], 0);
  const lamp = c => { const m = new THREE.MeshBasicMaterial({ color: c }); m.color.multiplyScalar(2.6); return m; };
  // parapets, open at the front centre where the fight breaks through
  const wall = (x, z, l, r) => { add(bx(l, .55, .4), con, [x, .27, z], [0, r, 0]); add(bx(l + .06, .08, .5), metal, [x, .58, z], [0, r, 0], .012); };
  wall(-S, 0, 22, Math.PI / 2); wall(S, 0, 22, Math.PI / 2); wall(0, -S, 22, 0); wall(-7.6, S, 6.8, 0); wall(7.6, S, 6.8, 0);
  for (const s of [-1, 1]) { for (let i = 0; i < 11; i++) add(new THREE.CylinderGeometry(.03, .03, 1.1, 6), metal, [s * S, 1.1, -10 + i * 2], [0, 0, 0], 0); for (const y of [1.15, 1.6]) add(new THREE.CylinderGeometry(.03, .03, 22, 6), metal, [s * S, y, 0], [Math.PI / 2, 0, 0], 0); }
  // stairhouse with a backlit sign
  add(bx(6, 3.4, 3.4), con, [-6.2, 1.7, -8.6]); add(bx(6.4, .25, 3.8), dark, [-6.2, 3.5, -8.6]); add(bx(1.3, 2.2, .1), dark, [-7.4, 1.1, -6.86], [0, 0, 0], .015); add(bx(1.5, .08, .14), lamp('#27e6ff'), [-7.4, 2.35, -6.85], [0, 0, 0], 0);
  const bill = add(new THREE.PlaneGeometry(7.6, 2.5), new THREE.MeshBasicMaterial({ map: canvas(1216, 400, (x, w, h) => { x.fillStyle = '#0d0a1c'; x.fillRect(0, 0, w, h); x.fillStyle = '#ff2f8e'; x.fillRect(0, 0, 300, h); x.fillStyle = '#0d0a1c'; x.font = '250px "Dela Gothic One"'; x.textBaseline = 'middle'; x.textAlign = 'center'; x.fillText('音', 150, h / 2 + 10); x.fillStyle = '#fff'; x.font = '165px "Dela Gothic One"'; x.fillText('STATIC', 755, 165, 840); x.fillStyle = '#27e6ff'; x.font = '62px "Dela Gothic One"'; x.fillText('RECORDS・レコード', 755, 312, 840); }) }), [-5.4, 5.3, -8.2], [0, 0, 0], 0); bill.material.color.setScalar(1.7); bill.castShadow = false;
  add(bx(7.9, 2.8, .25), dark, [-5.4, 5.3, -8.36]); for (const x of [-8.4, -5.4, -2.4]) add(bx(.14, 1.4, .14), metal, [x, 4, -8.5], [0, 0, 0], .01);
  // AC units
  for (const [x, z, r] of [[5.2, -9.2, 0], [7.4, -9.2, 0], [9.2, -5.2, -Math.PI / 2]]) { const u = new THREE.Group(); u.position.set(x, 0, z); u.rotation.y = r; roof.add(u); add(bx(1.9, 1.5, 1.1), metal, [0, .85, 0], [0, 0, 0], .02, u); add(new THREE.CylinderGeometry(.55, .55, .06, 28), dark, [0, .88, .56], [Math.PI / 2, 0, 0], .012, u); for (let i = 0; i < 4; i++) add(bx(.95, .12, .03), con, [0, .88, .6], [0, 0, i * Math.PI / 4 + .2], 0, u); add(bx(.12, .2, 1.1), dark, [-.7, .08, 0], [0, 0, 0], 0, u); add(bx(.12, .2, 1.1), dark, [.7, .08, 0], [0, 0, 0], 0, u); add(bx(1.92, .1, .02), red, [0, 1.42, .56], [0, 0, 0], 0, u); }
  // water tank
  const tk = new THREE.Group(); tk.position.set(7.6, 0, -1.6); roof.add(tk); add(new THREE.CylinderGeometry(1.3, 1.3, 2.4, 28), metal, [0, 3, 0], [0, 0, 0], .025, tk); add(new THREE.ConeGeometry(1.42, .6, 28), red, [0, 4.5, 0], [0, 0, 0], .025, tk); add(new THREE.CylinderGeometry(1.33, 1.33, .28, 28), lime, [0, 2.7, 0], [0, 0, 0], 0, tk); for (const [x, z] of [[-.9, -.9], [.9, -.9], [-.9, .9], [.9, .9]]) add(bx(.13, 1.9, .13), dark, [x, .95, z], [0, 0, 0], .012, tk);
  // vending machines
  const vm = canvas(256, 480, (x, w, h) => { x.fillStyle = '#f4f6ff'; x.fillRect(0, 0, w, h); x.fillStyle = '#ff2f8e'; x.fillRect(0, 0, w, 62); x.fillStyle = '#fff'; x.font = '40px "Dela Gothic One"'; x.textAlign = 'center'; x.fillText('ノイズ', w / 2, 46); const cs = ['#27e6ff', '#ff2f8e', '#e6ff2e', '#ff7a2e', '#7a5bff']; for (let r = 0; r < 3; r++) for (let i = 0; i < 6; i++) { x.fillStyle = cs[(i * 2 + r) % 5]; x.fillRect(18 + i * 38, 84 + r * 84, 26, 58); x.fillStyle = '#fff'; x.fillRect(18 + i * 38, 100 + r * 84, 26, 9); x.fillStyle = '#334'; x.fillRect(12 + i * 38, 148 + r * 84, 38, 5); } x.fillStyle = '#1b1d29'; x.fillRect(30, 375, 196, 70); });
  for (const [x, c] of [[-1.5, '#ff2f8e'], [-.25, '#27e6ff']]) { add(bx(1.12, 2.1, .85), toon(c), [x, 1.05, -10.2], [0, 0, 0], .02); const f = add(new THREE.PlaneGeometry(1.02, 1.98), new THREE.MeshBasicMaterial({ map: vm }), [x, 1.05, -9.76], [0, 0, 0], 0); f.material.color.setScalar(.92); f.castShadow = false; }
  // antenna mast, pipes, cones, crates
  add(new THREE.CylinderGeometry(.06, .1, 8, 8), metal, [2.8, 4, -9.8], [0, 0, 0], .012); for (let i = 0; i < 5; i++) add(bx(1.8 - i * .25, .05, .05), metal, [2.8, 4.6 + i * .7, -9.8], [0, i * .5, 0], 0); add(new THREE.SphereGeometry(.14, 12, 8), lamp('#ff3558'), [2.8, 8.1, -9.8], [0, 0, 0], 0);
  add(new THREE.CylinderGeometry(.14, .14, 14, 10), dark, [-10.3, .3, 1], [Math.PI / 2, 0, 0], .012); add(new THREE.CylinderGeometry(.09, .09, 14, 10), red, [-10.3, .6, 1], [Math.PI / 2, 0, 0], .012);
  for (const [x, z, r] of [[-3.4, 9.7, 0], [3.5, 9.9, .3], [4.6, 8.9, 0]]) { add(new THREE.ConeGeometry(.2, .62, 16), red, [x, .33, z], [0, 0, r], .012); add(new THREE.CylinderGeometry(.1, .135, .12, 16), toon('#ffffff'), [x, .36, z], [0, 0, r], 0); add(bx(.5, .05, .5), dark, [x, .03, z], [0, 0, 0], .01); }
  for (const [x, y, z, s, r] of [[-9.2, .4, -4.6, .8, .2], [-9.3, 1.1, -4.6, .6, .6], [-8.3, .35, -4.2, .7, -.3]]) { add(bx(s, s, s), toon('#7a6bff'), [x, y, z], [0, r, 0], .015); add(bx(s * 1.01, s * .16, s * 1.01), lime, [x, y, z], [0, r, 0], 0); }

  // ---- light
  const sun = new THREE.DirectionalLight('#ffe2d0', 2.7), hemi = new THREE.HemisphereLight('#8f8cff', '#ff7fae', .95);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = .03; sun.shadow.bias = -.0005; Object.assign(sun.shadow.camera, { near: 1, far: 70 });
  scene.add(sun, sun.target, hemi);

  // ---- floating motes
  const MN = 260, motes = new THREE.InstancedMesh(new THREE.OctahedronGeometry(.012), new THREE.MeshBasicMaterial({ color: '#ffd2a8' }), MN); motes.material.color.multiplyScalar(2.5); motes.frustumCulled = false; g.add(motes);
  const mo = Array.from({ length: MN }, () => [R() * 20 - 10, R() * 6, R() * 20 - 10, R() * 7, .5 + R()]);

  const lampBase = signs.map(s => s.mat.color.clone());
  return {
    U, group: g, roof, mirror, sun, hemi, sky, city,
    // light direction is chosen per shot (as an anime lighting pass would) while the painted sun stays put
    light(dir, target = [0, 1, 0], size = 9, color = '#ffe2d0', power = 2.9, amb = 1.1) {
      sun.target.position.set(...target); sun.position.set(...target).addScaledVector(new THREE.Vector3(...dir).normalize(), 30);
      sun.color.set(color); sun.intensity = power; hemi.intensity = amb;
      Object.assign(sun.shadow.camera, { left: -size, right: size, top: size, bottom: -size }); sun.shadow.camera.updateProjectionMatrix();
    },
    update(t) {
      U.uT.value = t; const mu = U.uMute.value;
      signs.forEach((s, i) => s.mat.color.copy(lampBase[i]).multiplyScalar(Math.max(.05, 1 - mu * 1.05) * (i === 3 && Math.sin(t * 37) > .85 ? .4 : 1)));
      bill.material.color.setScalar(1.25 * Math.max(.06, 1 - mu)); cars.visible = mu < .9;
      scene.fog.color.set('#b0568f').lerp(new THREE.Color('#40405e'), mu * .9);
      carD.forEach((c, i) => { m4.makeTranslation(c.x, c.y, (c.lane % 2 ? 1 : -1) * ((c.o + t * c.s) % 520 - 60) + (c.lane % 2 ? 0 : 400)); cars.setMatrixAt(i, m4); }); cars.instanceMatrix.needsUpdate = true;
      mo.forEach((p, i) => { m4.makeRotationY(t + p[3]); m4.setPosition(p[0] + Math.sin(t * .5 + p[3]) * .6, (p[1] + t * .22 * p[4]) % 6, p[2] + Math.cos(t * .4 + p[3]) * .6); motes.setMatrixAt(i, m4); }); motes.instanceMatrix.needsUpdate = true; motes.visible = mu < .5;
    },
  };
}
