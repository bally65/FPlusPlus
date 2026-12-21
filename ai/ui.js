// UI and scheduling. Every graph point comes from Lab.record().
const $ = id => document.getElementById(id);
const {TRAIN,TEST,Lab,defaults,choices,MAX_EPOCHS,MAX_LESSONS} = DigitLab;
const locale = new URLSearchParams(location.search).get('lang');
let zh = locale === 'zh' || (locale !== 'en' && /^zh/i.test(navigator.language));
const t = (en,tw) => zh ? tw : en;
const pct = (p,n=1) => (p*100).toFixed(n)+'%';
const probability = p => p>0 && p<.001 ? '<0.1%' : p<1 && p>.999 ? '>99.9%' : pct(p);
const signed = v => (v>0?'+':'') + v.toFixed(3);
const fmt = n => n.toLocaleString('en-US');
const nodes = [], bars = [];
let data, lab, current=1, neuron=0, pixel=28, predictions=null;
let sample=7, input=null, paths=[], pointer=null, lessonResult=null;
let running=false, target=0, frame=0, lastDraw=0, importing=false;
let evaluation=-1, drawing=false, noticeKey=null, unavailable=false;
const names = ['SGD','AdamW'];
const EN = new WeakMap();
function translate() {
  document.documentElement.lang = zh?'zh-Hant':'en';
  document.title = t('Digit Training Lab · F++','手寫數字訓練實驗室 · F++');
  for (const el of document.querySelectorAll('[data-zh]')) {
    if(!EN.has(el)) EN.set(el,el.textContent);
    el.textContent=zh?el.dataset.zh:EN.get(el);
  }
  for (const el of document.querySelectorAll('[data-label]')) {
    if(!EN.has(el)) EN.set(el,el.getAttribute('aria-label'));
    el.setAttribute('aria-label',zh?el.dataset.label:EN.get(el));
  }
  $('lang').textContent=t('繁中','English');
  $('lang').lang=t('zh-Hant','en');
  const query='?lang='+t('en','zh');
  $('waves').href='https://bally65.github.io/FPlusPlus/waves/'+query;
  $('atom').href='https://bally65.github.io/FPlusPlus/'+query;
  if(noticeKey) notice(...noticeKey);
}
function notice(en,tw,error=false) {
  noticeKey=en?[en,tw,error]:null;
  $('notice').hidden=!en;
  $('notice').classList.toggle('error',error);
  $('notice').textContent=t(en,tw);
}
function showFailure() {
  $('fatal').hidden=false;
  $('fatal').textContent=t('Could not run the model. Open a fresh copy in a browser with JavaScript and WebAssembly enabled.',
    '模型無法執行。請用支援 JavaScript 和 WebAssembly 的瀏覽器開啟完整網頁。');
}
function fatal(e) {
  unavailable=true;
  stop();
  showFailure();
  for (const btn of document.querySelectorAll('main button, main select')) btn.disabled=true;
  $('lang').onclick=()=>{zh=!zh;translate();showFailure()};
  console.error('Lab error', e.name);
}
function option(el,value,label) {
  const o=document.createElement('option');
  o.value=String(value);o.textContent=label;
  el.append(o);
}
function initControls() {
  for (let k=0;k<10;++k) {
    const bar=document.createElement('div');
    bar.className='bar';
    bar.setAttribute('role','listitem');
    const label=document.createElement('span'),fill=document.createElement('em');
    label.textContent=k;
    const track=document.createElement('i'),text=document.createElement('span');
    track.append(fill); bar.append(label,track,text); $('bars').append(bar);
    bars.push({bar,fill,text});
    option($('label'),k,k);
  }
  for (const key of ['width','batch']) {
    const parent=$(key==='width'?'width':'batchSize');
    for (const value of choices[key]) {
      const btn=document.createElement('button');
      btn.textContent=value;
      btn.onclick=()=>configure(key,value);
      parent.append(btn);
    }
  }
  ['sgd','adamw'].forEach((key,i)=>{
    const el=$('rate'+i);
    choices[key].forEach(k=>option(el,k,k));
    el.onchange=()=>configure(key,Number(el.value));
    $('show'+i).onclick=()=>{current=i; renderPrediction();};
  });
}
function configure(key,value) {
  if(running||importing||lab.steps||lab.settings[key]===value) return;
  replace(new Lab(data,{...lab.settings,[key]:value}),false);
}
function syncConfig() {
  const cfg=lab.settings;
  $('architecture').textContent='64 → '+cfg.width+' → 10';
  $('params').textContent=fmt(75*cfg.width+10)+t(' params',' 個參數');
  for (const id of ['width','batchSize']) {
    for(const b of $(id).children) {
      b.setAttribute('aria-pressed',Number(b.textContent)===cfg[id==='width'?'width':'batch']);
    }
  }
  $('rate0').value=cfg.sgd;
  $('rate1').value=cfg.adamw;
  if($('unit').children.length!==cfg.width) {
    $('unit').replaceChildren();
    for(let i=0;i<cfg.width;i++) option($('unit'),i,'#'+(i+1));
  }
  $('unit').value=neuron;
}
function progress() {
  const atLimit=lab.epoch>=MAX_EPOCHS, busy=running||importing;
  const resume=target>lab.epoch;
  const more=Math.min(10,MAX_EPOCHS-lab.epoch);
  $('start').classList.toggle('running',running);
  $('startLabel').textContent=running?t('Pause','暫停'):atLimit?t('Limit reached','已達上限'):
    resume?t('Resume','繼續'):lab.epoch?t('+'+more+' epochs','再訓練 '+more+' 輪'):t('Train 10 epochs','訓練 10 輪');
  $('step').textContent=lab.batch?t('Finish epoch','完成這輪'):t('+1 epoch','＋1 輪');
  $('start').disabled=atLimit||importing;
  $('step').disabled=atLimit||busy;
  $('reset').disabled=busy||!lab.steps;
  $('load').disabled=busy;
  $('save').disabled=busy;
  $('csv').disabled=importing;
  $('epoch').textContent=t('Epoch '+lab.epoch,'第 '+lab.epoch+' 輪')+(resume?' / '+target:'');
  $('batch').textContent=(lab.batch||running)?t('Batch ','批次 ')+lab.batch+'/'+lab.batches:fmt(lab.steps)+t(' updates',' 次更新');
  $('meter').max=resume?target:Math.max(lab.epoch+(lab.batch?1:0),1);
  $('meter').value=lab.epoch+lab.batch/lab.batches;
  $('state').textContent=importing?t('Loading','載入中'):running?t('Training','訓練中'):
    !lab.steps?t('Untrained','尚未訓練'):resume||lab.batch?t('Paused','已暫停'):t('Trained','已訓練');
  $('state').classList.toggle('trained',!!lab.steps);
  for(const e of document.querySelectorAll('.config button,.config select')) e.disabled=busy||!!lab.steps;
  $('configHint').textContent=lab.steps||busy?
    t('Both models see the same batches. Save and reset to change settings.','兩個模型使用相同批次。匯出進度再重設，就能更改設定。'):
    t('Same starting weights and batches. Each model has its own learning rate.','兩個模型的起始權重與樣本順序相同，學習率可分開設定。');
  updateLesson();
}
function updateLesson() {
  $('personal').hidden=sample!==null||!input;
  const done=lab.lessons>=MAX_LESSONS;
  $('teach').disabled=done||running||importing||drawing||!input||sample!==null||$('label').value==='';
  let msg=running?t('Pause to teach your digit.','請先暫停，再教模型認這個字。'):
    t('Teaching updates both models. Your strokes stay on your device.','選答案再教學，兩個模型都會更新。筆跡留在本機。');
  if(lessonResult&&!running) {
    const {label,from,to}=lessonResult;
    msg=t('Probability of ','數字 ')+label+t(' after one update',' 更新前後的機率')+
      ' · '+from.map((p,i)=>names[i]+' '+probability(p)+' → '+probability(to[i])).join(' · ');
  }
  if(done) msg+=' '+t('100-lesson limit reached.','已達 100 次教學上限。');
  if($('lesson').textContent!==msg) $('lesson').textContent=msg;
}
function sampleInput(index) {
  sample=index%TEST;
  input=data.x.slice((TRAIN+sample)*64,(TRAIN+sample+1)*64);
  paths=[]; lessonResult=null; $('label').value='';
  paintBoard(); renderPrediction(); updateLesson();
}
function erase() {
  if(drawing) return;
  input=null; sample=null; paths=[]; lessonResult=null;
  $('label').value='';
  paintBoard(); renderPrediction(); updateLesson();
}
function teach() {
  if($('teach').disabled) return;
  const label=Number($('label').value);
  const from=lab.predict(input).map(p=>p.probs[label]);
  lab.teach(input,label);
  lessonResult={label,from,to:lab.predict(input).map(p=>p.probs[label])};
  notice('','');renderAll();
}
function chooseNeuron(i) {
  neuron=(i+lab.settings.width)%lab.settings.width;
  $('unit').value=neuron;
  renderPrediction();
}
function chooseStrongest() {
  neuron=0;
  if(input) {
    const scores=lab.predict(input)[current].hidden;
    neuron=scores.indexOf(Math.max(...scores));
  }
}
function replace(newLab,resetInput=true) {
  stop(); target=0; lab=newLab; evaluation=-1; lessonResult=null;
  if(resetInput) {
    sample=7; input=data.x.slice((TRAIN+7)*64,(TRAIN+8)*64);
    paths=[]; $('label').value='';
  }
  chooseStrongest(); syncConfig(); renderAll();
}

// Record vectors locally, then count the covered pixels on a 32×32 raster.
// Per 4×4 block this gives the same 0..16 scale as the UCI inputs.
function normalize(strokes) {
  let minX=320,minY=320,maxX=0,maxY=0;
  for(const path of strokes) for(const {x,y} of path) {
    minX=Math.min(x,minX);minY=Math.min(y,minY);
    maxX=Math.max(x,maxX);maxY=Math.max(y,maxY);
  }
  const width=maxX-minX, height=maxY-minY;
  const scale=Math.min(22/Math.max(width,1),27/Math.max(height,1),0.65);
  // Match stroke width to the TRAINING set's median ink count (314/1024).
  // Limit horizontal spread for wide glyphs and keep very short marks local.
  let arc=0, sx=0, sx2=0;
  for (const path of strokes) for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i], length=Math.hypot(b.x-a.x,b.y-a.y);
    arc+=length; sx+=length*(a.x+b.x)/2;
    sx2+=length*(a.x*a.x+a.x*b.x+b.x*b.x)/3;
  }
  const cx=(minX+maxX)/2;
  const spread=arc?Math.sqrt(Math.max(0,sx2/arc-(sx/arc)**2)):0;
  const scaleX=Math.min(scale, 5/Math.max(1,spread));
  const r=5.2;
  const raster=new Float64Array(1024).fill(100);
  const mapped=p=>({x:16+scaleX*(p.x-cx),y:16+scale*(p.y-(minY+maxY)/2)});
  for (const path of strokes) {
    let a=mapped(path[0]);
    for(const point of path) {
      const b=mapped(point), dx=b.x-a.x, dy=b.y-a.y;
      const x0=Math.max(0,Math.floor(Math.min(a.x,b.x)-r));
      const x1=Math.min(32,Math.ceil(Math.max(a.x,b.x)+r));
      const y0=Math.max(0,Math.floor(Math.min(a.y,b.y)-r));
      const y1=Math.min(32,Math.ceil(Math.max(a.y,b.y)+r));
      for(let y=y0;y<y1;y++) for(let x=x0;x<x1;x++){
        const u=x+.5-a.x,v=y+.5-a.y;
        const k=Math.max(0,Math.min(1,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
        const dist=(u-k*dx)**2+(v-k*dy)**2;
        if(dist<raster[y*32+x]) raster[y*32+x]=dist;
      }
      a=b;
    }
  }
  const threshold=Math.max(1.6**2,Math.min(r*r,raster.slice().sort()[313]));
  const values=new Float64Array(64);
  for(let i=0;i<1024;i++) if(raster[i]<=threshold) values[(i>>7)*8+(i%32>>2)] += 1/16;
  return values;
}
function point(e,canvas) {
  const r=canvas.getBoundingClientRect();
  const clip=v=>Math.max(0,Math.min(1,v));
  return {x:clip((e.clientX-r.left)/r.width),y:clip((e.clientY-r.top)/r.height)};
}
function addInk(e) {
  const p=point(e,$('ink')), path=paths[paths.length-1];
  p.x*=320;p.y*=320;
  const a=path[path.length-1];
  if(!a || (a.x-p.x)**2+(a.y-p.y)**2>=1) path.push(p);
}
function updateInk() {
  input=normalize(paths);
  paintBoard();renderPrediction();
}
function bindDrawing() {
  const ink=$('ink');
  ink.onpointerdown=e=>{
    if(pointer!==null||e.button!==0||!e.isPrimary||unavailable) return;
    e.preventDefault();
    pointer=e.pointerId;drawing=true;ink.setPointerCapture(pointer);
    if(sample!==null||paths.length>=40) {paths=[];$('label').value=''}
    sample=null;paths.push([]);lessonResult=null;
    addInk(e); updateInk(); updateLesson();
  };
  ink.onpointermove=e=>{
    if(e.pointerId!==pointer||paths[paths.length-1].length>=2000) return;
    for(const p of e.getCoalescedEvents?.()||[]) addInk(p);
    addInk(e);
    updateInk();
  };
  const finish=e=>{
    if(e.pointerId!==pointer) return;
    if(e.type==='pointerup') addInk(e);
    pointer=null;drawing=false;
    updateInk();updateLesson();
  };
  ink.onpointerup=ink.onpointercancel=ink.onlostpointercapture=finish;
}
function grid(canvas,values,scale=1,border=2) {
  const c=canvas.getContext('2d'), cell=canvas.width/8;
  c.fillStyle='#0b242d';c.fillRect(0,0,canvas.width,canvas.height);
  for(let i=0;i<64;i++){
    const v=values?.[i]||0, s=Math.min(1,Math.abs(v)/scale);
    const color=v>=0?[125,247,216]:[255,162,90];
    const rgb=[26,56,65].map((x,j)=>Math.round(x+(color[j]-x)*s));
    c.fillStyle='rgb('+rgb.join(',')+')';
    c.fillRect((i%8)*cell+border,(i>>3)*cell+border,cell-2*border,cell-2*border);
  }
}
function paintBoard() {
  const ink=$('ink');
  $('prompt').hidden=!!input;
  grid(ink,sample===null?null:input,1,1.5);
  if(sample!==null) return;
  const c=ink.getContext('2d');
  c.strokeStyle='#87f4d6';c.lineWidth=30;c.lineCap=c.lineJoin='round';
  for(const path of paths){
    c.beginPath();
    c.moveTo(path[0].x,path[0].y);
    if(path.length===1) c.lineTo(path[0].x+.05,path[0].y);
    for(const p of path) c.lineTo(p.x,p.y);
    c.stroke();
  }
}
function renderPrediction() {
  predictions=input?lab.predict(input):null;
  const pred=predictions?.[current],m=lab.models[current];
  $('kind').textContent=sample!==null?t('Test digit','測試樣本'):t('Your digit','你的手寫');
  $('truth').textContent=sample!==null?t('Label ','答案 ')+data.y[TRAIN+sample]:'8 × 8';
  $('show0').setAttribute('aria-pressed',current===0);
  $('show1').setAttribute('aria-pressed',current===1);
  document.querySelector('.dark').classList.toggle('is-sgd',current===0);
  $('best').textContent=pred?pred.digit:'—';
  $('confidence').textContent=pred?(sample===null?t('Top score ','最高機率 ')+probability(pred.probs[pred.digit]):
    (pred.digit===data.y[TRAIN+sample]?t('Correct','答對了'):t('Missed','猜錯了'))+' · '+probability(pred.probs[pred.digit])):t('Waiting for input','等待輸入');
  $('active').textContent=pred?(pred.hidden.filter(v=>v>0).length+'/'+m.h+t(' on',' 亮起')):'—';
  $('inspect').textContent=t('Neuron #','第 ')+(neuron+1)+t(' ↓',' 顆 ↓');
  for(let i=0;i<10;i++) {
    const {bar,fill,text}=bars[i];
    const v=pred?pred.probs[i]:0;
    bar.classList.toggle('winner',pred?.digit===i);
    text.textContent=pred?probability(v):'—';
    bar.setAttribute('aria-label',i+' '+text.textContent);
    fill.style.width=(v*100)+'%';
  }
  renderNeuron(m,pred);
}
function renderNeuron(m,pred) {
  const w=m.w.subarray(neuron*64,neuron*64+64), contributions=new Float64Array(64);
  const rows=new Float64Array(8),classes=new Float64Array(10);
  let sum=0;
  if(pred) {
    for(let j=0;j<64;j++) {
      const v=w[j]*input[j];
      contributions[j]=v;rows[j>>3]+=v;sum+=v;
    }
    for(let k=0;k<10;k++) classes[k]=pred.hidden[neuron]*m.w[64*(m.h+k)+neuron];
  }
  grid($('pixels'),input,1,1);
  grid($('weightsMap'),w,.6,1);
  grid($('effect'),contributions,.6,1);
  $('weightModel').textContent=names[current];
  $('sum').textContent=pred?signed(sum):'—';
  $('bias').textContent=signed(m.w[m.b1+neuron]);
  $('activation').textContent=pred?pred.hidden[neuron].toFixed(3):'—';
  $('pixelValue').textContent=t('Cell ','第 ')+(1+(pixel>>3))+', '+(pixel%8+1)+t('  ·  ',' 格  ·  ')+
    (pred?input[pixel].toFixed(3)+' × '+signed(w[pixel])+' = '+signed(contributions[pixel]):'w = '+signed(w[pixel]));
  network(rows,classes,pred);
}

function network(rows,classes,pred) {
  const canvas=$('network'), ratio=Math.min(devicePixelRatio||1,3);
  const {width:w,height:h}=canvas.getBoundingClientRect();
  if(!w||!h)return;
  if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)) {
    canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
  }
  const c=canvas.getContext('2d');
  c.setTransform(ratio,0,0,ratio,0,0);c.clearRect(0,0,w,h);
  const count=lab.settings.width, wide=h<=120;
  const cols=wide?({8:4,16:8,32:8,64:16}[count]):({8:2,16:4,32:4,64:8}[count]);
  const bands=count/cols, dy=Math.min(h/bands,38);
  const dx=Math.min(w*(wide?.63:.52)/cols,42);
  const radius=Math.max(3.1,Math.min(dx,dy)*.29);
  nodes.length=0;
  for(let j=0;j<count;j++) nodes.push({
    x:w/2+((j%cols)-(cols-1)/2)*dx,
    y:h/2+(Math.floor(j/cols)-(bands-1)/2)*dy
  });
  const selected=nodes[neuron];
  const circle=(x,y,r,fill,stroke,thick=1)=>{
    c.beginPath();c.arc(x,y,r,0,2*Math.PI);c.fillStyle=fill;c.fill();
    if(stroke) {c.strokeStyle=stroke;c.lineWidth=thick;c.stroke();}
  };
  function fan(values,end) {
    const normal=Math.max(.25,...values.map(Math.abs));
    values.forEach((value,i)=>{
      const x=end?w-4:4,y=h*(i+.5)/values.length;
      const shade=value===0?'#476671':value>0?'#79efd0':'#ffad73';
      const mag=Math.abs(value)/normal;
      c.beginPath();c.moveTo(x,y);
      const mid=x+(selected.x-x)*.54;
      c.bezierCurveTo(mid,y,mid,selected.y,selected.x,selected.y);
      c.strokeStyle=shade;c.globalAlpha=.39+.56*mag;c.lineWidth=1+1.45*mag;c.stroke();c.globalAlpha=1;
      circle(x,y,2+mag,shade);
    });
  }
  fan(rows,false);fan(classes,true);
  for(let j=0;j<count;j++){
    const {x,y}=nodes[j], v=pred?.hidden[j]||0;
    const intensity=v>0?.26+.74*(1-Math.exp(-v)):0;
    const rgb=[27,62,72].map((v,i)=>Math.round(v+([136,251,215][i]-v)*intensity));
    circle(x,y,radius,'rgb('+rgb.join(',')+')',v>0?'#84e0ca':'#56757e');
    if(j===neuron) circle(x,y,radius+3,'transparent','#fff',1.65);
  }
  canvas.setAttribute('aria-label',t('Hidden layer. ','隱藏層。')+$('active').textContent+
    t('. Selected neuron ', '。選取第 ')+(neuron+1)+t('. Output ',' 顆。激活值 ')+$('activation').textContent);
}
function selectFromGraph(e) {
  const canvas=$('network'), p=point(e,canvas);
  const x=p.x*canvas.clientWidth,y=p.y*canvas.clientHeight;
  let index=neuron,nearest=24**2;
  for(let i=0;i<nodes.length;i++) {
    const d=(x-nodes[i].x)**2+(y-nodes[i].y)**2;
    if(d<nearest){index=i;nearest=d}
  }
  chooseNeuron(index);
}
function chart(svg,loss) {
  const w=Math.round(svg.getBoundingClientRect().width), h=svg.clientHeight;
  if(!w||!h)return;
  const history=lab.history;
  const values=[0,1].map(k=>history.map(p=>loss?p.scores[k].loss:p.scores[k].correct/TEST));
  const top=loss?Math.max(3,Math.ceil(Math.max(...values[0],...values[1]))):1;
  const left=loss?32:42,right=w-13, floor=h-26, ceil=10;
  const maxX=Math.max(10,Math.ceil((history.length-1)/10)*10);
  const x=i=>left+i*(right-left)/maxX, y=v=>floor-v/top*(floor-ceil);
  const parts=[];
  const text=(x,y,anchor,word,cls='')=>parts.push(`<text x="${x}" y="${y}" text-anchor="${anchor}" class="${cls}">${word}</text>`);
  const intervals=loss?3:4;
  for(let j=0;j<=intervals;j++){
    const v=top*j/intervals, yy=y(v);
    parts.push(`<path d="M${left} ${yy}H${right}" stroke="#dce6e2" fill="none"/>`);
    text(left-8,yy+4,'end',loss?(Number.isInteger(v)?v:v.toFixed(1)):pct(v,0));
  }
  const stepX=maxX/(w<340?2:5);
  for(let i=0;i<=maxX;i+=stepX) text(x(i),h-6,'middle',i);
  if(history.length===1) text((right+left)/2,y(top*.5)-9,'middle',t('Train to trace both models','開始訓練就會畫出兩條曲線'),'wait');
  for(let k=0;k<2;k++) {
    const color=k?'#ac480e':'#07705c';
    const path=values[k].map((v,i)=>(i?'L':'M')+x(i).toFixed(2)+' '+y(v).toFixed(2)).join('');
    parts.push(`<path d="${path}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round" ${k?'stroke-dasharray="7 4"':''}/>`);
    const end=history.length-1;
    for(let i=0;i<=end;i++) {
      if(i&&i!==end&&end>20) continue;
      const r=i===0||i===end?(k?3:4.7):2;
      parts.push(`<circle cx="${x(i)}" cy="${y(values[k][i])}" r="${r}" fill="${color}" stroke="white" stroke-width=".9"><title>${i} · ${names[k]} ${loss?values[k][i].toFixed(4):pct(values[k][i],2)}</title></circle>`);
    }
  }
  svg.setAttribute('viewBox','0 0 '+w+' '+h);
  svg.innerHTML=parts.join('');
}
function renderHistory() {
  const {scores,epoch,batch,lessons}=lab.latest;
  $('quick').hidden=lab.history.length<=1;
  $('quickTitle').textContent=t('Test · '+epoch,'測試 · 第 '+epoch+' 輪');
  scores.forEach((item,i)=>{
    $('quick'+i).textContent=names[i]+' '+pct(item.correct/TEST,2);
    $('acc'+i).textContent=pct(item.correct/TEST,2);
    $('loss'+i).textContent=item.loss.toFixed(4);
    for(const id of ['acc','loss']) $(id+i).setAttribute('aria-label',names[i]+' '+$(id+i).textContent);
  });
  chart($('accuracy'),false);chart($('loss'),true);
  $('evalNote').textContent=(lessons?
    t('X = evaluation · ','橫軸為評量次數 · ')+lessons+t(' personal lessons · ',' 次手寫教學 · '):
    t('X = epoch · ','橫軸為訓練輪次 · '))+t('3,823 train / 1,797 test · Last scored at epoch ','訓練 3,823 筆，測試 1,797 筆 · 最近評量在第 ')+epoch+t('',' 輪')+
    (batch?t(', batch ','，第 ')+batch+t('',' 批'):'');
  $('rows').replaceChildren();
  for(const p of lab.history) {
    const tr=document.createElement('tr');
    for(const value of [p.epoch,p.batch,p.lessons,...p.scores.map(s=>s.correct),
      ...p.scores.map(s=>s.loss.toFixed(6))]){
      const td=document.createElement('td');td.textContent=value;tr.append(td);
    }
    $('rows').append(tr);
  }
  evaluation=lab.history.length;
}
function renderAll() {
  progress();paintBoard();renderPrediction();renderHistory();
}

// Deliberately pace training so the evolution is visible and input stays responsive.
function stop() {
  running=false;
  cancelAnimationFrame(frame);frame=0;
}
function tick(now) {
  if(!running)return;
  try {
    const end=performance.now()+7, quota=Math.max(1,Math.ceil(lab.batches/28));
    let measured=false;
    for(let n=0;n<quota;n++){
      measured=lab.next();
      if(measured||performance.now()>=end) break;
    }
    if(lab.epoch>=target) {
      stop(); target=0;
      $('status').textContent=t('Training complete. Epoch ','訓練完成。輪次 ')+lab.epoch+' · '+
        lab.latest.scores.map((s,i)=>names[i]+' '+pct(s.correct/TEST,2)).join(' · ');
    }
    if(!running||measured||now-lastDraw>=70) {
      progress();renderPrediction();
      if(evaluation!==lab.history.length) renderHistory();
      lastDraw=now;
    }
    if(running)frame=requestAnimationFrame(tick);
  } catch(e) {fatal(e)}
}
function pause() {
  if(!running)return;
  stop();progress();renderPrediction();
  $('status').textContent=t('Paused after ','已暫停，已更新 ')+lab.steps+t(' updates.',' 次。');
}
function run(step=false) {
  if(running){pause();return}
  if(importing||unavailable||lab.epoch>=MAX_EPOCHS) return;
  notice('',''); lessonResult=null;
  if(step||target<=lab.epoch) target=Math.min(MAX_EPOCHS,lab.epoch+(step?1:10));
  running=true;progress();
  frame=requestAnimationFrame(tick);
}
function download(text,name,type) {
  const link=document.createElement('a');
  const url=URL.createObjectURL(new Blob([text],{type}));
  link.download=name;link.href=url;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function exportCsv() {
  const lines=['epoch,batch,personal_lessons,total_updates,test_size,sgd_correct,adamw_correct,sgd_accuracy,adamw_accuracy,sgd_cross_entropy,adamw_cross_entropy,hidden,batch_size,sgd_lr,adamw_lr,seed'];
  const cfg=lab.settings;
  for(const p of lab.history){
    const [s,a]=p.scores;
    lines.push([p.epoch,p.batch,p.lessons,p.epoch*lab.batches+p.batch+p.lessons,TEST,
      s.correct,a.correct,s.correct/TEST,a.correct/TEST,s.loss,a.loss,cfg.width,cfg.batch,cfg.sgd,cfg.adamw,DigitLab.SEED].join(','));
  }
  download(lines.join('\r\n')+'\r\n','FPlusPlus-metrics-'+lab.steps+'.csv','text/csv;charset=utf-8');
}
async function digest(snapshot) {
  const content=new TextEncoder().encode(JSON.stringify(snapshot));
  const hash=await crypto.subtle.digest('SHA-256',content);
  return Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
}
async function save() {
  if(running||importing)return;
  const state={...lab.snapshot(),target,current,neuron},steps=lab.steps;
  try {
    const sha256=await digest(state);
    download(JSON.stringify({...state,sha256})+'\n','FPlusPlus-digits-'+steps+'.json','application/json');
    notice('Keep this checkpoint private. Load it here to resume both models.','請自行保管這份進度檔，載入後可以接著訓練兩個模型。');
  } catch {
    notice('Save unavailable. Use the HTTPS page or open the offline file directly.','無法匯出。請使用 HTTPS 網頁或直接開啟離線檔案。',true);
  }
}
async function load(file) {
  if(!file||running||importing)return;
  importing=true;progress();
  try {
    if(file.size>1500000) throw Error('size');
    const {sha256,...state}=JSON.parse(await file.text());
    if(typeof sha256!=='string'||sha256!==await digest(state))throw Error('checksum');
    const candidate=Lab.from(data,state);
    if(!Number.isInteger(state.target) || state.target<0 || state.target>MAX_EPOCHS ||
      (state.target!==0 && state.target<=candidate.epoch)) throw Error('target');
    if(![0,1].includes(state.current) || !Number.isInteger(state.neuron) ||
      state.neuron<0 || state.neuron>=candidate.settings.width) throw Error('view');
    if(lab.steps&&!confirm(t('Replace both models? Unsaved progress will be lost.','要載入這份進度並取代兩個模型嗎？尚未匯出的進度會遺失。'))) return;
    replace(candidate);
    current=state.current;
    chooseNeuron(state.neuron);
    target=state.target || (candidate.batch?candidate.epoch+1:0);
    notice('Both models loaded. Check the epoch and batch to continue.','兩個模型已載入，可從上次的輪次與批次繼續。');
  } catch {
    notice('Could not load this checkpoint. Choose an intact Digit Lab JSON file. Your run is unchanged.','無法載入。請選擇本實驗室匯出的完整 JSON 檔。原來的進度已保留。',true);
  } finally {
    importing=false;progress();
  }
}
function bind() {
  $('start').onclick=()=>run();
  $('step').onclick=()=>run(true);
  $('reset').onclick=()=>{
    if(!running&&!importing&&confirm(t('Return both models to their initial weights? Save the run first if you want to keep it.',
      '將兩個模型還原到初始權重？如果要保留目前進度，請先取消並匯出。'))) {
      replace(new Lab(data,lab.settings));notice('','');
    }
  };
  $('sample').onclick=()=>{if(!drawing)sampleInput(sample===null?7:sample+1)};
  $('clear').onclick=erase;
  $('label').onchange=()=>{lessonResult=null;updateLesson()};
  $('teach').onclick=teach;
  $('next').onclick=()=>chooseNeuron(neuron+1);
  $('prev').onclick=()=>chooseNeuron(neuron-1);
  $('network').onclick=selectFromGraph;
  $('unit').onchange=()=>chooseNeuron(Number($('unit').value));
  for(const id of ['pixels','weightsMap','effect']){
    const canvas=$(id);
    const inspect=e=>{
      const p=point(e,canvas), i=Math.min(7,p.x*8|0)+8*Math.min(7,p.y*8|0);
      if(pixel!==i) {pixel=i;renderNeuron(lab.models[current],predictions?.[current])}
    };
    canvas.onpointermove=inspect;canvas.onclick=inspect;
  }
  $('lang').onclick=()=>{
    zh=!zh; translate(); syncConfig(); renderAll();
    try {
      const url=new URL(location.href);
      url.searchParams.set('lang',t('en','zh'));
      history.replaceState(null,'',url);
    } catch { /* Local files can forbid rewriting the URL. */ }
  };
  $('save').onclick=save;
  $('csv').onclick=exportCsv;
  $('load').onclick=()=>{$('file').value='';$('file').click()};
  $('file').onchange=()=>load($('file').files[0]);
  if(location.protocol==='file:')$('offline').hidden=true;
  bindDrawing();
  let resized=0;
  window.addEventListener('resize',()=>{
    cancelAnimationFrame(resized);
    resized=requestAnimationFrame(()=>{if(!unavailable){renderPrediction();renderHistory()}});
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden) pause()});
}
translate();
try {
  data=DigitLab.prepare(packed);
  initControls();
  replace(new Lab(data));
  bind();
} catch(e) {fatal(e)}
