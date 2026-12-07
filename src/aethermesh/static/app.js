"use strict";
const $=id=>document.getElementById(id);
let submitting=false,state=null,job=null,selected=null,rotation=[-.42,.64],zoom=1,pan=[0,0],drag=null,screen=[],nodeScreen=[];
const templates={generate:{kind:"rectangle",cell_type:"tri3",unit:"m",parameters:{width:2,height:1,nx:12,ny:6}},validate:{},quality:{},topology:{},measure:{},refine:{strategy:"uniform",levels:1},repair_preview:{duplicates:true,orphans:true,orient:true},repair:{duplicates:true,orphans:true,orient:true,expected_plan_hash:"paste preview hash"},smooth:{max_displacement:.05,iterations:3},metadata:{groups:[],fields:[]},boundary:{},convert_units:{target:"mm"},compare:{other:{}},slice:{axis:"z",value:.5},extract_surface:{},exchange_roundtrip:{format:"vtu"},study:{field_name:"f",coefficients:[2,-3],intercept:1},gallery:{name:"rectangle-tri"}};
// Preserve exact integer lexemes for metadata and diagnostic JSON. Modern
// Chromium exposes the primitive's source to the reviver. Older browsers fail
// explicitly on unsafe integers rather than silently rounding an identifier.
const parse=s=>JSON.parse(s,(k,v,ctx)=>{
 if(typeof v==="number"&&Number.isInteger(v)&&!Number.isSafeInteger(v)){
  if(!ctx?.source)throw Error("Browser lacks lossless large-integer JSON parsing");
  if(/^-?\d+$/.test(ctx.source))return BigInt(ctx.source);
 }
 return v;
});
const stringify=x=>JSON.stringify(x,(k,v)=>{
 if(typeof v==="bigint"){
  if(typeof JSON.rawJSON!=="function")throw Error("Browser lacks lossless large-integer JSON writing");
  return JSON.rawJSON(v.toString());
 }
 return v;
},2);
function output(x){$("result").textContent=stringify(x)}
function setStatus(s){$("status").textContent=s}
async function request(path,data){
 const options=data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Aether-Token":state.csrf},body:stringify(data)};
 const response=await fetch(path,options);const json=parse(await response.text());if(!response.ok)throw Error(stringify(json));return json;
}
function options(select,items,first){const previous=select.value;select.replaceChildren();if(first!==undefined)select.add(new Option(first,""));for(const item of items)select.add(new Option(item.label,item.value));if(Array.from(select.options).some(o=>o.value===previous))select.value=previous;}
async function refresh(){
 state=await request("/api/state");
 options($("gallery"),Object.keys(state.gallery).map(v=>({label:v,value:v})));
 options($("history"),state.history.map(v=>({label:v.id.slice(0,12)+" "+v.operation,value:v.id})));
 options($("groups"),(state.view?.groups||[]).map(g=>({label:g.name,value:g.id})),"All");
 options($("color"),[{label:"Quality",value:"quality"},{label:"Boundary / region",value:"group"},{label:"Wireframe",value:"plain"},...Object.keys(state.view?.fields||{}).map(v=>({label:v,value:v}))]);
 $("hash").textContent=state.view?"SHA-256 "+state.view.mesh_hash:"No committed mesh";
 draw();hist();setStatus("Ready");
}
function canvasSize(el){const rect=el.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,2);el.width=Math.max(1,Math.floor(rect.width*dpr));el.height=Math.max(1,Math.floor(rect.height*dpr));const ctx=el.getContext("2d");ctx.scale(dpr,dpr);return [ctx,rect.width,rect.height]}
function colorFor(v,lo=0,hi=1){if(v===null||v===undefined)return "#647483";const t=hi===lo?.5:typeof v==="bigint"&&typeof lo==="bigint"&&typeof hi==="bigint"?Math.max(0,Math.min(1,Number(v-lo)/Number(hi-lo))):Number(hi)===Number(lo)?.5:Math.max(0,Math.min(1,(Number(v)-Number(lo))/(Number(hi)-Number(lo))));return "hsl("+Math.round(15+195*t)+" 64% 49%)"}
function groupColor(s){let n=0;for(const c of s)n=(n*31+c.charCodeAt(0))>>>0;return "hsl("+(n%360)+" 66% 56%)"}
function draw(){
 const [ctx,w,h]=canvasSize($("mesh"));ctx.clearRect(0,0,w,h);screen=[];nodeScreen=[];
 const v=state?.view;if(!v||!v.points.length){ctx.fillStyle="#a9c5d5";ctx.fillText("Generate or import a mesh to begin",24,36);return;}
 const points=v.points.map(p=>[p[0],p[1]||0,p[2]||0]);const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const p of points)for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k]);}
 const center=lo.map((x,k)=>x*.5+hi[k]*.5);const scale=Math.max(...hi.map((x,k)=>x-lo[k]))||1;
 const factor=Math.min(w,h)*.75*zoom;
 const projected=points.map(p=>{let [x,y,z]=p.map((a,k)=>(a-center[k])/scale);
 if(v.coordinate_dimension===3){const [a,b]=rotation;let u=x*Math.cos(b)+z*Math.sin(b),q=-x*Math.sin(b)+z*Math.cos(b);let t=y*Math.cos(a)-q*Math.sin(a);z=y*Math.sin(a)+q*Math.cos(a);x=u;y=t;}
 return [w/2+x*factor+pan[0],h/2-y*factor+pan[1],z]});
 nodeScreen=projected.map((p,i)=>({x:p[0],y:p[1],id:v.point_ids[i],coords:v.points[i]}));
 const mode=$("color").value,group=$("groups").value,field=v.fields[mode],loq=v.quality?.min??0,hiq=v.quality?.max??1;
 const faces=v.primitives.map((p,i)=>({...p,index:i,pts:p.nodes.map(k=>projected[k]),depth:p.nodes.reduce((a,k)=>a+projected[k][2],0)/p.nodes.length})).sort((a,b)=>Number(a.invalid)-Number(b.invalid)||a.depth-b.depth);
 for(const p of faces){const gs=[...p.groups,...p.regions];ctx.beginPath();p.pts.forEach((q,i)=>i?ctx.lineTo(q[0],q[1]):ctx.moveTo(q[0],q[1]));if(p.pts.length>2)ctx.closePath();
 ctx.globalAlpha=p.invalid?1:(group&&!gs.includes(group)||p.quality!==null&&p.quality>Number($("quality-max").value))?.18:1;ctx.fillStyle=p.invalid?"#f23a47":mode==="group"?groupColor(gs[0]||"unassigned"):mode==="plain"?"#203d4e":field?colorFor(field.values[p.index],field.min,field.max):colorFor(p.quality,loq,hiq);
 if(p.pts.length>2&&(mode!=="plain"||p.invalid))ctx.fill();ctx.strokeStyle=p.cell_id===selected?"#fff0a0":p.invalid?"#ff8b93":"#90bad0";ctx.lineWidth=p.cell_id===selected?3:.8;ctx.stroke();screen.push(p);
 }
 ctx.globalAlpha=1;
 for(const b of v.boundary){if(group&&!b.groups.includes(group))continue;ctx.strokeStyle=groupColor(b.groups[0]||"boundary");ctx.lineWidth=2.2;ctx.beginPath();b.nodes.forEach((k,i)=>i?ctx.lineTo(...projected[k].slice(0,2)):ctx.moveTo(...projected[k].slice(0,2)));if(b.nodes.length===1){const p=projected[b.nodes[0]];ctx.arc(p[0],p[1],3,0,Math.PI*2)}ctx.stroke()}
 for(const n of nodeScreen){if(v.invalid_point_ids.includes(n.id)){ctx.fillStyle="#f23a47";ctx.beginPath();ctx.arc(n.x,n.y,5,0,Math.PI*2);ctx.fill()}}
 $("legend").textContent="Validation: "+v.validation_status+" · "+(v.decimated?"DISPLAY DECIMATED · ":"")+v.display_primitives+"/"+v.total_primitives+" primitives · "+v.unit+" · "+(field?mode+" ["+field.min+", "+field.max+"] "+field.unit:mode==="quality"?v.quality_metric+" ["+loq+", "+hiq+"]":mode)+" · red = invalid";
}
function hist(){const [ctx,w,h]=canvasSize($("hist"));const q=state?.view?.quality?.histogram;if(!q)return;const max=Math.max(...q.counts,1);ctx.fillStyle="#8acbe1";ctx.font="12px system-ui";ctx.fillText("Quality distribution · "+state.view.quality_metric,12,16);q.counts.forEach((v,i)=>{const bw=(w-24)/q.counts.length;ctx.fillStyle=colorFor((q.edges[i]+q.edges[i+1])/2,-1,1);ctx.fillRect(12+i*bw,h-24-(h-48)*v/max,bw-2,(h-48)*v/max);ctx.fillStyle="#aec7d2";ctx.fillText(String(v),12+i*bw,h-28-(h-48)*v/max)});ctx.fillText(String(q.edges[0]),12,h-7);ctx.fillText(String(q.edges.at(-1)),w-28,h-7)}
function hit(p,x,y){if(p.length===2){const [a,b]=p,dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1)));return Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)<7}let yes=false;for(let i=0,j=p.length-1;i<p.length;j=i++){const [xi,yi]=p[i],[xj,yj]=p[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)yes=!yes}return yes}
async function submit(op,parameters){if(job||submitting)throw Error("A job is already active");submitting=true;const independent=["generate","import","gallery"].includes(op);const plan={operation:op,input_hash:independent?null:state.view?.mesh_hash||null,parameters,version:1,expected_revision:state.head};setStatus("Submitting");$("cancel").disabled=true;let response;try{response=await request("/api/jobs",{plan,revision:state.head})}finally{submitting=false}job=response.id;$("cancel").disabled=false;setStatus("Queued");poll()}
async function poll(){if(!job)return;try{const result=await request("/api/job?id="+encodeURIComponent(job));setStatus(result.state+" "+Math.round(result.progress*100)+"%");if(["queued","running"].includes(result.state)){setTimeout(poll,250);return}job=null;$("cancel").disabled=true;await refresh();setStatus(result.state);output(result.result||result);if(result.result?.metrics?.polygons)drawSlice(result.result.metrics);else $("slice-view").hidden=true;if(result.result?.metrics?.plan_hash&&$("operation").value==="repair_preview"){const p=parse($("parameters").value);p.expected_plan_hash=result.result.metrics.plan_hash;$("operation").value="repair";$("parameters").value=stringify(p)}}catch(e){job=null;$("cancel").disabled=true;setStatus("Job query failed");output(String(e))}}
async function safe(fn){try{await fn()}catch(e){if(!job)$("cancel").disabled=true;setStatus("Rejected");output(String(e))}}
$("operation").onchange=()=>{$("parameters").value=stringify(templates[$("operation").value]||{})};
$("load").onclick=()=>{const name=$("gallery").value;$("operation").value="gallery";$("parameters").value=stringify({name,definition:state.gallery[name]})};
$("run-gallery").onclick=()=>safe(()=>submit("gallery",{name:$("gallery").value}));
$("execute").onclick=()=>safe(()=>submit($("operation").value,parse($("parameters").value)));
$("cancel").onclick=()=>safe(async()=>{if(job)await request("/api/cancel",{id:job})});
$("doctor").onclick=()=>safe(async()=>output(await request("/api/doctor")));
$("metadata").onclick=()=>safe(async()=>{$("operation").value="metadata";$("parameters").value=stringify(await request("/api/metadata"))});
$("undo").onclick=()=>safe(async()=>{await request("/api/undo",{target:$("history").value,revision:state.head});await refresh()});
async function b64(file){const a=new Uint8Array(await file.arrayBuffer());if(a.length>10*1024*1024)throw Error("Workbench upload exceeds 10 MiB");let s="";for(let i=0;i<a.length;i+=32768)s+=String.fromCharCode(...a.subarray(i,i+32768));return btoa(s)}
$("import").onclick=()=>safe(async()=>{const f=$("import-file").files[0];if(!f)throw Error("Select a mesh file");const ext=f.name.split(".").pop().toLowerCase(),format={mesh:"canonical",vtu:"vtu",msh:"gmsh22",stl:"stl"}[ext];if(!format)throw Error("Unsupported extension");const p={format,raw:await b64(f),unit:format==="canonical"?null:$("unit").value,coordinate_dimension:$("coord").value?Number($("coord").value):null};if($("sidecar").files[0])p.sidecar=await b64($("sidecar").files[0]);await submit("import",p)});
for(const id of ["color","groups","quality-max"])$(id).onchange=draw;
$("reset").onclick=()=>{rotation=[-.42,.64];zoom=1;pan=[0,0];draw()};
$("zoom-in").onclick=()=>{zoom=Math.min(20,zoom*1.2);draw()};
$("zoom-out").onclick=()=>{zoom=Math.max(.1,zoom/1.2);draw()};
$("mesh").onpointerdown=e=>{drag={x:e.clientX,y:e.clientY,moved:false};$("mesh").setPointerCapture(e.pointerId)};
$("mesh").onpointermove=e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>2)drag.moved=true;if(state?.view?.coordinate_dimension===3&&!e.shiftKey){rotation[0]+=dy*.01;rotation[1]+=dx*.01}else{pan[0]+=dx;pan[1]+=dy}drag.x=e.clientX;drag.y=e.clientY;draw()};
$("mesh").onpointerup=e=>{if(drag&&!drag.moved){const rect=$("mesh").getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;if($("pick-mode").value==="node"){const n=nodeScreen.map(n=>({...n,d:Math.hypot(n.x-x,n.y-y)})).filter(n=>n.d<12).sort((a,b)=>a.d-b.d)[0];if(n)$("selection").textContent="Node "+n.id+" · "+n.coords.join(", ")+" "+state.view.unit;drag=null;return}const p=[...screen].reverse().find(p=>hit(p.pts,x,y));if(p){selected=p.cell_id;$("selection").textContent="Cell "+p.cell_id+" · quality "+p.quality+" · "+(p.invalid?"INVALID":"local display")+" · groups "+[...p.groups,...p.regions].join(", ");if($("operation").value==="refine"){const q=parse($("parameters").value);if(q.strategy==="marked"){q.marked=Array.from(new Set([...(q.marked||[]).map(String),p.cell_id]));$("parameters").value=stringify(q)}}draw()}}drag=null};
$("mesh").onkeydown=e=>{if(e.key==="+"||e.key==="="){zoom*=1.1}else if(e.key==="-"){zoom/=1.1}else if(e.key.startsWith("Arrow")){const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];if(state?.view?.coordinate_dimension===3){rotation[1]+=d[0]*.1;rotation[0]+=d[1]*.1}else{pan[0]+=d[0]*10;pan[1]+=d[1]*10}}else return;e.preventDefault();draw()};
window.addEventListener("resize",()=>{draw();hist()});
$("parameters").value=stringify(templates.generate);safe(refresh);

function drawSlice(data){
 const el=$("slice-view");el.hidden=false;const [ctx,w,h]=canvasSize(el);ctx.clearRect(0,0,w,h);
 const pts=data.polygons.flatMap(r=>r.points);if(!pts.length)return;
 const lo=[Infinity,Infinity],hi=[-Infinity,-Infinity];for(const p of pts)for(let k=0;k<2;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k])}
 const scale=Math.min(w,h)*.8/(Math.max(hi[0]-lo[0],hi[1]-lo[1])||1),center=lo.map((x,k)=>x*.5+hi[k]*.5);
 for(const r of data.polygons){ctx.beginPath();r.points.forEach((p,i)=>{const a=w/2+(p[0]-center[0])*scale,b=h/2-(p[1]-center[1])*scale;i?ctx.lineTo(a,b):ctx.moveTo(a,b)});ctx.closePath();ctx.fillStyle="#287e9d";ctx.fill();ctx.strokeStyle="#acdceb";ctx.stroke()}
 ctx.fillStyle="#fff";ctx.fillText("Slice "+data.axis+" = "+data.value+" · area "+data.area+" "+data.unit+"²",12,20)
}
