'use strict';
const $=id=>document.getElementById(id);
const detail=["VisionQueue Inspection Lab", "Vision", "Classify surface images and label uncertain examples. Two thresholds control how many items reach review."];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=n=>n==null?'—':(n*100).toFixed(1)+'%';
const fmt=n=>n==null?'—':Number(n).toFixed(4);
const num=n=>String(n).padStart(2,'0');
const note=s=>'<p class="note">'+esc(s)+'</p>';
const group=(name,html)=>'<details><summary>'+esc(name)+'</summary>'+html+'</details>';
const table=(heads,rows)=>'<div class="scroll"><table><thead><tr>'+heads.map(v=>'<th>'+esc(v)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const kpis=o=>'<div class="kpis">'+Object.entries(o).map(([key,value])=>'<div class="kpi"><b>'+esc(value)+'</b>'+esc(key)+'</div>').join('')+'</div>';
let cfg,project=5,busy=false,serial=0;
async function api(path,body){
 const res=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json','X-Studio':'local'},body:JSON.stringify(body)}:{});
 const result=await res.json();
 if(!res.ok)throw Error(result.error||'Request failed');
 return result;
}
function controls(n){
 const d=cfg.defaults;
 const label=(k,v)=>'<label for="'+k+'">'+esc(v)+'</label>';
 const field=(k,v,kind='text')=>label(k,v)+'<input id="'+k+'" type="'+kind+'" value="'+esc(d[k])+'" '+(kind==='number'?'step="any" required':'')+'>';
 const area=(k,v,r=6,value=d[k])=>label(k,v)+'<textarea spellcheck="false" id="'+k+'" rows="'+r+'">'+esc(value)+'</textarea>';
 const file=(k,v,accept='.png,.jpg,.jpeg')=>label(k,v)+'<input type="file" multiple id="'+k+'" accept="'+accept+'">';
 const select=(k,v,items)=>label(k,v)+'<select id="'+k+'">'+items.map(i=>'<option>'+esc(i)+'</option>').join('')+'</select>';
 return select('backend','Backend · second option requires optional.txt',['local','torch'])+field('threshold','Minimum confidence · 0 to 1','number')+field('margin','Minimum score gap · 0 to 1','number')+group('Use your own batch',file('clear','Training · clear')+file('scratch','Training · scratches')+file('inbox','Incoming images'));

}
function history(){
 $('history').innerHTML='<option value="">Previous runs</option>'+cfg.history.filter(r=>r.project===project).map(r=>'<option value="'+esc(r.id)+'">'+(r.kind==='study'?'Study · ':'Custom · ')+esc(r.created)+' · '+esc(r.id.slice(-4))+'</option>').join('');
}
function openProject(n){
 if(busy)return;
 project=n;serial++;
 const [title,area,desc]=detail;
 $('title').textContent=title;$('subtitle').textContent=desc;
 $('crumb').textContent=area+'  /  '+num(n);
 $('fields').innerHTML=controls(n);
 history();
 $('tag').textContent='Ready';
 $('res').innerHTML='<h3>Example result</h3>'+note('This saved example uses the original project settings. Run the experiment to generate a new result.')+view({report:cfg.sample,project:n,files:[]})+note('Run history contains results from this browser session.');
}
function view(rec){
 const {project:n,report:r,id,files}=rec;
 const base='/file/'+id+'/';

  const reviews=r.predictions.filter(x=>x.route==='review');
  return kpis({'Accepted':r.accepted,'Sent to review':r.pending,'Labeled':Object.keys(rec.labels||{}).length})+
   table(['Image','Prediction','Score','Route'],r.predictions.map(x=>[x.image.split(/[\\/]/).pop(),x.prediction,pct(x.confidence),x.route]))+
   (id&&reviews.length?'<h3>Review images</h3>'+reviews.map(x=>'<label for="review'+x.index+'">'+esc(x.image)+'</label><img class="thumb" src="'+base+x.index+'" alt="Incoming image"><select class="decision" id="review'+x.index+'" data-index="'+x.index+'"><option value="">Unreviewed</option>'+r.classes.map(c=>'<option '+(rec.labels?.[x.index]===c?'selected':'')+'>'+esc(c)+'</option>').join('')+'</select>').join('')+'<button class="primary" id="saveReview">Save labels</button>':'');
 
}
function display(rec){
 $('tag').textContent='Saved';
 $('res').innerHTML=note(rec.created)+view(rec)+'<h3>Download files</h3><div class="files">'+rec.files.map(file=>'<a download href="/file/'+rec.id+'/'+file+'">'+esc(file)+'</a>').join('')+'</div>'+group('Inspect JSON','<pre>'+esc(JSON.stringify(rec.report,null,2))+'</pre>');
 const review=data=>perform(()=>api('/review',{id:rec.id,...data}),true);
 if($('saveReview'))$('saveReview').onclick=()=>review({labels:Object.fromEntries([...document.querySelectorAll('.decision')].filter(el=>el.value).map(el=>[el.dataset.index,el.value]))});
}
function fileData(f){
 return new Promise((resolve,reject)=>{
  const reader=new FileReader();reader.onerror=()=>reject(Error('Could not read file'));
  reader.onload=()=>resolve({name:f.name,data:String(reader.result).split(',')[1]});
  reader.readAsDataURL(f);
 });
}
async function inputs(){
 const d=structuredClone(cfg.defaults);
 for(const key of Object.keys(d)){
  if(key==='docs'){Object.keys(d.docs).forEach((name,i)=>d.docs[name]=$('doc'+i).value)}
  else d[key]=$(key).value;
 }
 let total=0;
 for(const input of document.querySelectorAll('input[type=file]')){
  const files=Array.from(input.files);
  total+=files.reduce((s,f)=>s+f.size,0);
  if(total>10*1024*1024)throw Error('Limit all uploads to 10 MB.');
  d[input.id]=await Promise.all(files.map(fileData));
 }
 return d;
}
async function perform(action,keep=false){
 if(busy)return;
 busy=true;$('run').disabled=true;$('history').disabled=true;$('tag').textContent='Working';
 if(!keep)$('res').innerHTML='<progress></progress>'+note('Processing the run. This can take a few seconds.');
 try{
  const result=await action();
  cfg.history=[result,...cfg.history.filter(x=>x.id!==result.id)].slice(0,80);
  history();$('history').value=result.id;saved(result);
 }catch(e){
  $('tag').textContent='Check input';
  if(!keep)$('res').innerHTML='';
  $('res').insertAdjacentHTML('afterbegin','<p class="bad">'+esc(e.message)+'</p>');
 }finally{busy=false;$('run').disabled=false;$('history').disabled=false}
}
const formatCell=x=>typeof x==='number'?+x.toFixed(5):x;
function insight(data){
 const r=data.report;
 const heat=r.heat?'<div class="matrix">'+r.heat.map((row,i)=>'<div><span>'+esc(r.labels[i])+'</span>'+row.map((v,j)=>'<b title="Layer '+(j+1)+'" style="background:color-mix(in srgb,var(--green) '+Math.min(72,Math.round(v*200))+'%,white);color:'+(v>.22?'white':'#142337')+'">'+Number(v).toFixed(3)+'</b>').join('')+'</div>').join('')+'</div>':'';
 const photos=(r.photos||[]).map(([key,src])=>'<figure><img alt="'+esc(key)+'" src="'+esc(src)+'"><figcaption>'+esc(key)+'</figcaption>'+(project===5&&data.id?'<div class="decisionbox"><select aria-label="Correct digit for '+esc(key)+'">'+Array.from({length:10},(_,i)=>'<option>'+i+'</option>').join('')+'</select><button type="button" data-ticket="'+esc(key)+'">Save</button></div>':'')+'</figure>').join('');
 const bars=r.chart||[],max=Math.max(.000001,...bars.map(Math.abs));
 let graphic='<div class="plot">'+bars.map((v,i)=>'<div title="'+(i+1)+' · '+fmt(v)+'" style="height:'+Math.max(2,Math.abs(v)/max*100)+'%">'+(bars.length<=6?'<small>'+Number(v).toFixed(3)+'</small>':'')+'</div>').join('')+'</div>';
 if(project===9)graphic=heat;
 if(project===4||project===11)graphic='<div class="matches">'+r.rows.map((v,i)=>'<article><b>'+esc(v[1])+'</b><p>'+esc(v[0])+'</p><meter min="0" max="1" value="'+bars[i]+'"></meter><small>'+esc(v[project===4?3:2])+' · '+fmt(bars[i])+'</small>'+(project===4?'<blockquote>'+esc(v[2])+'</blockquote>':'')+'</article>').join('')+'</div>';
 if(project===10)graphic='<div class="letter">'+esc(r.query)+'</div>';
 if(project===12)graphic='<div class="distribution">'+bars.map((v,i)=>'<i title="'+fmt(v)+'" style="left:'+Math.min(v*97,97)+'%;top:'+((i%5)*15+10)+'px"></i>').join('')+'<em style="left:'+r.parameter*97+'%"></em></div>';
 return kpis(r.metrics)+(photos?'<div class="photos">'+photos+'</div>':'')+'<h3>'+esc(r.caption)+'</h3>'+graphic+note(r.note)+table(r.columns,r.rows.map(row=>row.map(formatCell)));
}
function saved(rec){
 $('tag').textContent='Saved';
 if(rec.kind==='study'){
  $('res').innerHTML=insight(rec)+'<h3>Export run</h3><div class="files">'+rec.files.map(file=>'<a download href="/file/'+rec.id+'/'+encodeURIComponent(file)+'">'+esc(file)+'</a>').join('')+'</div>';
  document.querySelectorAll('[data-ticket]').forEach(el=>el.onclick=()=>perform(()=>api('/review',{id:rec.id,image:el.dataset.ticket,label:el.previousElementSibling.value}),true));
 }else display(rec);
 if(cfg.study){
  $('res').insertAdjacentHTML('beforeend','<footer><span>'+esc(rec.created)+'</span><button class="link" id="erase">Delete run</button></footer>');
  $('erase').onclick=async()=>{
   if(!confirm('Delete this run and its files?'))return;
   try{await api('/erase',{id:rec.id});cfg.history=cfg.history.filter(x=>x.id!==rec.id);switchView(isStudy)}
   catch(err){$('tag').textContent=err.message}
  };
 }
}
let isStudy=false;
const customButton=$('run').textContent;
function switchView(study){
 if(busy)return;
 isStudy=!!(study&&cfg.study);
 $('reference').setAttribute('aria-pressed',String(isStudy));
 $('personal').setAttribute('aria-pressed',String(!isStudy));
 $('run').textContent=customButton;
 if(!isStudy){
  openProject(project);
  if(cfg.study)$('res').innerHTML=$('res').innerHTML.replace('this computer only','this browser session');
  return;
 }
 const d=cfg.study;
 $('title').textContent=d.title;
 $('subtitle').textContent=d.desc;
 $('crumb').textContent=d.dataset+'   /   '+d.model;
 $('tag').textContent=cfg.preview?'Reference run':'Ready';
 $('fields').innerHTML=(d.label?'<label for="prompt">'+esc(d.label)+'</label><textarea maxlength="1200" rows="'+(project===12?1:5)+'" id="prompt">'+esc(d.query)+'</textarea>':'')+
 '<label for="dial">'+esc(d.parameter)+' <output id="value">'+d.value+'</output></label><input id="dial" type="range" step="'+d.step+'" min="'+d.min+'" max="'+d.max+'" value="'+d.value+'"><div class="bounds"><span>'+d.min+'</span><span>'+d.max+'</span></div>'+
 '<dl><dt>Dataset</dt><dd>'+esc(d.dataset)+'</dd><dt>Backbone</dt><dd>'+esc(d.model)+'</dd></dl>';
 $('dial').oninput=()=>$('value').textContent=$('dial').value;
 $('run').textContent=d.action;
 history();
 $('res').innerHTML=cfg.preview?insight({report:cfg.preview})+note('Saved reference output. Run again for a new measurement.') :note('Run the study to inspect scores and export the results.');
}
async function start(){
 try{cfg=await api('/config')}catch(err){
  $('access').hidden=false;$('workspace').hidden=true;
  $('unlock').onsubmit=async ev=>{
   ev.preventDefault();
   try{await api('/auth',{key:$('secret').value});location.reload()}
   catch(e){$('autherror').textContent='Access failed. Check your key or service status.'}
  };return;
 }
 $('modes').hidden=!cfg.study;
 $('personal').hidden=!!cfg.demo;
 $('logout').hidden=!cfg.private;
 $('logout').onclick=async()=>{await api('/logout',{});location.reload()};
 $('reference').onclick=()=>switchView(true);
 $('personal').onclick=()=>switchView(false);
 $('reset').onclick=()=>switchView(isStudy);
 $('history').onchange=()=>{const id=$('history').value;if(id)perform(()=>api('/run/'+id))};
 $('form').onsubmit=e=>{e.preventDefault();perform(async()=>isStudy?api('/study',{project,query:$('prompt')?.value||'',value:+$('dial').value}):api('/run',{project,inputs:await inputs()}))};
 switchView(!!cfg.study);
}
start().catch(e=>{$('res').textContent=e.message});
