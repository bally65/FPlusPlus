// Minimal host for the verified FP64 WebAssembly pivot. All inputs are dimensionless atomic units.
function makeLab(wasm) {
  const {memory,fplus,__heap_base}=wasm.instance.exports;
  const start=(Number(__heap_base)+15)&~15;
  const cells=new Float64Array(memory.buffer,start,6);
  function pivot(h,i,e,off2,prior) {
    cells[0]=h;cells[1]=i;cells[2]=e;cells[3]=off2;cells[4]=prior;
    fplus(start,start+8,start+16,start+24,start+32,start+40);
    if(!Number.isFinite(cells[5]))throw new Error("nonfinite pivot");
    return cells[5];
  }
  function solve(n) {
    if(!Number.isInteger(n)||n<50||n>2000)throw new RangeError("unsupported grid");
    const h=40/(n+1),off=-0.5*(1/(h*h)),square=off*off;
    let lo=-2,hi=0,calls=0;
    for(let step=0;step<64;step++) {
      const e=(lo+hi)*0.5;
      let d=pivot(h,1,e,0,1);calls++;
      for(let i=2;i<=n&&d>0;i++) {d=pivot(h,i,e,square,d);calls++;}
      if(d<=0)hi=e;else lo=e;
    }
    const energy=(lo+hi)/2;
    // A fixed shift below the lowest eigenvalue makes the wavefunction solve positive definite.
    const a=new Float64Array(n+2),u=new Float64Array(n+2),rhs=new Float64Array(n+2);
    for(let i=1;i<=n;i++) {
      a[i]=pivot(h,i,-0.6,i===1?0:square,i===1?1:a[i-1]);
      if(a[i]<=0)throw new Error("nonpositive factor");
      u[i]=i*h*Math.exp(-i*h*0.7);
    }
    for(let k=0;k<24;k++) {
      rhs[1]=u[1];
      for(let i=2;i<=n;i++)rhs[i]=u[i]-(off/a[i-1])*rhs[i-1];
      let magnitude=0;
      for(let i=n;i>=1;i--) {
        u[i]=(rhs[i]-off*u[i+1])/a[i];
        magnitude+=u[i]*u[i];
      }
      const norm=Math.sqrt(magnitude);
      for(let i=1;i<=n;i++)u[i]/=norm;
    }
    let prob=0,res2=0;
    const curve=[];
    for(let i=1;i<=n;i++) {
      const r=i*h,p=u[i]*u[i];
      const residual=(1/(h*h)-1/r-energy)*u[i]+off*(u[i-1]+u[i+1]);
      res2+=residual*residual;
      prob+=p;
      curve.push([r,p/h]);
    }
    if(!(Math.abs(prob-1)<1e-11&&Math.sqrt(res2)<1e-10))throw new Error("wavefunction validation failed");
    return {n,h,energy,err:Math.abs(energy+.5),calls,curve,prob,residual:Math.sqrt(res2)};
  }
  return {pivot,solve};
}
