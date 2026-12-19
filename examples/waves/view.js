"use strict";
(async function(){
  const $=id=>document.getElementById(id);
  const bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  const simd=bytes("__SIMD__");
  const vector=WebAssembly.validate(simd);
  const compiled=await WebAssembly.instantiate(vector?simd:bytes("__BASIC__"),{});
  const wave=new Wave(compiled.instance.exports);
  $("engine").textContent=vector?"WASM SIMD · FP64":"WASM · FP64";
  let shape="pluck",rate=.5,running=false,timestamp=0,debt=0;
  const fmt=(n,d=2)=>Number(n).toFixed(d);
  const icon=play=>play?'<svg width="13" height="15" viewBox="0 0 13 15" fill="currentColor"><path d="M1 1v13L12 7.5Z"/></svg>':'<svg width="13" height="15" viewBox="0 0 13 15" fill="currentColor"><path d="M1 1h4v13H1zM8 1h4v13H8z"/></svg>';
  function setRunning(yes){
    running=yes;
    timestamp=performance.now();debt=0;
    $("toggle").innerHTML=icon(!yes)+(yes?"暫停":"播放");
    $("step").disabled=yes;
  }
  function initialize(){
    wave.reset(+$("freq").value,+$("decay").value,shape);
    $("freqOut").textContent=fmt(wave.c/2)+" Hz";
    $("decayOut").textContent=fmt(+$("decay").value)+" s⁻¹";
    $("speed").textContent=fmt(wave.c,1);
    $("cfl").textContent="Courant 數 "+fmt(Math.sqrt(wave.r[0]),3);
    timestamp=performance.now();debt=0;
    draw();
  }
  function context(canvas){
    const box=canvas.getBoundingClientRect();
    const k=Math.min(devicePixelRatio||1,3);
    if(canvas.width!==Math.round(box.width*k)||canvas.height!==Math.round(box.height*k)){
      canvas.width=Math.round(box.width*k);canvas.height=Math.round(box.height*k);
    }
    const c=canvas.getContext("2d");
    c.setTransform(k,0,0,k,0,0);
    c.clearRect(0,0,box.width,box.height);
    return {c,w:box.width,h:box.height};
  }
  function graph(id){
    const {c,w,h}=context($(id));
    const dark=id==="wave",l=dark?31:34,t=14,r=w-13,b=h-23;
    const y=value=>(t+b)/2-value*(b-t)/.020;
    const x=frac=>l+frac*(r-l);
    c.font='11px "SFMono-Regular",monospace';
    c.textBaseline="middle";
    c.lineWidth=1;
    for(let j=-8;j<=8;j+=4){
      const yy=y(j/1000);
      c.strokeStyle=dark?(j===0?"#698591":"#29464f"):(j===0?"#b4c7c2":"#e5ebe8");
      c.beginPath();c.moveTo(l,yy);c.lineTo(r,yy);c.stroke();
      c.fillStyle=dark?"#b1c9ca":"#607778";c.textAlign="right";
      c.fillText(j===0?"0":j>0?"+"+j:"−"+(-j),l-8,yy);
    }
    const divisions=w>510?8:4;
    const rightTime=Math.max(2,wave.seconds);
    for(let j=0;j<=divisions;j++){
      const u=j/divisions;
      c.strokeStyle=dark?"#29464f":"#e5ebe8";
      c.beginPath();c.moveTo(x(u),t);c.lineTo(x(u),b);c.stroke();
      if(j%(divisions/4)===0){
        c.textAlign=j===0?"left":j===divisions?"right":"center";
        c.fillStyle=dark?"#b1c9ca":"#607778";
        c.fillText(dark?fmt(u)+(j===divisions?" m":""):fmt(rightTime-2+2*u)+(j===divisions?" s":""),x(u),b+14);
      }
    }
    c.lineCap="round";c.lineJoin="round";
    const dot=(x,y,r,fill,border)=>{
      c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=fill;c.fill();
      if(border){c.strokeStyle=border;c.lineWidth=1.8;c.stroke();}
    };
    if(dark){
      const trace=(v)=>{c.beginPath();c.moveTo(x(0),y(v[0]));for(let i=1;i<=256;i++)c.lineTo(x(i/256),y(v[i]));};
      trace(wave.initial);c.strokeStyle="#92aeb6";c.lineWidth=1.4;c.setLineDash([5,5]);c.stroke();c.setLineDash([]);
      trace(wave.u);c.strokeStyle="#76edd1";c.lineWidth=2.8;c.stroke();
      c.closePath();c.fillStyle="rgba(89,223,196,.085)";c.fill();
      const px=x(wave.position/256),py=y(wave.u[wave.position]);
      c.beginPath();c.moveTo(px,t);c.lineTo(px,b);c.strokeStyle="rgba(255,171,104,.70)";c.lineWidth=1;
      c.setLineDash([3,4]);c.stroke();c.setLineDash([]);
      dot(px,py,5.3,"#ffa058","#102932");
      for(const v of [0,1])dot(x(v),y(0),4.2,"#dbe9e6","#102932");
    }else{
      c.lineWidth=2;c.strokeStyle="#c56024";c.beginPath();
      wave.samples.forEach(([time,v],i)=>c[i?"lineTo":"moveTo"](x((time+2-rightTime)/2),y(v)));
      const px=x((wave.seconds+2-rightTime)/2),py=y(wave.u[wave.position]);
      c.lineTo(px,py);c.stroke();dot(px,py,3.8,"#d66321");
    }
  }
  function draw(){
    graph("wave");graph("trace");
    $("clock").textContent=fmt(wave.seconds,3)+" s";
    $("disp").textContent=fmt(wave.u[wave.position]*1000);
    $("energy").textContent=fmt(wave.energy()/wave.energy0*100,1);
    $("pointOut").textContent=fmt(wave.position/256,3)+" m";
    $("pointInfo").textContent="距左端 "+$("pointOut").textContent;
  }
  const select=(list,current)=>document.querySelectorAll(list).forEach(btn=>btn.setAttribute("aria-pressed",String(btn===current)));
  $("toggle").onclick=()=>setRunning(!running);
  $("step").onclick=()=>{wave.step(128);draw()};
  $("reset").onclick=()=>{setRunning(false);initialize()};
  for(const el of [$("freq"),$("decay")])el.oninput=initialize;
  $("point").oninput=()=>{wave.sampleAt(+$("point").value);draw()};
  $("wave").onclick=e=>{
    const w=e.currentTarget.getBoundingClientRect();
    $("point").value=Math.max(1,Math.min(255,Math.round((e.clientX-w.left-31)/(w.width-44)*256)));
    $("point").oninput();
  };
  for(const el of document.querySelectorAll("[data-kind]")){
    el.onclick=()=>{shape=el.dataset.kind;select("[data-kind]",el);initialize()};
  }
  for(const el of document.querySelectorAll("[data-speed]")){
    el.onclick=()=>{rate=+el.dataset.speed;select("[data-speed]",el)};
  }
  $("export").onclick=()=>{
    const rows=["time_s,position_m,displacement_m"];
    wave.u.forEach((v,i)=>rows.push([wave.seconds,i/256,v].join(",")));
    const link=document.createElement("a");
    const url=URL.createObjectURL(new Blob([rows.join("\n")+"\n"],{type:"text/csv;charset=utf-8"}));
    link.href=url;link.download="fpp-wave-"+wave.steps+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  function advance(now){
    if(running&&!document.hidden){
      debt+=Math.min(.1,Math.max(0,(now-timestamp)/1000))*rate/wave.dt;
      const n=Math.floor(debt);
      debt-=n;
      wave.step(n);draw();
    }
    timestamp=now;requestAnimationFrame(advance);
  }
  document.addEventListener("visibilitychange",()=>{timestamp=performance.now()});
  window.addEventListener("resize",draw);
  $("toggle").disabled=false;$("export").disabled=false;
  setRunning(false);initialize();requestAnimationFrame(advance);
})().catch(e=>{
  document.getElementById("disabled").hidden=false;
  document.getElementById("disabled").textContent="WebAssembly 無法啟動。請使用支援 WebAssembly 的瀏覽器。";
  document.getElementById("engine").textContent="啟動失敗";
  console.error(e);
});
