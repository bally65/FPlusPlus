import {readFileSync} from "node:fs";
import {strict as assert} from "node:assert";
import vm from "node:vm";
const read=name=>readFileSync(new URL(name,import.meta.url),"utf8");
const html=read("index.html");
const binary=Buffer.from(html.match(/atob\("([A-Za-z0-9+/=]+)"\)/)[1],"base64");
const reference=JSON.parse(html.match(/const ref=(\{.*?\}), sizes=/)[1]);
const compiled=await WebAssembly.instantiate(binary,{});
assert.equal(WebAssembly.Module.imports(compiled.module).length,0);
const code=read("engine.js");
assert.ok(html.includes(code));
const lab=vm.runInNewContext(code+"\nmakeLab(instance)",{instance:compiled});
let prevError=Infinity,nmax=0,count=0;
for(const [n,[expected,scipy]]of Object.entries(reference)){
 const r=lab.solve(Number(n));
 assert.equal(r.energy,expected);
 assert.ok(Math.abs(r.energy-scipy)<2e-12);
 assert.ok(Math.abs(r.prob-1)<1e-11&&r.residual<1e-10);
 assert.ok(r.err<prevError);
 assert.equal(r.curve.length,+n);
 if(count)assert.ok(r.err/prevError<0.28&&r.err/prevError>0.24);
 prevError=r.err;count++;
 nmax=Math.max(nmax,r.residual);
 console.log("PASS",n,r.energy,r.residual);
}
assert.equal(count,5);
for (let i=1;i<=4000;i++){
 const h=40/(1+i),row=1+(i%97),e=-(i%101)/101,prior=i/10+0.1,off2=0.25/(h*h*h*h);
 assert.equal(lab.pivot(h,row,e,off2,prior),1/(h*h)-1/(row*h)-e-off2/prior);
}
console.log("PASS 4000 pivot cases, 5 native energies, independent reference, residual",nmax);
