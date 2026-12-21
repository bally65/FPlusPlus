// Run against the finished local page. No network or browser driver required.
import {readFileSync as read} from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const local = name => read(new URL(name,import.meta.url), 'utf8');
const html = local('index.html'), code = html.split('<script>')[1].split('</script>')[0];
assert(html.includes("'sha256-"+createHash('sha256').update(code).digest('base64')+"'"));
assert(code.includes(local('engine.js')) && code.includes(local('ui.js')));
const packed = JSON.parse(code.match(/^const packed=(.+);$/m)[1]);
const labApi = (new Function(local('engine.js')+'\nreturn DigitLab;'))();
const {Lab,TRAIN,TEST,defaults,choices,prepare} = labApi;
const data = prepare(packed), nclasses = 10;
const counts = split => Array.from({length:10},(_,k)=>split.filter(y=>y===k).length);
assert.deepEqual(counts(data.y.slice(0,TRAIN)), [376,389,380,389,387,376,377,387,380,382]);
assert.deepEqual(counts(data.y.slice(TRAIN)), [178,182,177,183,181,182,181,179,174,180]);
assert(data.x.every(x => x>=0 && x<=1 && Number.isInteger(16*x)));
assert.equal(data.y.length,TRAIN+TEST);

const memory = new WebAssembly.Memory({initial:1});
const a = new Float64Array(memory.buffer), f = {};
for (const [k,mod] of Object.entries(data.modules)) {
  f[k] = new WebAssembly.Instance(mod,{env:{__linear_memory:memory}}).exports.fplus;
}
let ref = 0;
for(let j=0;j<64;j++){
  a[j]=j/11-3.8; a[64+j]=(j-1)*0.1; a[128+j]=0.9+j*0.7; ref+=a[j]*a[j+64];
}
a[192]=.013; a[193]=.98;
f.dot(0,512,2048);
assert.equal(a[256],ref);
for(const k of ['accumulate','sgd','adamw']){
  if(k==='adamw') f[k](0,512,1024,1536,1544,2048);
  else f[k](0,512,1536,2048);
  for(let j=0;j<64;j++) assert.equal(a[256+j],k==='accumulate' ? a[j]+a[j+64]*.013 :
    k==='sgd' ? a[j]-a[j+64]*.013 : a[j]*.98-a[j+64]/a[j+128]*.013);
}
console.log('PASS 193 exact FP64 values, class counts and pixel ranges');

// Unpadded scalar oracle, built directly from the checkpoint layout.
function reference(weights,h,x,label) {
  const head=h*64, b=head+10*h;
  const u=[];
  for(let i=0;i<h;i++){
    let z=weights[b+i];
    for(let j=0;j<64;j++) z+=weights[i*64+j]*x[j];
    u.push(Math.max(0,z));
  }
  const scores=[];
  for(let k=0;k<10;k++){
    let z=weights[b+h+k];
    for(let i=0;i<h;i++) z+=u[i]*weights[head+k*h+i];
    scores.push(z);
  }
  const p=scores.map(x=>Math.exp(x));
  const z=p.reduce((a,b)=>a+b);
  return {loss:Math.log(z)-scores[label],p:p.map(x=>x/z)};
}
function near(x,y,eps=1e-12) {
  assert(Math.abs(x-y)<=eps, x+' vs '+y);
}
const small=new Lab(data,{...defaults,width:8});
const example=data.x.slice(0,64);
const model=small.models[0], compact=model.save().w;
const digit=data.y[0], test=reference(compact,8,example,digit);
const pred=small.predict(example)[0];
test.p.forEach((v,k)=>near(v,pred.probs[k]));
model.g.fill(0);
model.backward(small.scratch.byteOffset,digit);
const analytic=[];
for(let r=0;r<model.rows;r++) analytic.push(...model.g.slice(64*r,64*r+model.active(r)));
const eps=1e-5;
let worst=0;
for(let i=0;i<compact.length;i++) {
  const v=compact[i];
  compact[i]=v+eps;
  const plus=reference(compact,8,example,digit).loss;
  compact[i]=v-eps;
  const minus=reference(compact,8,example,digit).loss;
  compact[i]=v;
  const slope=(plus-minus)/(2*eps);
  worst=Math.max(worst,Math.abs(analytic[i]-slope));
  near(analytic[i],slope,2e-8);
}
small.teach(example,digit);
const taught=small.snapshot();
for(let i=0;i<compact.length;i++) {
  const g=analytic[i], w=compact[i];
  near(taught.models[0].w[i], w-defaults.sgd*g);
  near(taught.models[1].w[i], w*(i<8*74?1-.01*defaults.adamw:1)-defaults.adamw*g/(Math.abs(g)+1e-8));
}
console.log('PASS',compact.length,'finite differences and full first-step weights. Max absolute error',worst);

const lab=new Lab(data);
assert.deepEqual(lab.models[0].w,lab.models[1].w);
assert.deepEqual(lab.latest.scores.map(s=>s.correct),[201,201]);
const archive=[...data.y.slice(TRAIN)];
for(let epoch=0;epoch<10;epoch++) {
  assert.equal(new Set(lab.indices).size,TRAIN);
  assert(lab.indices.every(i=>i<TRAIN));
  while(!lab.next()) {}
}
assert.equal(lab.steps,1200);
assert.deepEqual(archive,[...data.y.slice(TRAIN)]);
assert.deepEqual(lab.latest.scores.map(s=>s.correct),[1694,1711]);
lab.models.forEach((m,i)=>{
  const w=m.save().w;
  let correct=0, loss=0;
  for(let j=TRAIN;j<TRAIN+TEST;j++){
    const r=reference(w,m.h,data.x.subarray(64*j,64*j+64),data.y[j]);
    if(r.p.indexOf(Math.max(...r.p))===data.y[j]) ++correct;
    loss+=r.loss;
  }
  const verified=lab.latest.scores[i];
  assert.equal(verified.correct,correct);
  near(verified.loss,loss/TEST);
  console.log('PASS epoch 10',i?'AdamW':'SGD',correct+'/'+TEST,'loss',verified.loss);
});
for(let i=0;i<9;i++) lab.next();
lab.teach(example,digit);
const saved=lab.snapshot();
assert(!JSON.stringify(saved).includes('scratch'));
const other=Lab.from(data,JSON.parse(JSON.stringify(saved)));
for(let i=0;i<133;i++){lab.next();other.next()}
assert.deepEqual(lab.snapshot(),other.snapshot());
for(const defect of [
  x=>x.format='unknown', x=>x.models[1].v[0]=-1, x=>x.models.pop(),
  x=>x.models[0].w[1]=Infinity, x=>x.models[1].m.pop(),
  x=>x.settings.sgd=-1,x=>x.settings.width=65,x=>x.batch=120,
  x=>x.lessons=1e20,x=>x.history[3].scores[1].correct=1798,
  x=>x.history.pop(),x=>x.history[2].epoch=0,x=>x.seed=0
]) {
  const bad=structuredClone(saved);
  defect(bad);
  assert.throws(()=>Lab.from(data,bad));
}
console.log('PASS resumed states after 133 batches, 13 malformed files rejected');
for(const width of choices.width) for(const batch of choices.batch) {
  const l=new Lab(data,{...defaults,width,batch});
  while(!l.next()) {}
  assert.equal(l.steps,Math.ceil(TRAIN/batch));
  assert(l.latest.scores.every(s=>s.loss<l.history[0].scores[0].loss));
  const roundTrip=Lab.from(data,JSON.parse(JSON.stringify(l.snapshot())));
  assert.deepEqual(l.snapshot(),roundTrip.snapshot());
}
console.log('PASS 16 width × batch settings, including partial final minibatches');
