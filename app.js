const bytes=Uint8Array.from(atob("__WASM__"),ch=>ch.charCodeAt(0));
const ref=__REF__, sizes=[100,200,400,800,1600];
const $=id=>document.getElementById(id);
const parameter=new URLSearchParams(location.search).get('lang');
let zh=parameter?parameter==='zh':navigator.language.toLowerCase().startsWith("zh");
let grid=400,rows=[],answer=-1;
const enValues=new Map([...document.querySelectorAll('[data-z]')].map(el=>[el,el.textContent]));
const t=(en,tw)=>zh?tw:en;
const exp=x=>x.toExponential(2).replace("e-","e−");
function translate(){
  document.body.dataset.lang=zh?"zh":"en";document.documentElement.lang=zh?"zh-Hant":"en";
  document.title=t("F++ Numerical Lab | Hydrogen 1s and Fortran benchmarks","F++ 數值實驗室｜計算氫原子能量與實測 Fortran 效能");
  for(const [el,eng] of enValues)el.textContent=zh?el.dataset.z:eng;
  $("lang").textContent=zh?"English":"繁中";
  $("scope").href="__ROOT__/docs/m1"+(zh?".zh-TW":"")+".md";
  $("sizes").setAttribute("aria-label",t("Interior grid points","內部網格點數"));
  $("graph").setAttribute("aria-label",t("Radial probability density from 0 to 8 bohr","0 至 8 bohr 的徑向機率密度"));
  const choice=document.querySelector('input[name="purpose"]:checked').value;
  const [tag,note,prompt]={
    measure:[t("Performance case","效能需求"),t("Include a minimal test and the expected output.","請附可公開的最小測例與預期結果。"),t("Steps to reproduce","重現步驟")],
    research:[t("Research","研究合作"),t("Describe the question and the results you can publish.","請簡述研究問題及能公開的成果範圍。"),t("Hypothesis and publishable evidence","待測假設及可公開的證據")],
    sponsor:[t("Sponsored benchmark","有經費的公開測試"),t("Describe one public test, the acceptance criteria and the hardware you can provide. Keep any funding terms private.","請描述一項公開測試、驗收條件和能提供的硬體。經費及交易細節請保留在私下。"),t("What can be published and what hardware is available","可公開的範圍與可用的測試硬體")]
  }[choice];
  $("purposeNote").textContent=note;
  const title="["+tag+"] "+t("Name of workload","工作名稱");
  const body=t("This is a PUBLIC report. Use synthetic inputs only. Please do not include credentials, weights, personal contact details, customer data or private source code.\n\nWorkload and existing language:\nInput size and repetition count:\nMachine and OS:\nCurrent time and memory, including measurement method:\nTarget and correctness criteria:\nOptional public reproducer:\n\nPlease respond in writing on GitHub.","這是公開討論。只能用合成資料。請勿附上金鑰、權重、私人聯絡方式、客戶資料或私有程式。\n\n運算內容和現用語言\n輸入規模和重複次數\n硬體與作業系統\n目前時間、記憶體與測量方式\n目標與正確性標準\n公開重現範例（選填）\n\n請在 GitHub 以文字回覆。");
  const draft=tag+"\n\n"+prompt+"\n\n"+body+"\n"+t("Omit all budget and payment details.","請勿張貼預算與付款資訊。");
  $("issue").href="https://github.com/bally65/FPlusPlus/issues/new?"+new URLSearchParams({title,body:draft});
  if(rows.length)render();
}
function draw(row){
 const x=r=>51+65*r,y=d=>233-320*d;
 const line=p=>p.map(([r,d],i)=>(i?"L":"M")+x(r).toFixed(3)+","+y(d).toFixed(3)).join(" ");
 const curve=[[0,0],...row.curve.filter(v=>v[0]<=8)];
 const analytic=Array.from({length:241},(_,i)=>{const r=i/30;return [r,4*r*r*Math.exp(-2*r)]});
 const path=line(curve);
 let scene='<defs><linearGradient id="field" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#2fb88e" stop-opacity=".28"/><stop offset="1" stop-color="#2fb88e" stop-opacity=".025"/></linearGradient></defs>';
 for(const d of [0,.2,.4,.6])scene+='<line x1="51" x2="571" y1="'+y(d)+'" y2="'+y(d)+'" stroke="#d9e2df"/><text x="40" y="'+(y(d)+5)+'" text-anchor="end">'+d.toFixed(1)+'</text>';
 for(const r of [0,1,2,3,4,5,6,7,8])scene+='<text x="'+x(r)+'" y="255" text-anchor="middle">'+r+'</text>';
 scene+='<text x="51" y="20">'+t("Radial density (bohr⁻¹)","徑向機率密度 (bohr⁻¹)")+'</text><text x="310" y="280" text-anchor="middle">'+t("Distance from nucleus (bohr)","離核距離 (bohr)")+'</text>';
 scene+='<path d="'+path+'L'+x(curve.at(-1)[0])+' 233 L51 233Z" fill="url(#field)"/><path d="'+path+'" stroke="#03765d" stroke-width="3" fill="none"/><path d="'+line(analytic)+'" stroke="#b44e10" stroke-width="2.4" stroke-dasharray="6 5" fill="none"/>';
 for(const [r,p] of curve)scene+='<circle cx="'+x(r)+'" cy="'+y(p)+'" r="'+(row.n<=200?3.5:row.n<=400?2.45:1.6)+'" fill="#087865" stroke="white" stroke-width=".8"/>';
 const [peak,pk]=curve.reduce((a,b)=>a[1]>b[1]?a:b);
 scene+='<circle cx="'+x(peak)+'" cy="'+y(pk)+'" r="5" fill="#09644e" stroke="white" stroke-width="1.8"/>';
 scene+='<path d="M'+(x(peak)+6)+' '+(y(pk)-1)+'l19 -15h43" fill="none" stroke="#087765"/><text x="'+(x(peak)+75)+'" y="'+(y(pk)-11)+'" style="fill:#055e50;font-weight:bold">'+peak.toFixed(3)+' bohr</text>';
 $("graph").innerHTML=scene;
 $("caption").textContent=t("Most likely radius on this grid is "+peak.toFixed(3)+" bohr. The peak of the exact curve is at 1 bohr. Area under the curve measures probability.","網格上最可能的離核距離是 "+peak.toFixed(3)+" bohr，解析曲線峰值在 1 bohr。區間內的機率由曲線下的面積決定。");
}
function render(){
 const row=rows.find(r=>r.n===grid);
 for(const b of $("sizes").children)b.setAttribute("aria-pressed",String(Number(b.textContent)===grid));
 $("energy").textContent=row.energy.toFixed(10).replace("-","−");
 $("status").textContent=t("Calculated locally with F++ / Wasm","本機即時計算　F++ / Wasm");
 $("h").textContent=t("Grid spacing ","格距 ")+row.h.toFixed(6)+" bohr";
 $("error").textContent=exp(row.err)+" Ha";$("gap").textContent=exp(row.gap)+" Ha";$("norm").textContent=row.prob.toFixed(10);
 draw(row);
 $("table").replaceChildren();
 for(const r of rows){
   const tr=document.createElement("tr");if(r.n===grid)tr.className="sel";
   for(const v of [r.n,r.h.toFixed(6),r.energy.toFixed(13),exp(r.err),exp(r.gap),r.order?r.order.toFixed(3):"—"]){
     const td=document.createElement("td");td.textContent=v;tr.append(td);
   }
   $("table").append(tr);
 }
 $("verified").textContent=t("All five energies match native F++ exactly. SciPy 1.18.1 is the independent reference for the same finite matrix.","五個能量值都與原生 F++ 逐位相同。SciPy 1.18.1 獨立求解同一個有限矩陣供對照。");
 const index=Math.min(sizes.indexOf(grid),sizes.length-2);
 const r=rows[index],r2=rows[index+1],ratio=(r2.err/r.err*100).toFixed(1);
 $("answer").textContent=answer<0?"":t((answer===1?"Correct. ":"Try one quarter. ")+r.n+" → "+r2.n+" points leaves "+ratio+"% of the original error. The measured order approaches two.",(answer===1?"答對了。":"試試四分之一。")+r.n+" → "+r2.n+" 個內點後，誤差剩 "+ratio+"%。這個方法的收斂階接近 2。");
}
function csv(){
 const contents=["interior_points,step_bohr,energy_Ha,grid_error_Ha,scipy_Ha,solver_gap_Ha,order,normalization,residual_Ha",...rows.map(r=>[r.n,r.h,r.energy,r.err,ref[r.n][1],r.gap,r.order??"",r.prob,r.residual].join(","))].join("\r\n")+"\r\n";
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([contents],{type:"text/csv;charset=utf-8"}));
 a.download="FPlusPlus-hydrogen-1s.csv";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
document.querySelectorAll('input[name="purpose"]').forEach(input=>input.addEventListener("change",translate));
$("lang").onclick=()=>{zh=!zh;translate()};
if(location.protocol==="file:")$("offline").hidden=true;
translate();
Promise.resolve().then(()=>WebAssembly.instantiate(bytes,{})).then(wasm=>{
 const lab=makeLab(wasm);
 const results=sizes.map(n=>lab.solve(n));
 for(const [i,r] of results.entries()){
   r.gap=Math.abs(r.energy-ref[r.n][1]);
   if(!Object.is(r.energy,ref[r.n][0])||r.gap>2e-12)throw new Error("reference mismatch");
   if(i>0)r.order=Math.log(results[i-1].err/r.err)/Math.log(results[i-1].h/r.h);
 }
 rows=results;
 for(const button of $("sizes").children)button.onclick=()=>{grid=Number(button.textContent);render()};
 [...$("quiz").children].forEach((button,i)=>button.onclick=()=>{answer=i;[...$("quiz").children].forEach((q,j)=>q.setAttribute("aria-pressed",String(i===j)));render()});
 $("csv").onclick=csv;render();
}).catch(()=>{
 $("problem").hidden=false;$("problem").textContent="Calculation or cross-check failed. Use a WebAssembly-enabled browser. ／ 計算或核對失敗，請使用支援 WebAssembly 的瀏覽器。";
 $("csv").disabled=true;$("energy").textContent="—";$("verified").textContent="";
});
