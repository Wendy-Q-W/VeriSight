"use strict";
const $=s=>document.querySelector(s);
let policies=[], uploads=[], current=null, currentTask=null, evidenceRequest=0;
const names={overview:'Review with a clear trail.',rules:'Define what matters.',audits:'Run a real review.',evidence:'Follow the evidence.',versions:'Change policies with confidence.'};
function view(id){document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!==id);document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===id));$('#heading').textContent=names[id];$('#breadcrumb').textContent='WORKSPACE / '+id.toUpperCase();}
function notice(text){$('#notice').textContent=text;}
async function api(url,options={}){options.headers={...(options.headers||{}),'X-VeriSight':'local'};const r=await fetch(url,options);let data;try{data=await r.json();}catch{throw Error('Invalid API response ('+r.status+')');}if(!r.ok)throw Error(data.error_code||JSON.stringify(data.detail)||r.status);return data;}
function jsonPost(url,data){return api(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});}
function output(selector,data){$(selector).textContent=JSON.stringify(data,null,2);}
function bind(id,fn){$(id).addEventListener('click',async()=>{const b=$(id);b.disabled=true;try{notice('');await fn();}catch(e){notice(e.message);}finally{b.disabled=false;}});}
function options(select,items){const old=$(select).value;$(select).replaceChildren(...items.map(([value,text])=>{const e=document.createElement('option');e.value=value;e.textContent=text;return e;}));if(items.some(x=>x[0]===old))$(select).value=old;}
function rows(target,items,format){$(target).replaceChildren();if(!items.length){const e=document.createElement('p');e.className='empty';e.textContent='No records yet. Import your first policy and run a task.';$(target).append(e);}items.forEach(item=>{const e=document.createElement('div');e.className='row';e.textContent=format(item);$(target).append(e);});}
async function refresh(){const [health,rules,tasks]=await Promise.all([api('/health'),api('/rulesets'),api('/audits')]);$('#health').textContent=health.status==='ok'?'● Engine online · local':'Unavailable';policies=rules;const m=[['Policies',rules.length],['Audit tasks',tasks.length],['Completed',tasks.filter(x=>x.status==='completed').length],['Needs attention',tasks.filter(x=>['error','interrupted'].includes(x.status)).length]];$('#metrics').replaceChildren(...m.map(([label,count])=>{const d=document.createElement('div');d.className='metric';const s=document.createElement('span');s.textContent=label;const n=document.createElement('strong');n.textContent=count;d.append(s,n);return d;}));rows('#recent',tasks.slice(0,6),t=>t.task_id+' · '+t.status);rows('#rulesList',rules,r=>r.rule_set_id+' · '+r.versions.join(', ')+' · Active: '+(r.active_version||'none'));rows('#activeVersions',rules,r=>r.rule_set_id+' → '+(r.active_version||'not activated'));options('#auditVersion',rules.flatMap(r=>r.versions.map(v=>[r.rule_set_id+'@'+v,r.rule_set_id+' / '+v])));options('#versionRuleset',rules.map(r=>[r.rule_set_id,r.rule_set_id]));options('#taskSelect',tasks.map(t=>[t.task_id,t.task_id+' · '+t.status]));updateCandidate();}
function updateCandidate(){const r=policies.find(p=>p.rule_set_id===$('#versionRuleset').value);options('#candidateVersion',(r?.versions||[]).map(v=>[v,v]));options('#baselineVersion',[['','No baseline'],...(r?.versions||[]).map(v=>[v,v])]);}
async function showTask(id){const record=await api('/audits/'+encodeURIComponent(id));$('#auditProgress').textContent=record.status;if(!record.result)return false;current=record.result;$('#decision').textContent=current.execution_status==='error'?'Execution error':current.label.toUpperCase();output('#resultDetails',current);$('#checks').replaceChildren(...current.checks.map(c=>{const d=document.createElement('div');d.className='check';const a=document.createElement('span');a.textContent=c.check_id;const b=document.createElement('b');b.textContent=c.truth_value;d.append(a,b);d.addEventListener('click',()=>{view('evidence');if(c.evidence_ids.length){$('#evidenceSelect').value=c.evidence_ids[0];showEvidence();}});return d;}));$('#jsonExport').hidden=false;$('#jsonExport').href='/audits/'+id+'/report?format=json';$('#jsonExport').download=id+'.json';$('#htmlExport').hidden=false;$('#htmlExport').href='/audits/'+id+'/report';options('#evidenceSelect',current.evidence.map(e=>[e.evidence_id,e.fact_key+' · page '+(e.page_index+1)]));if(current.evidence.length)await showEvidence();return true;}
async function showEvidence(){
  if(!current||!$('#evidenceSelect').value)return;
  const sequence=++evidenceRequest;
  const canvas=$('#evidenceCanvas');canvas.dataset.evidenceId='';
  const e=await api('/evidence/'+$('#evidenceSelect').value+'?task_id='+current.task_id);
  if(sequence!==evidenceRequest)return;
  $('#evidenceText').textContent=e.raw_text;$('#originalSource').href=e.source_url;output('#evidenceDetails',e);
  await new Promise(resolve=>{
    const image=new Image();
    image.onload=()=>{
      if(sequence===evidenceRequest){
        canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
        const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);
        const [a,b,x,y]=e.bbox_xyxy_normalized;ctx.strokeStyle='#df6345';ctx.lineWidth=Math.max(3,canvas.width/300);
        ctx.strokeRect(a*canvas.width,b*canvas.height,(x-a)*canvas.width,(y-b)*canvas.height);
        canvas.dataset.evidenceId=e.evidence_id;canvas.dataset.materialId=e.material_id;canvas.dataset.pageIndex=String(e.page_index);
      }
      resolve();
    };
    image.onerror=()=>{if(sequence===evidenceRequest)notice('Cannot render source page');resolve();};
    image.src=e.page_url;
  });
}

document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>view(b.dataset.view)));
$('#versionRuleset').addEventListener('change',updateCandidate);$('#evidenceSelect').addEventListener('change',()=>showEvidence().catch(e=>notice(e.message)));
$('#policyFile').addEventListener('change',async()=>{if($('#policyFile').files[0])$('#policySource').value=await $('#policyFile').files[0].text();});
bind('#start',async()=>view('audits'));bind('#refresh',refresh);
bind('#importRules',async()=>{output('#ruleOutput',await api('/rulesets',{method:'POST',body:$('#policySource').value}));await refresh();notice('Candidate built. Run regression before activation.');});
bind('#upload',async()=>{for(const file of $('#materialFiles').files){const response=await api('/materials?name='+encodeURIComponent(file.name),{method:'POST',body:file});uploads.push({material_id:'material-'+uploads.length,role:$('#uploadRole').value,path:response.path});}rows('#uploads',uploads,u=>u.material_id+' · '+u.role+' · '+u.path.split('/').pop());});
bind('#runAudit',async()=>{const task=JSON.parse($('#taskSource').value);const selected=$('#auditVersion').value.split('@');if(selected.length!==2)throw Error('Import and select a policy first');task.rule_set_id=selected[0];task.version=selected[1];task.provider=$('#provider').value;if(uploads.length)task.materials=uploads;if(task.provider!=='structured'){task.facts=[];task.evidence=[];}currentTask=task;$('#suiteSource').value=JSON.stringify([{task,expected:$('#expected').value}],null,2);await jsonPost('/audits',task);$('#auditProgress').textContent='queued';for(let i=0;i<240;i++){await new Promise(r=>setTimeout(r,500));if(await showTask(task.task_id))break;const state=await api('/audits/'+task.task_id);if(['cancelled','interrupted'].includes(state.status))break;}await refresh();$('#taskSelect').value=task.task_id;});
bind('#loadTask',()=>showTask($('#taskSelect').value));bind('#cancelTask',async()=>{await jsonPost('/audits/'+$('#taskSelect').value+'/cancel',{});await refresh();});bind('#retryTask',async()=>{await jsonPost('/audits/'+$('#taskSelect').value+'/retry',{});await refresh();});bind('#deleteTask',async()=>{await api('/audits/'+$('#taskSelect').value,{method:'DELETE'});await refresh();});
$('#expected').addEventListener('change',()=>{try{const suite=JSON.parse($('#suiteSource').value);suite.forEach(c=>c.expected=$('#expected').value);$('#suiteSource').value=JSON.stringify(suite,null,2);}catch{}});
bind('#regress',async()=>output('#versionOutput',await jsonPost('/rulesets/'+$('#versionRuleset').value+'/versions/'+$('#candidateVersion').value+'/regress',{cases:JSON.parse($('#suiteSource').value),threshold:Number($('#threshold').value),baseline_version:$('#baselineVersion').value||null})));
bind('#activate',async()=>{output('#versionOutput',await jsonPost('/rulesets/'+$('#versionRuleset').value+'/versions/'+$('#candidateVersion').value+'/activate',{}));await refresh();});
bind('#rollback',async()=>{output('#versionOutput',await jsonPost('/rulesets/'+$('#versionRuleset').value+'/rollback',{}));await refresh();});
bind('#diffVersions',async()=>{const r=policies.find(r=>r.rule_set_id===$('#versionRuleset').value);output('#versionOutput',await api('/rulesets/'+r.rule_set_id+'/diff?old='+r.versions[0]+'&new='+$('#candidateVersion').value));});
bind('#evaluate',async()=>{if(!current)throw Error('Open a completed task first');output('#qualityOutput',await jsonPost('/audits/'+current.task_id+'/evaluate',{expected:$('#expected').value}));});
bind('#saveFeedback',async()=>{if(!current)throw Error('Open a task first');output('#feedbackOutput',await jsonPost('/audits/'+current.task_id+'/feedback',{classification:$('#feedbackClass').value}));});
$('#taskSource').value=JSON.stringify({schema_version:'1.0',task_id:'my-first-review',rule_set_id:'label-document-review',version:'1.0.0',product:{category:'portable_fan',declared_model:'VENTA-256',demo_only:false},review_date:'2026-12-18',facts:[],materials:[],provider:'structured'},null,2);
refresh().catch(e=>notice(e.message));
