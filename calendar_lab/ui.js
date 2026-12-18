const el=id=>document.getElementById(id);
let enabled=false, selected=null;
const add=(d,n)=>{const t=new Date(d+'T12:00:00Z');t.setUTCDate(t.getUTCDate()+n);return t.toISOString().slice(0,10);};
const tz=()=>el('tz').value.trim();
const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:tz(),year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const asDay=x=>new Intl.DateTimeFormat('sv-SE',{timeZone:tz(),year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(x));
const format=x=>new Intl.DateTimeFormat('en-US',{timeZone:tz(),hour:'numeric',minute:'2-digit'}).format(new Date(x));
const full=x=>asDay(x)+' '+format(x);
const clear=target=>el(target).replaceChildren();
const say=(target,text)=>{el(target).textContent=text;};
function addNode(parent,tag,value,css){
  const n=document.createElement(tag);n.textContent=value;if(css)n.className=css;el(parent).append(n);return n;
}
const info=()=>({tz:tz(),date:el('date').value});
const json=async (path,data)=>{
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const j=await r.json(); if(!r.ok)throw new Error(j.error);return j;
};
async function locked(work,target='notice'){
 if(enabled)return; enabled=true;
 const controls=[...document.querySelectorAll('button,input,textarea')];
 for(const b of controls)b.disabled=true;
 try{await work();}catch(e){say(target,e.message||'Request could not be completed.');}finally{for(const b of controls)b.disabled=false;enabled=false;}
}
function render(data){
 clear('week');
 say('source',data.busy.length ? 'Showing the busy blocks and holds you created locally.' : 'This week has no blocks yet.');
 for(let i=0;i<7;i++){
  const d=add(el('date').value,i), next=add(d,1);
  const box=addNode('week','article','','day');
  const h=document.createElement('h3');h.textContent=new Intl.DateTimeFormat('en-US',{timeZone:'UTC',weekday:'short',month:'short',day:'numeric'}).format(new Date(d+'T12:00:00Z'));box.append(h);
  for(const a of data.busy){
   const sa=asDay(a.start),ea=asDay(new Date(new Date(a.end).getTime()-1));
   if(sa>=next||ea<d)continue;
   const t=document.createElement('p');t.className='slot '+a.source;
   const label=(a.source==='local'?'Local hold · ':'Busy · ')+(sa<d?'start of day':format(a.start))+' to '+(asDay(a.end)>d?'end of day':format(a.end));
   t.textContent=label;
   const remove=document.createElement('button');remove.type='button';remove.className='remove-block';
   remove.textContent='Remove';remove.setAttribute('aria-label','Remove '+label+' on '+d);
   remove.onclick=()=>confirmCleanup(a);t.append(remove);box.append(t);
  }
 }
}
function confirmCleanup(block=null){
 const dialog=el('cleanup');
 const action=block?'/api/remove-block':'/api/reset';
 const payload=block?{confirmed:true,id:block.id,start:block.start,end:block.end}:{confirmed:true};
 say('cleanup-title',block?'Remove this block?':'Reset the whole sandbox?');
 say('cleanup-description',block
     ? full(block.start)+' to '+full(block.end)+' will be removed. Other blocks will stay.'
     : 'This removes every busy block and saved hold in this sandbox, including other weeks. It cannot be undone.');
 say('cleanup-apply',block?'Remove block':'Reset sandbox');
 el('cleanup-cancel').onclick=()=>dialog.close();
 el('cleanup-apply').onclick=()=>{
  dialog.close();
  locked(async()=>{
   const completed=await json(action,payload);
   resetProposal();say('result','');
   await refresh();
   say('notice',block?'Block removed.':('Sandbox reset. '+completed.removed+' '+(completed.removed===1?'block':'blocks')+' removed.'));
  });
 };
 dialog.showModal();
 el('cleanup-cancel').focus();
}
el('reset').onclick=()=>confirmCleanup();
async function refresh(){render(await json('/api/week',info()));}
function resetProposal(){
 clear('lesson-comparison');el('lesson-comparison').hidden=true;
 say('trace-empty','Run a request to compare Llama’s interpretation with what the calendar used.');
 el('trace-empty').hidden=false;el('trace-details').hidden=true;el('trace-details').open=false;
 clear('trace');clear('interpretation');selected=null;clear('options');clear('hold');el('title-label').hidden=true;}
el('tz').value=Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';
el('date').value=today();
el('busy-date').value=add(today(),1);
el('request').value='Find me 45 minutes after 3 tomorrow.';
el('tz').onchange=()=>{resetProposal();clear('week');say('notice','Refresh the calendar to use this time zone.');};
el('date').onchange=()=>{clear('week');say('notice','Refresh to view this week.');};
el('refresh').onclick=()=>locked(async()=>{resetProposal();say('notice','Checking availability…');await refresh();say('notice','Calendar refreshed.');});
el('manual').onsubmit=e=>{
 e.preventDefault();locked(async()=>{
  resetProposal();
  const date=el('busy-date').value;
  await json('/api/block',{tz:tz(),date,start:el('busy-start').value,end:el('busy-end').value});
  if(date<el('date').value||date>add(el('date').value,6))el('date').value=date;
  await refresh();
  say('notice','Busy block saved locally.');
 });
};
el('ask').onsubmit=e=>{
 e.preventDefault();locked(async()=>{
  resetProposal();say('trace-empty','Waiting for the local model…');say('result','Checking your request…');
  const data=await json('/api/propose',{tz:tz(),request:el('request').value});
  showInterpretation(data);
  for(const row of data.trace)addNode('trace','li',row.stage+' · '+row.ms+' ms'+(row.tokens==null?'':' · '+row.tokens+' model tokens')+(row.busy_intervals==null?'':' · '+row.busy_intervals+' busy intervals')+(row.adjustments?.length?' · corrected '+row.adjustments.join(', '):''));
  if(data.needs_clarification){say('result',data.needs_clarification);return;}
  if(!data.options.length){say('result','No slot fits the interpreted constraints. No changes made.');return;}
  say('result','Calendar suggestions after checking the request and your availability. Nothing has been saved.');
  for(const o of data.options){const b=addNode('options','button',full(o.start)+' to '+format(o.end));b.type='button';b.onclick=()=>choose(o);}
 },'result');
};
function boundText(value){
 if(value===null||value===undefined)return 'None';
 if(typeof value!=='string'||!/^([01]\d|2[0-3]):[0-5]\d$/.test(value))return 'Invalid time';
 const [h,m]=value.split(':').map(Number);
 return (h%12||12)+':'+String(m).padStart(2,'0')+(h<12?' a.m.':' p.m.');
}
function showInterpretation(data){
 el('trace-empty').hidden=true;el('trace-details').hidden=false;
 const root=el('lesson-comparison');root.hidden=false;
 if(data.mode==='saved_reply_replay'){
  addNode('lesson-comparison','p','Saved Llama reply. No new model call.','mode');
 }
 const grid=addNode('lesson-comparison','div','','model-compare');
 for(const [title,value] of [['What Llama understood',data.interpretation],['What the calendar used',data.validated]]){
  const col=document.createElement('div');grid.append(col);
  const h=document.createElement('h3');h.textContent=title;col.append(h);
  const body=document.createElement('dl');col.append(body);
  const rows=value?[
   ['Start no earlier than',boundText(value.not_before)],
   ['Finish no later than',boundText(value.finish_by)],
   ['Duration',Number.isInteger(value.duration)?value.duration+' minutes':'None'],
   ...(value.after_last?[['After the last meeting','Yes']]:[])
  ]:[['Result','No constraints applied']];
  for(const [key,val] of rows){
   const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=key;dd.textContent=val;body.append(dt,dd);
  }
 }
 if(data.scores)addNode('lesson-comparison','p','Raw meaning: '+data.scores.raw_meaning+'. Final slots: '+data.scores.final_slots+'.');
 say('interpretation',JSON.stringify({llama:data.interpretation,constraints_used:data.validated},null,2));
}
el('lesson-replay').onclick=()=>locked(async()=>{
 resetProposal();say('trace-empty','Loading the saved model reply…');say('result','');
 const data=await json('/api/lesson-one/replay',{});
 el('request').value=data.request;
 showInterpretation(data);
 for(const row of data.trace)addNode('trace','li',row.stage+(row.adjustments?.length?' · corrected '+row.adjustments.join(', '):''));
 const eastern=x=>new Intl.DateTimeFormat('en-US',{timeZone:data.timezone,hour:'numeric',minute:'2-digit'}).format(new Date(x));
 say('result','Recomputed on a separate example calendar. Busy block (24-hour Eastern): '+(data.busy??'15:00–15:30')+'.');
 for(const o of data.options)addNode('options','span',eastern(o.start)+' to '+eastern(o.end),'badge');
},'result');
function choose(o){
 selected=o;clear('hold');el('title-label').hidden=false;
 addNode('hold','p','Review: '+full(o.start)+' to '+format(o.end)+' · '+tz()+'. Saves a local hold only; no invitations.');
 const b=addNode('hold','button','Confirm and save locally','primary');
 b.onclick=()=>locked(async()=>{
  const result=await json('/api/confirm',{token:selected.token,title:el('title').value});
  resetProposal();say('result','Saved locally: '+full(result.start)+' to '+format(result.end)+'. No external calendar changed.');
  el('date').value=asDay(result.start);
  try{await refresh();}catch(e){say('notice','Hold saved. Calendar view could not refresh: '+e.message);}
 },'result');
}
(async()=>{try{const r=await fetch('/health');const j=await r.json();say('model',j.model+' · local Ollama');if(j.demo_date){el('tz').value='America/New_York';el('date').value=j.demo_date;el('busy-date').value=add(j.demo_date,1);}await refresh();}catch(e){say('notice',e.message);}})();
