import fs from "node:fs";
import assert from "node:assert/strict";
const engine=fs.readFileSync(new URL("./engine.js",import.meta.url),"utf-8");
const {Wave}=await import("data:text/javascript;base64,"+Buffer.from(engine+"\nexport {Wave};").toString("base64"));
const page=fs.readFileSync(new URL("./index.html",import.meta.url),"utf-8");
const binaries=[...page.matchAll(/bytes\("([A-Za-z0-9+/=]+)"\)/g)].map(v=>Buffer.from(v[1],"base64"));
assert.equal(binaries.length,2);
let reference=[],index=0;
for(const [n,binary] of binaries.entries()){
  const {instance}=await WebAssembly.instantiate(binary,{});
  const wave=new Wave(instance.exports);
  let error=0,cases=0,maxIncrease=0;
  for(const f of [.5,2,5.25,12])for(const g of [0,.15,2])for(const kind of ["pluck","single","double"]){
    wave.reset(f,g,kind);
    let e=1;
    for(let frame=0;frame<128;frame++){
      wave.step(128);
      let q=wave.energy()/wave.energy0;
      assert.ok(Number.isFinite(q)&&q>=0);
      assert.equal(wave.u[0],0);assert.equal(wave.u[256],0);
      if(g===0)error=Math.max(error,Math.abs(q-1));
      maxIncrease=Math.max(maxIncrease,q-e);
      e=q;
      if(n===0)reference.push(wave.u[96]);else assert.equal(wave.u[96],reference[index++]);
      if(kind==="single"&&g===0){
        const omega=2/wave.dt*Math.asin(Math.sqrt(wave.r[0])*Math.sin(Math.PI/512));
        assert.ok(Math.abs(wave.u[128]-.008*Math.cos(omega*wave.seconds))<1.e-10);
      }
    }
    assert.equal(wave.seconds,2);
    assert.ok(g===0||e<.99);
    cases++;
  }
  assert.ok(error<1.e-10 && maxIncrease<1.e-10);
  console.log("PASS",n===0?"SIMD":"scalar",cases,"scenarios; max energy drift",error,"max stepwise increase",maxIncrease);
}
assert.equal(index,reference.length);
console.log("PASS",index,"matching samples");
