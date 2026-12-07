import fs from 'fs';
import {compileSong} from '/home/user/clementina-sdk/packages/assets/dist/audio.js';
const dir=new URL('../../assets', import.meta.url).pathname;
const inst=fs.readdirSync(dir+'/instruments').map(f=>JSON.parse(fs.readFileSync(dir+'/instruments/'+f)));
for (const f of fs.readdirSync(dir+'/songs')) {
  const s=JSON.parse(fs.readFileSync(dir+'/songs/'+f));
  const ids=new Set(inst.map(i=>i.id));
  for (const v of s.voices) for (const n of v.notes) if(!ids.has(n.instrumentId)) console.log('missing',n.instrumentId);
  const c=compileSong(s,inst);
  const sz=c.voices.map(v=>v.bytes.length);
  console.log(f, sz, sz.reduce((a,b)=>a+b), (c.samples/24000).toFixed(2)+'s');
}
