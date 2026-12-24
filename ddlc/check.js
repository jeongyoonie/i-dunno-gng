// The contract between script.js, art.js, sound.js and index.html. Run: node check.js [script|art|sound]
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const load=(f,name)=>{const c=vm.createContext({console,Math});vm.runInContext(fs.readFileSync(path.join(__dirname,f),'utf8')+`;globalThis.out=${name}`,c);return c.out};
const girls=['sayori','natsuki','yuri','monika'],faces=['happy','shy','sad','surprised','blank'];
const ifs=['late','morning','day','tabAway','neverLeft','quick','slow','deletedSomeone','readFiles'];
const checks={
  script(){
    const S=load('script.js','SCRIPT');
    const beats=(name,min,max,who=girls)=>{
      const list=name.split('.').reduce((o,k)=>o?.[k],S);
      assert(Array.isArray(list)&&list.length>=min&&list.length<=max,`${name}: want ${min}-${max} beats, got ${list?.length}`);
      for(const b of list){
        assert(who.includes(b.who),`${name}: speaker ${b.who}`);assert(faces.includes(b.face),`${name}: face ${b.face}`);
        assert(b.text&&b.text.length<=190,`${name}: text too long (${b.text?.length}): ${b.text}`);
        assert(!b.if||(name==='finale'&&ifs.includes(b.if)),`${name}: if ${b.if}`);
        for(const [,t] of b.text.matchAll(/\{(\w+)\}/g))assert(['name','word','away','time'].includes(t),`${name}: token {${t}}`);
      }
      return list;
    };
    const seen=new Set();
    for(const [list,who,n] of [...girls.slice(0,3).map(g=>[S.words.filter(x=>x.who===g),g,32]),[S.monikaWords,'monika',24]]){
      assert.equal(list.length,n,`${who} words`);
      for(const x of list){
        assert(/^[a-z]{2,12}$/.test(x.w),`word ${x.w}`);assert(!seen.has(x.w),`duplicate ${x.w}`);seen.add(x.w);
        assert.equal(x.who,who);assert(x.line.length<=64,`line too long: ${x.line}`);
        assert(new RegExp(`\\b${x.w}\\b`,'i').test(x.line),`line lacks its word ${x.w}: ${x.line}`);
      }
    }
    assert.equal(S.words.length,96);
    const three=girls.slice(0,3),mon=['monika'];
    beats('open',5,8,three);beats('dayTwo',4,6,three);
    for(const g of three){beats(`react.${g}.love`,3,4,[g]);beats(`react.${g}.mild`,1,2,[g]);assert(!beats(`missing.${g}`,2,3,three).some(b=>b.who===g),`${g} speaks while missing`)}
    beats('arrive',4,6,mon);beats('allGone',3,5,mon);
    const f=beats('finale',14,24,mon);for(const i of ifs)assert(f.some(b=>b.if===i),`finale lacks if:${i}`);
    beats('beforeSong',2,3,mon);beats('afterSong',4,6,mon);beats('idle',20,24,mon);
    beats('endDelete',5,9);beats('endTogether',8,12);beats('endEarly',5,8,three);
    for(const g of girls)assert(S.chr[g].length>=200&&S.chr[g].length<=700,`chr.${g} length ${S.chr[g]?.length}`);
  },
  art(){
    const A=load('art.js','ART');
    for(const g of girls){
      const all=faces.map(f=>A.girl(g,f));
      for(const s of all){assert(s.startsWith('<svg')&&s.trim().endsWith('</svg>'));assert(s.includes('viewBox="0 0 200 320"'));assert(s.length<14000,`${g} svg ${s.length} bytes`)}
      assert.equal(new Set(all).size,5,`${g}: faces must differ`);
    }
    for(const m of ['day','dusk','void']){const s=A.room(m);assert(s.startsWith('<svg')&&s.includes('viewBox="0 0 1600 900"')&&s.includes('xMidYMax slice'))}
    assert(!/https?:(?!\/\/www\.w3\.org)|<image|<script/.test(fs.readFileSync(path.join(__dirname,'art.js'),'utf8')));
  },
  sound(){
    const S=load('sound.js','SOUND');
    for(const f of ['unlock','music','pick','glitch','click','song','stopSong','mute'])assert.equal(typeof S[f],'function',f);
  }
};
for(const k of process.argv[2]?[process.argv[2]]:Object.keys(checks)){checks[k]();console.log(k,'ok')}
