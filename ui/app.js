const $=id=>document.getElementById(id), esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const token=new URLSearchParams(location.hash.slice(1)).get('token')||sessionStorage.getItem('optical-token');if(token){sessionStorage.setItem('optical-token',token);history.replaceState(null,'',location.pathname);}
let info,selected,draft,lastRun,busy=false,dirty=false,checks=new Set([1,2,3,4]),selectedGap=null;
async function api(op,args={}){const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify({op,args})});const j=await r.json();if(!r.ok||!j.ok)throw new Error(j.error);return j.data;}
function log(s,error=false){$('logs').textContent=`${new Date().toLocaleTimeString()} ${error?'ERROR ':''}${s}\n`+$('logs').textContent;}
function status(id,text,cls=''){$(id).textContent=text;$(id).className='pill '+cls;}
function fmtNum(v,digits=4){if(v===null||v===undefined||!Number.isFinite(Number(v)))return '—';return Number(v).toFixed(digits);}
function fmtSigned(v,digits=4){if(v===null||v===undefined||!Number.isFinite(Number(v)))return '—';const n=Number(v);return (n>0?'+':'')+n.toFixed(digits);}
function gapStatus(row){if(row.status==='pass')return row.rule==='equal'?'一致':'达标';if(row.status==='fail')return row.rule==='equal'?'不一致':'未达标';if(row.status==='missing')return '未计算';return '名义';}
function gapClass(status){return status==='pass'?'gap-good':status==='fail'?'gap-bad':'gap-muted';}
async function refreshGap(){
  if(!selected)return;
  try{selectedGap=await api('gap',{id:selected.id});}
  catch(e){log('目标差距读取失败: '+e.message,true);selectedGap=null;}
  renderTargets(selectedGap);
}
function setDirty(v){dirty=v;$('dirty').textContent=v?'未保存修改 · 请保存分支':'已保存 / immutable';}
async function task(fn){if(busy)return;busy=true;for(let id of ['analyze','optimize','save','import'])$(id).disabled=true;try{await fn();}catch(e){log(e.message,true);$('resultNotes').textContent=e.message;}finally{busy=false;for(let id of ['analyze','optimize','save','import'])$(id).disabled=false;}}
function renderTargets(gap=selectedGap){
  if(!info)return;
  const t=info.target,mtf=t.mtf||[];
  const rows=[...(gap?.configuration||[]),...(gap?.measurements||[])];
  const byKey=Object.fromEntries(rows.map(r=>[r.key,r]));
  const unitValue=(v,unit,digits=4)=>v===null||v===undefined||!Number.isFinite(Number(v))?'—':Number(v).toFixed(digits)+(unit?' '+esc(unit):'');
  const deltaValue=(row,digits=4)=>{if(!row||row.delta===null||row.delta===undefined)return '—';let s=fmtSigned(row.delta,digits);if(row.unit)s+=' '+esc(row.unit);if(row.rule==='nominal'&&row.delta_pct!==null&&row.delta_pct!==undefined)s+=` (${fmtSigned(row.delta_pct,2)}%)`;return s;};
  const card=(label,value,em,gapHtml='',title='')=>`<div class="target"${title?` title="${esc(title)}"`:''}><small>${esc(label)}</small><strong>${esc(String(value))}</strong>${em?` <em>${esc(em)}</em>`:''}${gapHtml?`<div class="card-gap">${gapHtml}</div>`:''}</div>`;
  const statusSpan=row=>`<span class="${gapClass(row.status)}">${gapStatus(row)}</span>`;
  const nominal=row=>` · <span class="gap-muted">${gapStatus(row)}</span>`;
  let config='',efl='',fnum='',ih='',fov='',ttl='',mtfGap='',mtfTitle='';
  if(gap){
    const c=byKey.lens_count;
    config=c?`当前 ${fmtNum(c.actual,0)}P · ${statusSpan(c)}`:'当前 —';
    const e=byKey.efl_mm;
    efl=e&&e.actual!==null?`当前 ${unitValue(e.actual,e.unit)} · Δ ${deltaValue(e)}${nominal(e)}`:'当前 —';
    const f=byKey.f_number;
    fnum=f&&f.actual!==null?`当前 ${unitValue(f.actual,f.unit)} · Δ ${deltaValue(f)}${nominal(f)}`:'当前 —';
    const h=byKey.image_height_real_mm;
    ih=h&&h.actual!==null?`当前 ${unitValue(h.actual,h.unit)} · Δ ${deltaValue(h)}${nominal(h)}`:'当前 —';
    const sensor=byKey.sensor_image_height_mm;
    if(sensor&&sensor.status==='fail')ih+=`<span class="card-note gap-bad">传感器配置 ${unitValue(sensor.actual,sensor.unit,2)}（目标 ${unitValue(sensor.target,sensor.unit,2)}）</span>`;
    const fovRow=byKey.fov_deg;
    fov=fovRow?`当前 ${unitValue(fovRow.actual,fovRow.unit,1)} · Δ ${deltaValue(fovRow,1)} · ${statusSpan(fovRow)}`:'当前 —';
    const ttlRow=byKey.ttl_mm;
    ttl=ttlRow&&ttlRow.actual!==null?`当前 ${unitValue(ttlRow.actual,ttlRow.unit)} · Δ ${deltaValue(ttlRow)} · ${statusSpan(ttlRow)}`:'当前 —';
    const mByField=new Map((gap.mtf||[]).map(r=>[Number(r.field),r]));
    const current=mtf.map(req=>{const r=mByField.get(Number(req.field));if(!r||r.sagittal===null||r.tangential===null)return '—';return `${Math.round(Math.min(Number(r.sagittal),Number(r.tangential))*100)}%`;}).join(' / ');
    if(gap.summary?.mtf_complete){
      const s=gap.summary;
      const worst=s.worst_gap===null||s.worst_gap===undefined?'—':`${(s.worst_gap*100).toFixed(1)} pts`;
      mtfGap=`当前最低 ${current}<span class="card-note ${s.mtf_all_pass?'gap-good':'gap-bad'}">最差 ${worst} · ${s.mtf_fields_pass}/${s.mtf_fields_total} 视场达标</span>`;
    } else {
      mtfGap=`当前最低 ${current}<span class="card-note gap-muted">MTF 目标频率数据不完整</span>`;
    }
    mtfTitle=(gap.mtf||[]).map(r=>`${Number(r.field)===0?'0':r.field}F S/T ${fmtNum(r.sagittal,3)}/${fmtNum(r.tangential,3)}`).join(' · ');
  }
  const mf=mtf.map(x=>Math.round(x.minimum*100)).join(' / '),mfl=mtf.map(x=>`${+x.field}F`).join(' / ');
  $('targets').innerHTML=[
    card('Configuration',`${t.lens_count??7}P`,'single group',config),
    card('EFL',t.efl_mm,'mm',efl),
    card('F / #',t.f_number,'',fnum),
    card('IH',t.image_height_mm,'mm',ih),
    card('FOV',t.fov_deg,'deg',fov),
    card('TTL',t.ttl_mm,'mm',ttl),
    card('MTF @ '+(t.mtf_frequency||'Ny/4'),`${mf}%`,`目标 · ${mfl}`,mtfGap,mtfTitle)
  ].join('');
  let source;
  if(gap?.source){
    const st=gap.source.settings||{},bits=[];
    if(st.wavelength_um!==undefined)bits.push(`λ ${st.wavelength_um} µm`);
    if(st.pixel_pitch_um!==undefined)bits.push(`pixel ${st.pixel_pitch_um} µm`);
    if(st.pupil_grid!==undefined)bits.push(`pupil ${st.pupil_grid}×${st.pupil_grid}`);
    if(st.ray_aiming!==undefined)bits.push(`aiming ${st.ray_aiming}`);
    source=`当前差距来源：${gap.source.kind} ${gap.source.run_id}${gap.source.mode?' · '+gap.source.mode:''}${bits.length?' · '+bits.join(' · '):''}`;
    if(gap.summary?.merit!==null&&gap.summary?.merit!==undefined)source+=` · Merit ${fmtNum(gap.summary.merit,2)}`;
    if(!gap.summary?.mtf_complete)source+='；未覆盖全部目标视场的 MTF 目标频率结果';
    if(st.pixel_pitch_um!==undefined&&Number(st.pixel_pitch_um)!==Number(t.pixel_pitch_um))source+='；运行像素间距与目标不同，MTF 按目标频率匹配';
    source+='。目标未指定 MTF 主波长，本差距使用该运行的单色波长。';
  } else if(gap?.last_error){
    source=`尚无成功计算；最近失败：${gap.last_error.message}。`;
  } else {
    source='尚无目标差距数据；请用 MTF 模式、像素间距 1.0 µm 运行分析。';
  }
  if(t.pixel_pitch_um!==undefined&&Number(t.pixel_pitch_um)>0)source+=` MTF 目标频率 ${fmtNum(125/Number(t.pixel_pitch_um),1)} lp/mm（Ny/4）。`;
  $('targetSource').textContent=source;
}
async function library(similar=false){
  const rows=similar?await api('search'):await api('list',{query:$('search').value});
  $('count').textContent=rows.length;
  $('library').innerHTML=rows.map(r=>{
    const g=r.gap||{};let gapText,gapCls;
    if(g.mtf_complete){gapText=`目标差距：MTF ${g.mtf_fields_pass}/${g.mtf_fields_total} 视场达标 · 最差 ${fmtSigned(g.worst_gap,3)}`;gapCls=g.mtf_all_pass?'good':'bad';if(g.merit!==null&&g.merit!==undefined)gapText+=` · merit ${fmtNum(g.merit,2)}`;}
    else if(g.available){gapText='目标差距：MTF 待计算';gapCls='neutral';}
    else if(g.error){gapText='目标差距：最近计算失败';gapCls='bad';}
    else {gapText='目标差距：未计算';gapCls='neutral';}
    return `<div class="design ${selected?.id===r.id?'active':''}" tabindex="0" data-id="${esc(r.id)}"><strong>${esc(r.name)}</strong><small>${r.lens_count}P · TTL ${r.ttl_mm.toFixed(2)} mm</small><div class="tag">${esc(r.tag)}${r.distance!==undefined?' · d='+r.distance.toFixed(3):''}</div><small class="gap-line ${gapCls}">${esc(gapText)}</small><small>${esc(r.id)}</small></div>`;
  }).join('');
  for(const el of $('library').children){el.onclick=()=>task(()=>choose(el.dataset.id));el.onkeydown=e=>{if(e.key==='Enter')el.click()};}
}
async function choose(id){
  if(dirty&&!confirm('放弃未保存的处方修改？'))return;
  selected=await api('get',{id});
  draft=structuredClone(selected.lens);
  setDirty(false);
  $('selected').textContent=`${selected.name} · ${id} · ${selected.parent_id?'parent '+selected.parent_id:'root design'}`;
  renderTable();draw();
  await library();
  lastRun=null;
  const runs=await api('runs',{id});
  const run=runs.find(x=>x.status==='ok');
  if(run)showRun(run);else resetResult();
  await refreshGap();
  log('Opened '+id);
}
function sag(s,r){let c=s.curvature,q=1-(1+s.conic)*(c*r)**2;if(q<0)return NaN;return c*r*r/(1+Math.sqrt(q))+s.asphere.reduce((v,a,j)=>v+a*r**(4+2*j),0);}
function draw(){if(!draft)return;const ss=draft.surfaces,ttl=ss.reduce((v,s)=>v+s.thickness_mm,0),rmax=Math.max(draft.image_height_mm,...ss.map(s=>s.semi_diameter_mm)),scale=Math.min(570/Math.max(ttl+1,1),260/(2*rmax)),cx=(720-ttl*scale)/2,cy=155;let z=0, paths=[],positions=[];let min=Infinity,valid=true;
 for(let i=0;i<ss.length;i++){const s=ss[i];positions.push(z);if(i+1<ss.length){const b=ss[i+1],r=Math.min(s.semi_diameter_mm,b.semi_diameter_mm);for(let j=0;j<=128;j++){const gap=s.thickness_mm+sag(b,r*j/128)-sag(s,r*j/128);if(!Number.isFinite(gap))valid=false;min=Math.min(min,gap);}}else for(let j=0;j<=128;j++){const gap=s.thickness_mm-sag(s,s.semi_diameter_mm*j/128);if(!Number.isFinite(gap))valid=false;min=Math.min(min,gap);}z+=s.thickness_mm;}
 const map=(z,y)=>[cx+z*scale,cy-y*scale];
 function curve(surface,vertex){
   const points=[];
   for(let j=-128;j<=128;j++){
     const r=surface.semi_diameter_mm*j/128;
     points.push([vertex+sag(surface,Math.abs(r)),r]);
   }
   return points;
 }
 function closeRim(short,long,k,direction){
   const [x,r]=short.at(-1),[end,R]=long.at(-1);
   if(r===R)return true;
   const outer=long.filter(([,y])=>y>r);
   if(outer.every(([z,y])=>y===R||direction*(z-(x+(end-x)*(y-r)/(R-r)))>0))return true;

   // A bevel would cut the opposite face. Continue the same asphere for
   // display only, without enlarging the clear aperture used for tracing.
   const neighbor=k-direction;
   const extension=[];
   for(const [z,y] of outer){
     const edge=positions[k]+sag(ss[k],y);
     if(!Number.isFinite(edge)||direction*(z-edge)<=0)return false;
     if(ss[neighbor] && y<=ss[neighbor].semi_diameter_mm){
       const adjacent=positions[neighbor]+sag(ss[neighbor],y);
       if(direction*(edge-adjacent)<=0)return false;
     }
     if(k===ss.length-1 && edge>=ttl)return false;
     extension.push([edge,y]);
   }
   short.unshift(...extension.map(([z,y])=>[z,-y]).reverse());
   short.push(...extension);
   return true;
 }
 for(let i=0;i<ss.length;i+=2){
   const front=curve(ss[i],positions[i]),back=curve(ss[i+1],positions[i+1]);
   const closed=front.at(-1)[1]<back.at(-1)[1]
     ?closeRim(front,back,i,1):closeRim(back,front,i+1,-1);
   const outline=[...front,...back.reverse()].map(([x,r])=>map(x,r));
   if(!outline.every(p=>p.every(Number.isFinite))){valid=false;continue;}
   const stroke=i%4?'#8faeff':'#77d7ca';
   const coords=outline.map(p=>p.map(x=>x.toFixed(2)).join(','));
   const d=closed?coords.join(' L')+' Z':coords.slice(0,front.length).join(' L')+' M'+coords.slice(front.length).join(' L');
   paths.push(`<path d="M${d}" fill="${!closed?'none':i%4?'#7f9fe9':'#64c7bd'}" fill-opacity=".23" stroke="${stroke}" stroke-width=".85"/>`);
   paths.push(`<text x="${map((positions[i]+positions[i+1])/2,0)[0]}" y="${cy-rmax*scale-6}" text-anchor="middle" fill="#9baabc" font-size="10">L${i/2+1}</text>`);
 }
 const x2=map(ttl,0)[0],y1=cy-draft.image_height_mm*scale,y2=cy+draft.image_height_mm*scale;
 $('layout').innerHTML=`<line x1="12" y1="${cy}" x2="708" y2="${cy}" stroke="#586576" stroke-dasharray="4 4"/>${paths.join('')}<line x1="${x2}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#ffce80" stroke-width="3"/><text x="${x2+7}" y="${y1+11}" fill="#ffce80" font-size="10">Sensor</text><line x1="${cx}" y1="296" x2="${x2}" y2="296" stroke="#8191a6"/><text x="${(cx+x2)/2}" y="291" text-anchor="middle" fill="#e4e9f0" font-size="11">TTL ${ttl.toFixed(3)} mm</text>`;status('geo',valid&&min>0?'Min gap '+min.toFixed(3)+' mm':'Geometry invalid',valid&&min>0?'good':'bad');}
function renderTable(){let ss=draft.surfaces;$('surfaces').innerHTML=ss.map((s,i)=>`<tr><td>${s.id}${i===0?' •':''}</td>${['curvature','conic','thickness_mm','semi_diameter_mm'].map(k=>`<td><input type="number" step="any" data-i="${i}" data-k="${k}" value="${s[k]}"></td>`).join('')}<td>${esc(s.material_after==='AIR'?'AIR':s.material_after.name||s.material_after.nd)}</td><td><input type="checkbox" data-check="${i+1}" ${checks.has(i+1)?'checked':''}></td></tr>`).join('');for(const el of $('surfaces').querySelectorAll('input[data-k]'))el.onchange=()=>{if(!Number.isFinite(el.valueAsNumber)){el.value=draft.surfaces[el.dataset.i][el.dataset.k];return}draft.surfaces[el.dataset.i][el.dataset.k]=el.valueAsNumber;setDirty(true);draw()};for(const el of $('surfaces').querySelectorAll('[data-check]'))el.onchange=()=>el.checked?checks.add(+el.dataset.check):checks.delete(+el.dataset.check);}
async function save(){if(!selected)return;let changes=[];for(let i=0;i<draft.surfaces.length;i++){const s=draft.surfaces[i],a=selected.lens.surfaces[i];for(let k of ['curvature','conic','thickness_mm','semi_diameter_mm','material_after'])if(JSON.stringify(s[k])!==JSON.stringify(a[k]))changes.push({surface:i+1,parameter:k,value:s[k]});for(let j=0;j<14;j++)if((s.asphere[j]||0)!==(a.asphere[j]||0))changes.push({surface:i+1,parameter:'A'+(4+2*j),value:s.asphere[j]||0});}const row=await api('branch',{id:selected.id,changes,name:draft.name+' / edit'});setDirty(false);await choose(row.id);return row;}
function cfg(){return {id:selected.id,backend:$('backend').value,mode:$('mode').value,settings:{device:$('device').value,pixel_pitch_um:$('pitch').valueAsNumber,wavelength_um:$('wave').valueAsNumber,pupil_grid:$('grid').valueAsNumber,curve:true}};}
function resetResult(){lastRun=null;$('resultTitle').textContent='等待计算';$('metrics').innerHTML='';$('chart').innerHTML='<text x="250" y="115" text-anchor="middle" fill="#9baabc" font-size="13">No simulated data yet</text>';$('resultNotes').textContent='无计算数据；不显示虚构 MTF 曲线。';$('record').disabled=true;}
function showRun(r){lastRun=r;const o=r.result,m=o.metrics||o,fmt=v=>typeof v==='number'?v.toFixed(4):'—';$('resultTitle').textContent=`${m.backend} · ${m.mode}${o.algorithm?' · '+o.algorithm:''} · ${m.elapsed_s?.toFixed(3)} s · ${r.id}`;$('metrics').innerHTML=[['EFL (mm)',m.efl_mm],['F/#',m.f_number],['TTL (mm)',m.ttl_mm],['Real IH (mm)',m.image_height_real_mm],['Focus offset (mm)',m.paraxial_focus_offset_mm],['Merit',o.best_merit]].map(([k,v])=>`<div class="metric"><small>${k}</small><strong>${fmt(v)}</strong></div>`).join('');$('resultNotes').textContent=(m.notes||[]).join(' ')+' · 工程预览，非最终验收。';$('record').disabled=false;
 const x0=45,y0=192,w=435,h=166;let svg=`<path d="M${x0},24 V${y0} H480" fill="none" stroke="#78869a"/>`;let rows=m.mtf||[];if(rows.length){let mx=Math.max(...rows.map(x=>x.frequency_lp_mm));for(let i=0;i<=4;i++){let y=y0-h*i/4;svg+=`<line x1="${x0}" x2="480" y1="${y}" y2="${y}" stroke="#314151"/><text x="38" y="${y+4}" text-anchor="end" fill="#9baabc" font-size="10">${(i/4).toFixed(2)}</text>`;}for(let f of [0,.3])for(let [key,c] of [['sagittal','#70d4c5'],['tangential','#87b6fb']]){let a=rows.filter(r=>r.field===f).sort((a,b)=>a.frequency_lp_mm-b.frequency_lp_mm),pts=a.map(r=>[x0+w*r.frequency_lp_mm/mx,y0-h*r[key]]);svg+=`<path d="M${pts.map(p=>p.join(',')).join(' L')}" stroke="${c}" stroke-width="1.8" ${f?'stroke-dasharray="4 3"':''} fill="none"/>${pts.map(p=>`<circle cx="${p[0]}" cy="${p[1]}" r="2.5" fill="${c}"/>`).join('')}`;}let xf=x0+w*(125/m.settings.pixel_pitch_um)/mx;svg+=`<line x1="${xf}" x2="${xf}" y1="24" y2="${y0}" stroke="#ffce80" stroke-dasharray="4 3"/><text x="${xf}" y="209" fill="#ffce80" text-anchor="middle" font-size="10">Ny/4</text><text x="270" y="224" text-anchor="middle" fill="#9baabc" font-size="10">lp/mm · S/T · solid 0F / dashed 0.3F</text>`;}else if(o.history){let a=o.history,max=Math.max(1e-12,...a.map(p=>p.best_merit)),n=a.at(-1).evaluation;svg+=`<path d="M${a.map(p=>[x0+w*(p.evaluation-1)/Math.max(1,n-1),y0-h*p.best_merit/max].join(',')).join(' L')}" stroke="#70d4c5" fill="none" stroke-width="2"/><text x="250" y="218" text-anchor="middle" fill="#9baabc" font-size="11">Evaluation count / best merit</text>`;}else svg='<text x="250" y="115" text-anchor="middle" fill="#9baabc" font-size="13">First-order / spot result · no MTF</text>';$('chart').innerHTML=svg;}
function modal(title,content,action){$('dialogTitle').textContent=title;$('dialogContent').replaceChildren(content);$('dialogActions').replaceChildren();if(action){const b=document.createElement('button');b.className='primary';b.textContent='确认';b.onclick=action;$('dialogActions').append(b);}$('dialog').showModal();}
function showJson(title,data){const p=document.createElement('pre');p.textContent=JSON.stringify(data,null,2);modal(title,p);}
$('close').onclick=()=>$('dialog').close();$('refresh').onclick=()=>task(async()=>{await library();log('Library refreshed');});$('search').oninput=()=>library().catch(e=>log(e.message,true));$('similar').onclick=()=>task(()=>library(true));$('import').onclick=()=>$('file').click();$('file').onchange=()=>task(async()=>{const f=$('file').files[0];if(!f)return;let l=JSON.parse(await f.text());const row=await api('import',{lens:l,tag:'user-import'});$('file').value='';setDirty(false);await choose(row.id);});$('export').onclick=()=>{if(!draft)return;const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)],{type:'application/json'}));a.download='lens-'+selected.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);};$('save').onclick=()=>task(save);
$('raw').onclick=()=>{if(!draft)return;const ta=document.createElement('textarea');ta.value=JSON.stringify(draft,null,2);modal('完整 Lens IR · 导入为新处方',ta,()=>task(async()=>{const l=JSON.parse(ta.value);const row=await api('import',{lens:l,tag:'IR edit of '+selected.id});$('dialog').close();setDirty(false);await choose(row.id);}));};
$('analyze').onclick=()=>task(async()=>{if(dirty)throw new Error('请先保存分支，再运行计算。');log('Analyzing '+selected.id+' / '+$('backend').value);let r=await api('analyze',cfg());showRun(r);await refreshGap();await library();log('Analysis saved '+r.id);});$('optimize').onclick=()=>task(async()=>{if(dirty)throw new Error('请先保存分支。');const variables=[...checks].filter(i=>i<=draft.surfaces.length).map(i=>{let c=draft.surfaces[i-1].curvature;return {surface:i,parameter:'curvature',min:c-.15,max:c+.15}});log('Optimizing '+selected.id);const r=await api('optimize',{...cfg(),variables,budget:$('budget').valueAsNumber,method:$('method').value,starts:$('starts').valueAsNumber,steps:$('steps').valueAsNumber});await choose(r.result.child_id);showRun(r);log('Optimization child '+r.result.child_id);});$('runHistory').onclick=()=>task(async()=>showJson('运行历史 / includes failures',await api('runs',{id:selected.id})));$('lessons').onclick=()=>task(async()=>showJson('积累的设计经验 · 未审核',await api('lessons')));$('record').onclick=()=>{if(!lastRun)return;const ta=document.createElement('textarea');ta.placeholder='观察结果、原因假设、下一步验证';modal('记录经验 · '+lastRun.id,ta,()=>task(async()=>{await api('record_lesson',{run_id:lastRun.id,text:ta.value});$('dialog').close();log('Lesson stored');}));};$('clear').onclick=()=>$('logs').textContent='';$('pitch').oninput=()=>$('freq').textContent='Ny/4 = '+(125/$('pitch').valueAsNumber).toFixed(2)+' lp/mm';$('backend').onchange=()=>{if($('backend').value==='paraxial'){$('device').value='cpu';$('mode').value='first_order';}const b=info?.backends.find(b=>b.id===$('backend').value);$('backendInfo').textContent=b?.available?'Backend available · '+b.version:'Optiland 未安装；请安装 requirements.txt，或切换近轴诊断。';};
(async()=>{try{info=await api('info');status('conn','Local service connected','good');$('db').textContent=info.database;renderTargets();$('backend').onchange();await choose('7p-seed');}catch(e){status('conn','Not connected','bad');log(e.message,true);$('notice').textContent='无法连接：请使用服务输出的完整 Workbench URL（带 token）。';}})();
