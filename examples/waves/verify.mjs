// Independent JS oracle checks all lanes and the same digest as the native C caller.
import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const payload=readFileSync(process.argv[2]);
const {instance}=await WebAssembly.instantiate(payload,{});
const {memory,fplus,__heap_base}=instance.exports;
let addr=(Number(__heap_base)+15)&~15;
function arr(n) {
  const view=new Float64Array(memory.buffer,addr,n);
  addr+=(n*8+15)&~15;
  return view;
}
const u=arr(257),prev=arr(255),r=arr(255),loss=arr(255),out=arr(257);
const bits=new BigUint64Array(memory.buffer,out.byteOffset,257);
let state=+(process.argv[3]??1);
function draw(){state=(Math.imul(1664525,state)+1013904223)>>>0;return ((state>>>16)-32768)/32768}
for(let i=0;i<255;i++){
  prev[i]=u[i+1]=draw();r[i]=.140625;loss[i]=.0001220703125;
}
let hash=14695981039346656037n;
out[0]=30;out[256]=50;
for(let t=0;t<1024;t++){
  fplus(u.byteOffset,prev.byteOffset,r.byteOffset,loss.byteOffset,out.byteOffset+8);
  assert.equal(out[0],30);assert.equal(out[256],50);
  for(let i=0;i<255;i++){
    const mid=u[i+1]+u[i+1];
    const want=(mid-(1-loss[i])*prev[i]+r[i]*(u[i]-mid+u[i+2]))/(1+loss[i]);
    assert.ok(Number.isFinite(out[i+1])&&Object.is(want,out[i+1]));
    hash=BigInt.asUintN(64,(hash^bits[i+1])*1099511628211n);
  }
  prev.set(u.subarray(1,256));u.set(out.subarray(1,256),1);
}
console.log("PASS",hash.toString(16).padStart(16,"0"),261120);
