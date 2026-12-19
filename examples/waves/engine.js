"use strict";
class Wave {
  constructor(exports){
    this.kernel=exports.fplus;
    let ptr=(Number(exports.__heap_base)+15)&~15;
    const allocate=n=>{
      const view=new Float64Array(exports.memory.buffer,ptr,n);
      ptr+=(n*8+15)&~15;
      return view;
    };
    this.u=allocate(257); this.p=allocate(257);
    this.next=allocate(257); this.r=allocate(255); this.d=allocate(255);
    this.initial=new Float64Array(257);
    this.samples=[];
    this.position=96;
    this.dt=1/8192;
    this.dx=1/256;
  }
  reset(freq,gamma,kind){
    if(!(freq>=.5&&freq<=12&&gamma>=0&&gamma<=2))throw Error("參數超出範圍");
    this.steps=0;this.c=2*freq;
    this.r.fill((this.c*this.dt/this.dx)**2);
    this.d.fill(gamma*this.dt);
    this.initial.fill(0);this.u.fill(0);this.p.fill(0);this.next.fill(0);
    for(let i=1;i<256;i++){
      const x=i/256;
      const y=kind==="pluck"?Math.min(x/.375,(1-x)/.625):Math.sin((kind==="double"?2:1)*Math.PI*x);
      this.initial[i]=this.u[i]=.008*y;
    }
    for(let i=1;i<256;i++){
      this.p[i]=this.u[i]+.5*this.r[0]*(this.u[i-1]-2*this.u[i]+this.u[i+1]);
    }
    this.energy0=this.energy();
    this.sampleAt(this.position);
  }
  step(n) {
    if(!Number.isSafeInteger(n)||n<0)throw Error("步數錯誤");
    for(let i=0;i<n;i++){
      const {u,p,next,r,d}=this;
      this.kernel(u.byteOffset,p.byteOffset+8,r.byteOffset,d.byteOffset,next.byteOffset+8);
      this.p=u; this.u=next; this.next=p;
      this.steps++;
      if(this.steps%32===0)this.sample();
    }
  }
  get seconds(){return this.steps*this.dt}
  sampleAt(index){
    if(!Number.isInteger(index)||index<1||index>255)throw Error("測點越界");
    this.position=index;this.samples.length=0;this.sample();
  }
  sample(){
    const s=this.samples;
    s.push([this.seconds,this.u[this.position]]);
    while(s[0][0]<this.seconds-2)s.shift();
  }
  energy(){
    const {u,p,c,dt,dx}=this;
    let v2=0,g=0;
    for(let i=1;i<=256;i++){
      v2+=((u[i]-p[i])/dt)**2;
      g+=(u[i]-u[i-1])*(p[i]-p[i-1]);
    }
    return .5*(dx*v2+(c*c/dx)*g);
  }
}
