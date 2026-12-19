"use strict";
const D = window.EXPERIMENT;
const $ = id => document.getElementById(id);
const real=$("real").getContext("2d"), sim=$("sim").getContext("2d");
const score=D.scores.rigid[5], last=D.times.length-1, start=120;
let zh=false, frame=start, revealed=false, playing=false, alt=null, anim, origin=0, elapsed=0;
const t=(en,cn)=>zh ? cn : en;
const icon=name=>'<svg aria-hidden="true"><use href="#ico-'+name+'"/></svg>';
const label=(id,en,cn)=>{
  $(id).setAttribute("aria-label",t(en,cn));
  $(id).title=t(en,cn);
};

// A sprite cell corresponds to one decoded, scored presentation timestamp.
const cache=new Map();
function sheet(number) {
  if(!cache.has(number)) {
    const img=new Image();
    img.onload=()=>{
      if(Math.floor(frame/12)===number) drawReal();
      if(number===0 && !$("annotation").hidden) paintClicks();
    };
    img.onerror=()=>{
      if(Math.floor(frame/12)===number) $("loadError").hidden=false;
    };
    img.src="./frames/"+number+".webp";
    cache.set(number,img);
    if(cache.size>10) cache.delete(cache.keys().next().value);
  }
  return cache.get(number);
}
function paintPhoto(ctx,index) {
  const img=sheet(Math.floor(index/12));
  if(!(img.complete&&img.naturalWidth)) return false;
  ctx.drawImage(img,(index%4)*960,Math.floor(index%12/4)*540,960,540,0,0,1280,720);
  return true;
}
function path(ctx,points,color,width,dash=[]) {
  ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=width;
  ctx.setLineDash(dash);ctx.lineCap="round";ctx.lineJoin="round";
  points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
  ctx.stroke();ctx.setLineDash([]);
}
function dot(ctx,[x,y],radius,fill,stroke=null,width=2) {
  ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);
  if(fill){ctx.fillStyle=fill;ctx.fill();}
  if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();}
}

const grid=document.createElement("canvas");
grid.width=1280;grid.height=720;
function gridPaper() {
  const ctx=grid.getContext("2d");
  const g=ctx.createRadialGradient(620,400,8,620,400,745);
  g.addColorStop(0,"#282d2e");g.addColorStop(1,"#171b1d");
  ctx.fillStyle=g;ctx.fillRect(0,0,1280,720);
  for(let i=-13;i<=13;i++) {
    const color=i%4===0?"#c2cdd22b":"#c2cdd216";
    path(ctx,[[610+i*52,0],[610+i*52,720]],color,1.4);
    path(ctx,[[0,98+i*52],[1280,98+i*52]],color,1.4);
  }
  for(let x=194;x<1280;x+=208) for(let y=98;y<720;y+=208) {
    path(ctx,[[x-5,y],[x+5,y]],"#c2cdd257",1.5);
    path(ctx,[[x,y-5],[x,y+5]],"#c2cdd257",1.5);
  }
}
function drawReal() {
  const hidden=frame>=D.cut && !revealed;
  $("cover").hidden=!hidden;
  $("loadError").hidden=true;
  if(hidden){real.clearRect(0,0,1280,720);return;}
  if(!paintPhoto(real,frame)) {
    real.clearRect(0,0,1280,720);
    if(sheet(Math.floor(frame/12)).complete) $("loadError").hidden=false;
    return;
  }
  const shade=real.createLinearGradient(0,0,0,720);
  shade.addColorStop(0,"#0002");shade.addColorStop(.24,"#0000");
  shade.addColorStop(.75,"#0000");shade.addColorStop(1,"#0007");
  real.fillStyle=shade;real.fillRect(0,0,1280,720);
  if(revealed) {
    const q=D.rigid[frame], ref=D.reference[frame];
    path(real,q,"#431b1080",13);
    path(real,q,"#ff6c31",7);
    q.forEach(p=>dot(real,p,11,"#fa571c","#fff",3));
    if(ref) {
      path(real,[q[2],ref[2]],"#fff",4,[5,6]);
      dot(real,ref[2],16,"#16161670","#fff",5);
      dot(real,ref[2],4,"#fff");
      const [x,y]=ref[2], dir=x>920?-1:1;
      const cx=x+170*dir, cy=Math.max(190,Math.min(655,y-78));
      path(real,[[x+16*dir,y-10],[cx-72*dir,cy]],"#fff",2.5);
      real.beginPath();real.roundRect(cx-83,cy-27,166,54,12);
      real.fillStyle="#141616e6";real.fill();
      real.fillStyle="white";real.font="600 26px monospace";
      real.textAlign="center";real.textBaseline="middle";
      real.fillText("Δ "+D.tip_px[frame].toFixed(1)+" px",cx,cy);
    }
  }
  if(playing || frame===start) {
    for(let i=1;i<=4;i++){
      const next=Math.floor(frame/12)+i;
      if(next<40 && (next*12<D.cut || revealed)) sheet(next);
    }
  }
}
function drawModel() {
  sim.drawImage(grid,0,0);
  const [pivot,elbow,tip]=D.rigid[frame];
  path(sim,[pivot,[pivot[0],720]],"#c6cfd35c",2.7,[8,12]);
  // Only the past path is drawn. The hue follows the moving tip.
  const from=Math.max(1,frame-174);
  sim.save();
  for(let j=from;j<=frame;j++) {
    const f=(j-from+1)/(frame-from+1);
    sim.globalAlpha=.09+.91*Math.pow(f,.78);
    path(sim,[D.rigid[j-1][2],D.rigid[j][2]],"#ff7b43",2.5+3*f);
  }
  sim.restore();
  const [x,y]=pivot;
  for(let i=-3;i<=3;i++)path(sim,[[x+i*14-4,y-20],[x+i*14+7,y-34]],"#b3bbbc",3);
  path(sim,[[x-53,y-18],[x+53,y-18]],"#e0e5e4",5);
  // Direction of the first link, relative to vertical.
  const a=Math.atan2(elbow[1]-y,elbow[0]-x);
  sim.beginPath();sim.arc(x,y,78,Math.PI/2,a,a<Math.PI/2);
  sim.strokeStyle="#e6ecec99";sim.lineWidth=2.8;sim.stroke();
  sim.save();
  sim.shadowColor="#0008";sim.shadowBlur=12;sim.shadowOffsetY=5;
  path(sim,[pivot,elbow],"#f6f5ed",16);
  path(sim,[elbow,tip],"#ff7037",16);
  dot(sim,pivot,19,"#e9ebe9","#111517",4);
  dot(sim,elbow,22,"#f6f5ee","#111517",4);
  sim.restore();
  dot(sim,pivot,8,"#232728");
  dot(sim,elbow,10,"#26292a");
  dot(sim,tip,40,"#ff6e3324","#ff783e55",2);
  dot(sim,tip,24,"#ff6429","#ffebe2",4);
  if(alt) {
    const q=alt[frame];
    path(sim,q,"#70ebe3",6,[14,12]);
    dot(sim,q[1],12,"#1e3032","#70ebe3",4);
    dot(sim,q[2],20,"#1d3e40cc","#70ebe3",5);
  }
}
function draw() {
  const pct=100*frame/last+"%";
  $("scrub").value=frame;
  $("scrub").setAttribute("aria-valuetext",D.times[frame].toFixed(3)+" s");
  $("progress").style.width=pct;$("thumb").style.left=pct;
  $("time").textContent=D.times[frame].toFixed(2);
  $("frame").textContent=frame>=D.cut&&!revealed?"":t("FRAME ","帧 ")+String(frame).padStart(3,"0");
  $("leftLabel").textContent=revealed?t("Footage + forecast","实拍与预测叠加"):t("Real footage","真实录像");
  const gap=alt?Math.hypot(alt[frame][2][0]-D.rigid[frame][2][0],alt[frame][2][1]-D.rigid[frame][2][1]):0;
  $("legend").innerHTML=alt?'<i class="alt"></i>'+t("Exploration","模拟")+" · Δ "+gap.toFixed(1)+" px":
    '<i></i>'+t("Tip path","末端轨迹");
  drawReal();drawModel();
}
function updatePlay() {
  $("play").innerHTML=icon(playing?"pause":"play");
  label("play",playing?"Pause":"Play",playing?"暂停":"播放");
}
function translate() {
  document.documentElement.lang=zh?"zh-CN":"en";
  document.title=t("Double pendulum · Blind forecast","双摆实验 · 盲测预测");
  document.querySelectorAll("[data-en]").forEach(el=>el.textContent=t(el.dataset.en,el.dataset.zh));
  $("en").setAttribute("aria-pressed",!zh);
  $("zh").setAttribute("aria-pressed",zh);
  $("heading").innerHTML=revealed?
    t('The forecast held for <em>'+score.seconds.toFixed(2)+' seconds.</em>','预测维持了 <em>'+score.seconds.toFixed(2)+' 秒。</em>'):
    t("How far ahead can you predict the swing?","双摆的运动能提前预测多久？");
  $("lede").textContent=revealed?
    t("The first miss began "+score.frames+" frames after the cut. Tip error exceeded 5% of arm span for 0.10 s.",
      "切分后第 "+score.frames+" 帧开始持续失准。末端误差连续 0.10 秒超过两臂总长的 5%。"):
    t("The model sees the first two seconds. Reveal the rest to see when its prediction drifts off course.",
      "模型只看前两秒。揭晓后半段录像，看看预测从何时开始偏离真实运动。");
  $("reveal").innerHTML=icon(revealed?"lock":"eye")+"<span>"+(revealed?t("Hide footage","隐藏录像"):t("Reveal footage","揭晓录像"))+"</span>";
  $("reveal").setAttribute("aria-pressed",revealed);
  $("missTo").hidden=$("missMark").hidden=!revealed;
  $("missTo").textContent=t("First miss","首次失准");
  $("missTo").style.left=$("missMark").style.left=100*score.miss/last+"%";
  $("cutTo").innerHTML=icon("lock")+t("Cut at 2.00 s","2.00 秒切分");
  document.body.classList.toggle("revealed",revealed);
  label("real","Original recording","原始录像");label("sim","Damped double pendulum","阻尼双摆");
  label("angle","Starting angle offset in degrees","初始角度偏移量（度）");
  label("speed","Playback speed","播放速度");label("scrub","Scrub through frames","逐帧查看");
  label("reset","Reset","重置");label("prev","Previous frame","上一帧");label("next","Next frame","下一帧");
  $("loadError").textContent=t("Could not load this frame. Reload to retry.","此帧加载失败，请刷新重试。");
  $("keys").textContent=t("Space plays or pauses. ← and → move one frame. Press F to reveal or hide, R to reset. The angle slider changes only the dashed simulation of the upper arm’s starting angle.",
    "空格播放或暂停，左右键逐帧查看。F 键揭晓或隐藏，R 键重置。滑块只改变虚线模拟中的上臂初始角度。");
  renderMetrics($("metrics"),D,zh,revealed);
  if(!$("annotation").hidden) paintClicks();
  updatePlay();draw();
}
function pause() {
  playing=false;
  cancelAnimationFrame(anim);
  updatePlay();
}
function seek(i) {
  pause();frame=Math.min(last,Math.max(0,i));draw();
}
function tick(now) {
  if(!playing)return;
  const at=elapsed+(now-origin)*Number($("speed").value)/1000;
  let i=frame;
  while(i<last && D.times[i+1]<=at) i++;
  // Hold the shared clock while a visible sheet is in flight.
  if((i<D.cut || revealed) && !sheet(Math.floor(i/12)).complete){
    origin=now;elapsed=D.times[frame];
  } else if(i!==frame){frame=i;draw();}
  if(frame===last)pause();
  else anim=requestAnimationFrame(tick);
}
function play() {
  if(playing){pause();return;}
  if(frame===last)frame=0;
  playing=true;origin=performance.now();elapsed=D.times[frame];
  updatePlay();draw();
  anim=requestAnimationFrame(tick);
}
function reveal() {
  pause();revealed=!revealed;
  frame=revealed?score.miss:start;
  translate();
}
function perturb() {
  const delta=Number($("angle").value);
  alt=delta?explore(D.parameters,D.times,delta):null;
  $("delta").value=(delta>0?"+":"")+delta.toFixed(1)+"°";
  $("angle").style.setProperty("--a",Math.min(50,50+10*delta)+"%");
  $("angle").style.setProperty("--b",Math.max(50,50+10*delta)+"%");
  draw();
}
function reset() {
  pause();revealed=false;frame=start;
  $("angle").value=0;$("speed").value="1";$("report").open=false;
  $("annotation").hidden=true;clicks=[];
  perturb();translate();
}
$("play").onclick=play;$("reveal").onclick=reveal;$("reset").onclick=reset;
$("prev").onclick=()=>seek(frame-1);$("next").onclick=()=>seek(frame+1);
$("scrub").oninput=e=>seek(Number(e.target.value));
$("cutTo").onclick=()=>seek(D.cut);$("missTo").onclick=()=>seek(score.miss);
$("angle").oninput=perturb;
$("speed").onchange=()=>{elapsed=D.times[frame];origin=performance.now();};
$("en").onclick=()=>{zh=false;translate();};$("zh").onclick=()=>{zh=true;translate();};
document.addEventListener("visibilitychange",()=>{if(document.hidden)pause();});
document.addEventListener("keydown",e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.target.matches("select"))return;
  if(e.key===" "&&!e.target.closest("button,summary,a")){e.preventDefault();play();}
  if(!e.target.matches("input") && ["ArrowLeft","ArrowRight"].includes(e.key)){
    e.preventDefault();seek(frame+(e.key==="ArrowLeft"?-1:1));
  }
  if(e.key.toLowerCase()==="r") reset();
  if(e.key.toLowerCase()==="f") reveal();
});

// First frame annotation export stays local. A new fit is an explicit CLI run.
let clicks=[];
function paintClicks() {
  const ctx=$("mark").getContext("2d");
  paintPhoto(ctx,0);
  clicks.forEach((p,i)=>{
    dot(ctx,p,12,"#e94b13","#fff",4);
    ctx.font="bold 28px sans-serif";ctx.fillStyle="#fff";ctx.fillText(i+1,p[0]+15,p[1]-16);
  });
  $("undoClick").disabled=!clicks.length;
  $("download").hidden=clicks.length!==3;
  if(clicks.length===3) $("download").href="data:application/json;charset=utf-8,"+encodeURIComponent(JSON.stringify(clicks));
  const i=clicks.length;
  $("clickText").textContent=i<3?t("Click the "+["fixed pivot","elbow","free tip"][i]+" ("+(i+1)+"/3).","请点击"+["固定支点","中间关节","自由末端"][i]+"（"+(i+1)+"/3）。"):
    t("Save the file in the project and run python run.py --clicks clicks.json. The published result stays locked.",
      "将文件保存到项目根目录，运行 python run.py --clicks clicks.json。已发布的得分保持不变。");
}
$("startClicks").onclick=()=>{pause();$("annotation").hidden=false;clicks=[];paintClicks();$("mark").scrollIntoView({block:"nearest"});};
$("mark").onclick=e=>{
  if(clicks.length===3 || !sheet(0).naturalWidth)return;
  const box=$("mark").getBoundingClientRect();
  clicks.push([Math.round(1280*(e.clientX-box.left)/box.width),Math.round(720*(e.clientY-box.top)/box.height)]);
  paintClicks();
};
$("undoClick").onclick=()=>{clicks.pop();paintClicks();};
gridPaper();translate();
