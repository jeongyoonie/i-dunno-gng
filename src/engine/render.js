import * as THREE from 'three';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';

// Uniforms every patched material shares.
export const U = {
  time: { value: 0 }, shift: { value: 0 }, shiftAt: { value: new THREE.Vector3() },
  drift: { value: 0 },             // how far the world has been moved under the player: what hangs in the air has to come along
  wet: { value: 0 },               // rain on whatever faces up, 0..1
  flPos: { value: new THREE.Vector3() }, flDir: { value: new THREE.Vector3(0, 0, -1) }, flCos: { value: 0.8 }, flOn: { value: 0 },
};

export const NOISE = /* glsl */`
float h13(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);vec2 e=vec2(1,0);
return mix(mix(mix(h13(i),h13(i+e.xyy),f.x),mix(h13(i+e.yxy),h13(i+e.xxy),f.x),f.y),
mix(mix(h13(i+e.yyx),h13(i+e.xyx),f.x),mix(h13(i+e.yxx),h13(i+e.xxx),f.x),f.y),f.z);}
`;

const VERT = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}';
// The camera stops down when much of the picture is burnt out: how far, from the bloom, once a frame.
const METER = `varying vec2 vUv;varying float ex;uniform sampler2D tBloom;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);vec3 s=vec3(0);
for(int i=0;i<48;i++)s+=min(texture2D(tBloom,vec2(float(i%8)+.5,float(i/8)+.5)/vec2(8.,6.)).rgb,vec3(1.));ex=1./(1.+dot(s,vec3(.3,.59,.11))*.05);}`;
const pass = (uniforms, fragmentShader, vertexShader = VERT) => new FullScreenQuad(new THREE.ShaderMaterial({
  uniforms, fragmentShader: 'varying vec2 vUv;\n' + fragmentShader, vertexShader, depthTest: false, depthWrite: false,
}));
const v = value => ({ value }), vecs = n => Array.from({ length: n }, () => new THREE.Vector3());

const BRIGHT = `uniform sampler2D t;uniform vec2 px;void main(){vec3 c=vec3(0);
for(int i=0;i<4;i++){vec2 o=(vec2(i&1,i>>1)-.5)*px*2.;c+=min(texture2D(t,vUv+o).rgb,vec3(12.));}c*=.25;
float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(.7,2.2,l),1.);}`;
const BLUR = `uniform sampler2D t;uniform vec2 d;void main(){vec3 c=texture2D(t,vUv).rgb*.227;
for(int i=1;i<5;i++){float w=i==1?.195:i==2?.122:i==3?.054:.016;c+=(texture2D(t,vUv+d*float(i)*1.4).rgb+texture2D(t,vUv-d*float(i)*1.4).rgb)*w;}
gl_FragColor=vec4(c,1.);}`;

// Low-res: contact shadow from depth, floors that shine back (alpha = 1 - how wet, see materials.js), light hanging in the air round lamps
// and in the phone's beam, bloom, exposure, tape-ish grade.
const GRADE = NOISE + /* glsl */`
varying float ex;uniform sampler2D tCol,tDep,tBloom;uniform mat4 iproj,camW,proj;uniform vec2 pscale,hK[2];
uniform vec3 up,sky,glow,pP[6],pC[6],hP[2],hD[2],hC[2];uniform float haze,veil;
uniform vec3 lp,ld,tint,beamC;uniform float lcos,lint,time,aoK,bloomK,expo,sat,air,lift,aspect,dark;
float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
vec3 vp(vec2 u){vec4 p=iproj*vec4(vec3(u,texture2D(tDep,u).r)*2.-1.,1.);return p.xyz/p.w;}
// What hangs in the air from o along d, as far as L: round every lamp, and in the cones of the two that matter.
vec3 air3(vec3 o,vec3 d,float L,float j){vec3 s=vec3(0);
  for(int i=0;i<6;i++){vec3 k=o-pP[i];float b=dot(d,k),q=inversesqrt(max(dot(k,k)-b*b,.006));float x=q*(atan((L+b)*q)-atan(b*q));s+=pC[i]*x*(veil+.5*x)*smoothstep(.1,3.4,length(k));}
  for(int i=0;i<2;i++)if(hC[i].r>0.){vec3 k=hP[i]-o;float b=dot(d,k),D=sqrt(max(dot(k,k)-b*b,.09)),A=atan(-b/D),B=atan((min(L,30.)-b)/D),q=0.;
    for(int n=0;n<8;n++)q+=smoothstep(hK[i].x,hK[i].y,dot(normalize(d*(b+D*tan(mix(A,B,(float(n)+j)/8.)))-k),hD[i]));
    s+=hC[i]*q*(B-A)/(8.*D)*smoothstep(.1,3.4,length(k));}
  return s*haze;}
vec3 film(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){
  vec4 tc=texture2D(tCol,vUv);vec3 c=tc.rgb,p=vp(vUv),V=normalize(p);
  float j=ign(gl_FragCoord.xy+fract(time)*61.),z=-p.z,W=1.-tc.a;
  if(z>.55&&z<30.){
    vec3 n=normalize(cross(dFdx(p),dFdy(p)));float s=0.;
    for(int i=0;i<9;i++){float a=float(i)*2.4+j*6.283,q=(float(i)+.5)/9.;
      vec3 d=vp(vUv+vec2(cos(a),sin(a))*q*.5/z*pscale)-p;float l=length(d)+1e-4;
      s+=max(0.,dot(n,d/l)-.15)*(1.-smoothstep(0.,.8,l));}
    c*=1.-min(.85,s/9.*aoK);
  }
  if(W>.03&&z<60.){
    vec3 wp=(camW*vec4(p,1.)).xyz,N=normalize(up+(vec3(vn(wp*7.),vn(wp*7.+31.),vn(wp*7.+57.))-.5)*(.05+.16*(1.-W))*min(1.,8./z)),R=reflect(V,N),r=sky+glow*exp(-7.*max(dot(R,up),0.));
    float t=(.05+.008*z/max(-dot(V,N),.03))*(1.+.4*j),far=40.,s=0.;bool was=false;      // sets out a few pixels off, or it hits the floor it left
    for(int i=0;i<24;i++){vec3 q=p+R*t;vec4 h=proj*vec4(q,1.);vec2 u=h.xy/h.w*.5+.5;
      if(q.z>-.05||u.x<0.||u.x>1.||u.y>1.||u.y<0.)break;
      bool hid=vp(u).z>q.z;
      if(hid&&!was){float a=s,b=t,d=0.;           // it has gone behind something: through its face, or only past its edge?
        for(int k=0;k<6;k++){float m=(a+b)*.5;q=p+R*m;h=proj*vec4(q,1.);u=h.xy/h.w*.5+.5;d=vp(u).z-q.z;if(d>0.)b=m;else a=m;}
        vec3 m=texture2D(tCol,u).rgb;
        if(abs(d)<.1+b*.06&&m.g<1.8){vec2 e=smoothstep(0.,.12,min(u,1.-u));r=mix(r,min(m,vec3(.6)),e.x*e.y);far=b;break;}}      // the lamps themselves are too thin to hit: air3 has them
      was=hid;s=t;t*=1.27;}
    float F=.05+.95*pow(1.-max(-dot(V,N),0.),4.);
    c=mix(c,mix(c,r,exp(-z*z*.0012))+air3(p,R,far,j)*1.6,min(1.,F*W*1.15));      // the fog stands in front of a far puddle too
  }
  if(lint>0.){
    float L=min(length(p),10.),st=L/12.,s=0.;
    for(int i=0;i<12;i++){vec3 q=V*(float(i)+j)*st,w=q-lp;float l=length(w);
      float k=smoothstep(lcos,1.,dot(w/l,ld));
      vec3 wp=(camW*vec4(q,1.)).xyz+vec3(time*.13,-time*.07,time*.1);
      s+=k*k/(.6+l*l)*(.1+2.2*vn(wp*1.4)*vn(wp*3.7+9.));}
    c+=beamC*s*st*lint*air;
  }
  c+=air3(vec3(0),V,min(length(p),70.),j)+glow*exp(-7.*max(dot(V,up),0.))*(1.-exp(-z*z*.0012));
  c+=texture2D(tBloom,vUv).rgb*bloomK;
  vec2 e=(vUv-.5)*vec2(aspect,1.);
  c*=expo*ex*mix(1.,pow(mix(.12,1.,smoothstep(1.15,.18,dot(e,e)*1.9)),1.6),dark);      // the lens: before the film, so that a lamp in the corner stays a lamp
  float m=max(c.r,max(c.g,c.b))+1e-5;
  c=mix(c/m*film(vec3(m)),film(c),.5);         // and keeps some of its colour
  float y=dot(c,vec3(.3,.59,.11));
  c=mix(vec3(y),c,sat)*tint;
  c=pow(max(c,0.),vec3(.4545))+lift*(1.-y);
  gl_FragColor=vec4(c,1.);
}`;

// Full-res: a tape of it. Chroma lags and smears, luma rings, lines jitter, heads clog when it is near.
const TAPE = NOISE + /* glsl */`
uniform sampler2D t;uniform vec2 res;uniform float time,glitch,grain,hurt,pulse,fade,aspect,lens,fov,dark;uniform vec3 fadeC;
float h(vec2 p){return h13(vec3(p,floor(time*24.)));}
vec3 yiq(vec3 c){return vec3(dot(c,vec3(.299,.587,.114)),dot(c,vec3(.596,-.274,-.322)),dot(c,vec3(.211,-.523,.312)));}
void main(){
  vec2 q=vUv-.5;float r2=dot(q*vec2(aspect,1.),q*vec2(aspect,1.));
  vec2 u=.5+q*(1.+r2*.045)*.985;float rim=1.;
  if(lens>0.){                                 // the glass in a front door
    vec2 p=q*vec2(aspect,1.)*2.2;float r=length(p);
    u=.5+p/max(r,1e-4)*tan(min(r*1.07,1.3))/tan(fov*.5)*.5/vec2(aspect,1.);
    rim=smoothstep(1.,.8,r+.02*vn(vec3(p*3.,2.)));
  }
  float ln=floor(u.y*res.y),fr=floor(time*24.);
  float bar=smoothstep(.06,0.,abs(fract(u.y*.8+time*.21)-.5)-.02);
  float tear=step(1.-glitch*.35,h13(vec3(floor(ln/7.),fr,3.)))*(h13(vec3(floor(ln/7.),fr,9.))-.5);
  u.x+=(h13(vec3(ln,fr,1.))-.5)*(.0009+glitch*.012*bar)+tear*glitch*.16;
  u.x+=sin(u.y*9.+time*3.)*hurt*.004;
  vec2 px=1./res;
  vec3 a=texture2D(t,u).rgb;float Y=yiq(a).x;
  float Yl=yiq(texture2D(t,u-vec2(px.x*1.6,0)).rgb).x,Yr=yiq(texture2D(t,u+vec2(px.x*1.6,0)).rgb).x;
  Y+=(Y-(Yl+Yr)*.5)*.55;
  vec2 C=vec2(0);for(int i=0;i<6;i++)C+=yiq(texture2D(t,u-vec2(px.x*(float(i)*1.5-1.5+glitch*9.),0)).rgb).yz;C/=6.;
  vec2 gp=floor(u*res);
  float g=h(gp)-.5,g2=h(floor(gp*vec2(.25,1.))+77.)-.5;
  float sq=sqrt(clamp(Y,0.,1.));Y+=(g*.6+g2*.4)*grain*(.25+1.7*sq*(1.-Y));C+=g2*grain*(.12+.3*sq);      // black stays black
  Y+=glitch*bar*(h(vec2(gp.x*.3,ln))-.45)*.7*step(.45,h(vec2(floor(gp.x*.06),ln)));
  vec3 c=vec3(Y+.956*C.x+.621*C.y,Y-.272*C.x-.647*C.y,Y-1.106*C.x+1.703*C.y);
  float tp=min(1.,grain*8.);                   // no grain, no tape: by day the lines and the dark corners go with it
  c*=1.-.07*tp*(1.-sin(u.y*res.y*6.2831));
  float vg=smoothstep(1.15,.18,r2*1.9+hurt*.35+pulse*.12);
  c*=mix(1.,mix(.12,1.,vg),tp)/mix(1.,mix(.12,1.,smoothstep(1.15,.18,r2*1.9)),dark);
  c=mix(c,vec3(dot(c,vec3(.33)))*vec3(1.,.42,.38),hurt*.75*(1.-vg*.6))*rim;
  c*=step(0.,u.x)*step(u.x,1.)*step(0.,u.y)*step(u.y,1.);
  gl_FragColor=vec4(mix(c,fadeC,fade),1.);
}`;

const FEED = [new THREE.Vector3(), new THREE.Vector3()];

export class View {
  constructor(canvas) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.info.autoReset = false;
    this.scene = new THREE.Scene();
    this.cam = new THREE.PerspectiveCamera(62, 16 / 9, 0.04, 140);
    this.scene.add(this.cam);
    this.lines = 360;
    // What the rest of the game is allowed to turn.
    this.fx = { glitch: 0, grain: 0.13, hurt: 0, pulse: 0, fade: 1, expo: 1, sat: 0.72, air: 0.05, bloom: 0.5, ao: 1.5, bright: 0, fov: 62, lens: 0, haze: 0.003, veil: 0.015, wet: 0 };      // haze: how much of a lamp hangs in the air; veil: how far round it
    this.tint = new THREE.Color(1, 1, 1);
    this.glow = new THREE.Color(0, 0, 0);                    // over the horizon, out of doors
    this.fadeColor = new THREE.Color(0, 0, 0);
    this.scene.fog = new THREE.FogExp2(0x000000, 0.02);
    this.scene.background = new THREE.Color(0);
    this.sky = new THREE.HemisphereLight(0x8090a0, 0x302820, 0.05);
    this.scene.add(this.sky);

    const fl = this.fl = new THREE.SpotLight(0xe8f0ff, 0, 26, 0.62, 0.75, 1.75);
    fl.castShadow = true;
    fl.shadow.mapSize.set(1024, 1024);
    fl.shadow.camera.near = 0.12;
    fl.shadow.bias = -0.0006;
    fl.shadow.normalBias = 0.012;
    fl.map = cookie();
    this.scene.add(fl, fl.target);

    // Two more shadowed spots for lamps that matter, and a fixed set of plain ones. Counts never change:
    // three recompiles every material when they do.
    this.heroes = [0, 1].map(() => {
      const s = new THREE.SpotLight(0xffffff, 0, 30, 0.8, 0.5, 1.6);
      s.castShadow = true;
      s.shadow.mapSize.set(1024, 1024);
      s.shadow.camera.near = 0.2;
      s.shadow.bias = -0.0008;
      s.shadow.normalBias = 0.02;
      s.shadow.camera.layers.enable(1);           // layer 1: throws a shadow in these two lamps, and is never seen
      this.scene.add(s, s.target);
      return s;
    });
    this.points = Array.from({ length: 6 }, () => {
      const p = new THREE.PointLight(0xffffff, 0, 12, 1.7);
      this.scene.add(p);
      return p;
    });
    this.scene.add(this.dust = dust());

    this.bright = pass({ t: v(null), px: v(new THREE.Vector2()) }, BRIGHT);
    this.blur = pass({ t: v(null), d: v(new THREE.Vector2()) }, BLUR);
    const aspect = v(1), dark = v(1);
    this.grade = pass({
      aspect, dark,
      tCol: v(null), tDep: v(null), tBloom: v(null), iproj: v(new THREE.Matrix4()), camW: v(new THREE.Matrix4()), pscale: v(new THREE.Vector2()),
      lp: v(new THREE.Vector3()), ld: v(new THREE.Vector3()), tint: v(this.tint), beamC: v(new THREE.Color(0.8, 0.88, 1)),
      proj: v(new THREE.Matrix4()), up: v(new THREE.Vector3()), sky: v(new THREE.Color()), glow: v(this.glow), haze: v(0), veil: v(0),
      pP: v(vecs(6)), pC: v(vecs(6)), hP: v(vecs(2)), hD: v(vecs(2)), hC: v(vecs(2)), hK: v([new THREE.Vector2(), new THREE.Vector2()]),
      lcos: v(0), lint: v(0), time: U.time, aoK: v(1), bloomK: v(1), expo: v(1), sat: v(1), air: v(0), lift: v(0),
    }, GRADE, METER);
    this.tape = pass({
      t: v(null), res: v(new THREE.Vector2()), time: U.time, glitch: v(0), grain: v(0), hurt: v(0), pulse: v(0),
      fade: v(1), aspect, dark, lens: v(0), fov: v(1), fadeC: v(this.fadeColor),
    }, TAPE);
    addEventListener('resize', () => this.resize());
    this.resize();
  }

  resize() {
    const w = innerWidth, h = innerHeight, a = w / h, H = this.lines, W = Math.round(H * a);
    this.r.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    this.r.setSize(w, h, false);
    this.cam.aspect = a;
    for (const k of ['rt', 'g', 'b0', 'b1']) this[k]?.dispose();
    const hf = { type: THREE.HalfFloatType, depthBuffer: false };
    this.rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedIntType) });
    this.g = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false });
    this.b0 = new THREE.WebGLRenderTarget(W >> 2, H >> 2, hf);
    this.b1 = new THREE.WebGLRenderTarget(W >> 2, H >> 2, hf);
    this.tape.material.uniforms.res.value.set(W, H);
    this.tape.material.uniforms.aspect.value = a;
  }

  draw(q, target) { this.r.setRenderTarget(target); q.render(this.r); }

  render() {
    const { r, cam, fx, rt, b0, b1 } = this;
    r.info.reset();
    cam.fov = fx.fov;
    cam.updateProjectionMatrix();
    U.wet.value = fx.wet;
    for (const { intensity, shadow: s } of [this.fl, ...this.heroes]) s.autoUpdate = intensity > 0.02 || !s.map;     // a lamp that is off casts nothing
    r.setRenderTarget(rt);
    r.render(this.scene, cam);
    if (this.sleeping) return;
    let m = this.bright.material.uniforms;
    m.t.value = rt.texture; m.px.value.set(1 / rt.width, 1 / rt.height);
    this.draw(this.bright, b0);
    m = this.blur.material.uniforms;
    for (let i = 0; i < 2; i++) {
      m.t.value = b0.texture; m.d.value.set((1 + i) / b0.width, 0); this.draw(this.blur, b1);
      m.t.value = b1.texture; m.d.value.set(0, (1 + i) / b0.height); this.draw(this.blur, b0);
    }
    m = this.grade.material.uniforms;
    m.tCol.value = rt.texture; m.tDep.value = rt.depthTexture; m.tBloom.value = b0.texture;
    m.iproj.value.copy(cam.projectionMatrixInverse); m.camW.value.copy(cam.matrixWorld).elements[13] -= U.drift.value;
    m.pscale.value.set(cam.projectionMatrix.elements[0] / 2, cam.projectionMatrix.elements[5] / 2);
    m.lp.value.copy(U.flPos.value).applyMatrix4(cam.matrixWorldInverse);
    m.ld.value.copy(U.flDir.value).transformDirection(cam.matrixWorldInverse);
    const eye = cam.matrixWorldInverse;
    m.proj.value.copy(cam.projectionMatrix); m.up.value.set(0, 1, 0).transformDirection(eye); m.sky.value.copy(this.scene.background); m.haze.value = fx.haze; m.veil.value = fx.veil;
    this.points.forEach((q, i) => { m.pP.value[i].copy(q.position).applyMatrix4(eye); m.pC.value[i].setFromColor(q.color).multiplyScalar(q.intensity * (q.userData.l?.air ?? 1)); });
    this.heroes.forEach((q, i) => {
      m.hP.value[i].copy(q.position).applyMatrix4(eye); m.hD.value[i].copy(q.target.position).sub(q.position).transformDirection(eye); m.hC.value[i].setFromColor(q.color).multiplyScalar(q.intensity / (1 + q.intensity / 60));
      m.hK.value[i].set(Math.cos(q.angle), Math.cos(q.angle * (1 - q.penumbra)) + 1e-3);
    });
    m.lcos.value = U.flCos.value; m.lint.value = U.flOn.value;
    m.aoK.value = fx.ao; m.bloomK.value = fx.bloom; m.expo.value = fx.expo * (1 + fx.bright); m.sat.value = fx.sat; m.air.value = fx.air; m.lift.value = fx.bright * 0.05; m.dark.value = fx.lens ? 0 : Math.min(1, fx.grain * 8);
    this.draw(this.grade, this.g);
    m = this.tape.material.uniforms;
    m.t.value = this.g.texture;
    for (const k of ['glitch', 'grain', 'hurt', 'pulse', 'fade', 'lens']) m[k].value = fx[k];
    m.fov.value = fx.fov * Math.PI / 180;
    this.draw(this.tape, null);
  }

  /**
   * A security camera's picture, into a small target (half floats: it is linear and dark). The caller decides how often.
   * It sees in the dark by a lamp of its own, so hi-vis tape shines back at it. It does not see your hands, and it makes do with the shadows of the last frame.
   */
  feed(cam, target, dark = 0.8) {
    const { r, dust, sky, scene: { fog } } = this, hands = this.cam.children.filter(o => !o.isLight && o.visible), was = [sky.intensity, fog.density, U.flCos.value, U.flOn.value];
    const [at, dir] = FEED;
    at.copy(U.flPos.value); dir.copy(U.flDir.value);
    dust.visible = false; hands.forEach(o => { o.visible = false; });
    sky.intensity = dark; fog.density *= 0.5;
    U.flPos.value.setFromMatrixPosition(cam.matrixWorld); cam.getWorldDirection(U.flDir.value); U.flCos.value = 0.3; U.flOn.value = 0.6;
    r.shadowMap.autoUpdate = false;
    r.setRenderTarget(target);
    r.render(this.scene, cam);
    r.shadowMap.autoUpdate = true;
    U.flPos.value.copy(at); U.flDir.value.copy(dir);
    [sky.intensity, fog.density, U.flCos.value, U.flOn.value] = was;
    dust.visible = true; hands.forEach(o => { o.visible = true; });
  }
}

// The phone LED: hot middle, a ring where the lens ends, a thumbprint.
function cookie() {
  const c = document.createElement('canvas'), x = c.getContext('2d'), n = c.width = c.height = 256;
  x.fillStyle = '#000'; x.fillRect(0, 0, n, n);
  const g = x.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
  for (const [o, l] of [[0, 255], [0.14, 224], [0.32, 140], [0.55, 82], [0.7, 66], [0.76, 74], [0.82, 38], [0.94, 9], [1, 0]]) g.addColorStop(o, `rgb(${l},${l},${l})`);
  x.fillStyle = g; x.fillRect(0, 0, n, n);
  x.globalCompositeOperation = 'multiply';
  for (let i = 0; i < 26; i++) {
    const a = i * 2.4, d = 20 + i * 3.6, s = 12 + (i * 37 % 30);
    const b = x.createRadialGradient(n / 2 + Math.cos(a) * d, n / 2 + Math.sin(a) * d, 0, n / 2 + Math.cos(a) * d, n / 2 + Math.sin(a) * d, s);
    b.addColorStop(0, 'rgba(120,120,120,.32)'); b.addColorStop(1, 'rgba(255,255,255,0)');
    x.fillStyle = b; x.fillRect(0, 0, n, n);
  }
  return new THREE.CanvasTexture(c);
}

// Motes, wrapped round the camera, visible only where the beam is.
function dust() {
  const n = 420, S = 7, p = new Float32Array(n * 3).map(() => Math.random() * S);
  const g = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(p, 3));
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { time: U.time, drift: U.drift, flPos: U.flPos, flDir: U.flDir, flCos: U.flCos, flOn: U.flOn, amount: v(1) },
    vertexShader: `uniform float time,drift,flCos,flOn,amount;uniform vec3 flPos,flDir;varying float a;void main(){
      vec3 q=position+vec3(0,drift,0)+vec3(sin(time*.21+position.y),-time*.045+sin(time*.3+position.x)*.12,cos(time*.17+position.z))*.4;
      vec3 w=mod(q-cameraPosition,${S}.)-${S / 2}+cameraPosition;vec4 mv=viewMatrix*vec4(w,1.);gl_Position=projectionMatrix*mv;
      vec3 d=w-flPos;float l=length(d);a=smoothstep(flCos,1.,dot(d/l,flDir))*flOn*amount/(.6+l*l)*smoothstep(.25,.6,l);
      gl_PointSize=clamp(3.2/-mv.z,1.,3.);}`,
    fragmentShader: 'varying float a;void main(){if(a<.004)discard;gl_FragColor=vec4(vec3(.85,.92,1.)*a*.055,1.);}',
  });
  const o = new THREE.Points(g, m);
  o.frustumCulled = false;
  return o;
}
