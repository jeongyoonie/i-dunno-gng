import * as THREE from 'three';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { NOISE } from './world.js';

export function makePost(renderer, w, h, overlayCanvas) {
  const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(w, h, THREE.UnsignedIntType) });
  const bloom = new UnrealBloomPass(new THREE.Vector2(w / 2, h / 2), .34, .6, 1.0);
  const overlay = new THREE.CanvasTexture(overlayCanvas); overlay.minFilter = THREE.LinearFilter; overlay.generateMipmaps = false;
  const U = {};
  const defaults = { focus: 0, aperture: 0, sat: 1.08, vig: .5, ca: .00035, blur: 0, bx: .5, by: .5, lines: 0, lineCol: 1, impact: 0, flash: 0, bars: .5, fade: 0, seed: 0, tone: 0, split: 0, glitch: 0, uT: 0, izA: 8, izB: 40 };
  for (const k in defaults) U[k] = { value: defaults[k] };
  Object.assign(U, { tD: { value: rt.texture }, tZ: { value: rt.depthTexture }, tO: { value: overlay }, near: { value: .1 }, far: { value: 1000 }, asp: { value: w / h }, flashCol: { value: new THREE.Color('#fff') } });
  const quad = new FullScreenQuad(new THREE.ShaderMaterial({
    uniforms: U, depthTest: false, depthWrite: false, toneMapped: false,
    vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader: `varying vec2 v;uniform sampler2D tD,tZ,tO;uniform vec3 flashCol;uniform float ${Object.keys(defaults).join(',')},near,far,asp;${NOISE}
      float vz(vec2 p){float d=texture2D(tZ,p).x;return near*far/(far-d*(far-near));}
      float coc(float z){return clamp(aperture*abs(z-focus)/z,0.,.016);}
      vec3 smp(vec2 p){return min(texture2D(tD,clamp(p,.001,.999)).rgb,vec3(12.));}
      vec3 scene(vec2 p){
        if(aperture<=0.)return smp(p);
        float z=vz(p),c0=coc(z);vec3 s=smp(p);float w=1.;
        for(int i=1;i<36;i++){float r=sqrt(float(i)/36.),a=float(i)*2.39996+h21(p*733.)*6.28;vec2 o=vec2(cos(a),sin(a)*asp)*r;
          float zi=vz(p+o*.016);float ci=coc(zi);float use=zi<z?ci:min(ci,c0);vec2 q=p+o*max(use,.0);
          vec3 c=smp(q);float k=1.+max(max(c.r,c.g),c.b)*.8;k*=step(.0004,use);s+=c*k;w+=k;}
        return s/w;}
      // Khronos PBR neutral: keeps cel colours saturated, only rolls off highlights
      vec3 neutral(vec3 c){float x=min(c.r,min(c.g,c.b)),o=x<.08?x-6.25*x*x:.04;c-=o;float p=max(c.r,max(c.g,c.b));const float s=.76;if(p<s)return c;float d=1.-s,n=1.-d*d/(p+d-s);c*=n/p;return mix(c,vec3(n),1.-1./(.15*(p-n)+1.));}
      void main(){
        vec2 u=v,c=vec2(bx,by);
        if(split!=0.){float s=(u.x-.5)*.42+(u.y-.5);u+=vec2(.9,.38)*split*sign(s);}
        if(glitch>0.){float r=h21(vec2(floor(u.y*46.),seed));u.x+=(r-.5)*glitch*.12*step(.72,h21(vec2(floor(u.y*17.),seed+3.)));}
        vec2 d=u-c;vec3 col=vec3(0.);
        if(blur>0.){for(int i=0;i<14;i++)col+=smp(c+d*(1.-blur*(float(i)+h21(u*917.+seed))/14.));col/=14.;}
        else col=scene(u);
        float k=ca*(1.+glitch*7.)*(.3+dot(d,d)*4.);col.r=mix(col.r,smp(u+d*k*6.).r,.75);col.b=mix(col.b,smp(u-d*k*6.).b,.75);
        // grade: lifted violet shadows, warm highlights
        float l=dot(col,vec3(.25,.6,.15));col=mix(vec3(l),col,sat);
        col+=vec3(.012,.006,.030)*(1.-smoothstep(.0,.4,l));col*=mix(vec3(.96,.97,1.06),vec3(1.05,1.0,.95),smoothstep(.1,.9,l));
        if(tone>0.)col=mix(col,l*vec3(1.25,.10,.22)+vec3(.03,.0,.03),tone);
        col=neutral(col*1.06);col=pow(col,vec3(1./2.2));col=mix(col,col*col*(3.-2.*col),.42);
        float a=atan(d.y,d.x*asp),r=length(d*vec2(asp,1.));
        if(lines>0.){float n=h21(vec2(floor(a*70.),seed)),n2=h21(vec2(floor(a*151.),seed+5.));float e=smoothstep(.30+.40*n,.78+.3*n,r)*step(.55,n)*smoothstep(.5,.2,abs(fract(a*70.)-.5));e=max(e,smoothstep(.42+.4*n2,.9,r)*step(.7,n2)*smoothstep(.5,.1,abs(fract(a*151.)-.5)));col=mix(col,vec3(lineCol),clamp(e*lines,0.,1.));}
        // ink frames: depth separates hero (solid ink), creature (tone) and paper
        if(impact>0.){float g=dot(col,vec3(.4,.45,.15)),z=vz(u),rad=step(.60,h21(vec2(floor(a*80.),seed)))*smoothstep(.30,.62,r);
          float hi=smoothstep(.56,.60,g),scr=step(.34,length(fract(mat2(.707,.707,-.707,.707)*v*vec2(asp,1.)*62.)-.5));
          vec3 ink=vec3(.02,.01,.05),pap=vec3(1.),acc=impact>2.5?vec3(1.,.10,.32):vec3(.10,.85,1.);
          vec3 k=z<izA?mix(ink,pap,hi):z<izB?mix(ink,acc,max(hi,scr*.0+smoothstep(.30,.34,g)*scr)):mix(pap,ink,rad);
          col=impact>1.5&&impact<2.5?1.-k:impact>2.5?(z<izB?k:mix(acc,ink,rad)):k;}
        col*=1.-vig*smoothstep(.35,1.05,length((v-.5)*vec2(1.25,1.)*1.25));
        col+=(h21(v*1931.+seed)-.5)*.012;
        vec4 o=texture2D(tO,v);col=mix(col,flashCol,flash);col=o.rgb+col*(1.-o.a);
        col*=1.-fade;if(abs(v.y-.5)>.5-.06*bars*2.)col=vec3(0.);
        gl_FragColor=vec4(col,1.);}` }));
  return {
    U, overlay, bloom, rt,
    set(o) { for (const k in defaults) U[k].value = o[k] ?? defaults[k]; },
    render(scene, cam) {
      U.near.value = cam.near; U.far.value = cam.far;
      renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scene, cam);
      bloom.render(renderer, null, rt, 0, false);
      renderer.setRenderTarget(null); quad.render(renderer);
    },
  };
}
