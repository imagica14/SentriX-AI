"use strict";
const $ = id => document.getElementById(id);
let cases=[], current, ticket=0, timer;
const put=(id,value)=>$(id).textContent=value;
const percent=x=>x==null?"Unavailable":(x*100).toFixed(1)+"%";
const human=x=>String(x).replaceAll("_"," ");
function add(parent,tag,text,click){
 const el=document.createElement(tag);
 el.textContent=text;
 if(click)el.onclick=()=>run(click);
 parent.append(el);
 return el;
}
async function run(fn){
 put("notice","");
 try{await fn()}catch(error){put("notice",error.message)}
}
async function api(path,method="GET",data){
 const options={method};
 if(data instanceof FormData)options.body=data;
 else if(data){options.headers={"Content-Type":"application/json"}; options.body=JSON.stringify(data)}
 const res=await fetch(path,options);
 if(!res.ok){
 if(res.status===422 && path.split("?")[0]==="/predict"){
  const issue=await res.json().catch(()=>null);
  if(typeof issue?.detail==="string" && issue.detail.startsWith("No flows scored."))throw Error(issue.detail);
 }
 const tips={408:"Upload timed out. Retry with a smaller file.",409:"This save conflicts with a previous note. Check the case history.",410:"This review session has ended.",429:"Review limit reached. Pause before retrying.",401:"Sign in to staging.",403:"Analyst access is required for changes and case questions.",413:"Split the file into smaller batches.",422:"Check the format and required fields in Help Academy.",400:"Check the file type and encoding."};
 throw Error("Request failed ("+res.status+"). "+(tips[res.status]||"Check the service and try again."));
}
 return res.json();
}
function queue(){
 $("queue").replaceChildren();
 for(const c of cases){
  if(![c.id,c.predicted_attack,c.status].join(" ").toLowerCase().includes($("filter").value.toLowerCase()))continue;
  const b=add($("queue"),"button","",async()=>{endTour();await show(c.id);navigate("cases");$("title").scrollIntoView({block:"center"})});
  b.className="queue"+(c.id===current?.incident_id?" selected":"");
  b.style.setProperty("--tone",tones[c.risk_level]||tones.UNKNOWN);
  add(b,"i","").className="dot";
  const content=add(b,"span","");
  add(content,"strong",c.predicted_attack);
  add(content,"small","#"+c.id+" · "+human(c.status));
  add(b,"span",c.risk_level||"Unknown").className="severity";
 }
 if(!$("queue").children.length)put("queue","No matching cases");
}
function plotHistory(points){
 const container=$("trend");
 container.replaceChildren();
 if(!points.length)add(container,"p","No upload history.");
 for(const point of [...points].reverse()){
  const value=point[$("measure").value];
  const row=add(container,"figure","");
  const label=point.time+" · "+point.rows+" flows · "+percent(value);
  add(row,"small",label);
  if(value!=null){
   const bar=add(row,"progress","");
   bar.max=1;bar.value=value;bar.setAttribute("aria-label",label);
  }
 }
}
async function refresh(id=current?.incident_id){
 const data=await api("/console/data");
 cases=data.cases;overview(data);
 comparison(data.comparison);
 put("mode",(data.synthetic?"Synthetic replay · temporary data":"Case data · "+data.role)+(data.profile==="onnx"?" · ONNX candidate":""));
 $("tryFlow").hidden=data.role==="viewer" || data.reviewer || data.replay_only;
 if(!$("tryFlow").hidden)put("flowHint","To try real scoring, download the synthetic flow above and choose that CSV below. It is separate from the guided sign-in case. Use only authorized files. Uploads can create incidents. Limit 2,000 rows and 8 MiB.");
 $("completeOption").hidden=data.role==="viewer" || data.reviewer || data.replay_only;
 $("sourceOptions").hidden=$("attach").hidden=$("actions").hidden=$("upload").hidden=data.role==="viewer";
 $("reviewSample").hidden=!data.reviewer;
 if(data.reviewer){
  $("sourceOptions").hidden=$("attach").hidden=$("upload").hidden=true;
  $("readOnly").hidden=false;
  put("readOnly","Only the bundled sample is accepted. Select Score sample flow at the top of this page.");
  put("flowHint","This private review uses a temporary case database. Export your report before the session ends.");
  put("mode","Private review · synthetic data only · ONNX");
 }
 if(data.replay_only){
  $("upload").hidden=true;
  $("readOnly").hidden=false;
  put("readOnly","Public replay · Model files are private. Try Inspect events with a sample log instead.");
  put("mode","Synthetic replay · classifier disabled");
 }
 $("measure").onchange=()=>plotHistory(data.trend);
 plotHistory(data.trend);
 const h=data.latest;
 const d=data.drift;
 put("drift",d?"Family mix shift "+percent(d.distance)+" · "+d.sizes.join(" → ")+" rows"+(d.small_sample?" · small sample":""):"Drift unavailable until two distinct uploads.");
 put("health",h?h.rows+" flows · "+h.review+" for review · "+h.abstained+" abstentions · "+percent(h.mean)+" mean confidence":"No predictions in this session.");
 queue();
 if(cases.length)await show(id??cases[0].id);
 else{put("summary","Analyze a flow CSV to begin. No incidents recorded.");$("details").hidden=true}
}
function timeline(n){
 const events=current.timeline.slice(0,n);
 $("scrub").max=current.timeline.length;$("scrub").value=n;
 $("scrub").disabled=$("replay").disabled=!current.timeline.length;
 put("position",n+" / "+current.timeline.length+" observations · UTC · time-ordered evidence");
 $("scrub").setAttribute("aria-valuetext",$("position").textContent);
 $("graph").replaceChildren();$("timeline").replaceChildren();
 put("ref","");
 add($("graph"),"strong","Case #"+current.incident_id);
 for(const [i,e] of events.entries()){
  const inspect=()=>put("ref",e.ref+"\n"+e.source+" · "+(e.linked?"Analyst link":"Related context")+" · "+(e.outcome||"unknown"));
  if(i>=events.length-12)add($("graph"),"button",(e.linked?"Linked ":"Related ")+(i+1),inspect);
  const line=add($("timeline"),"div","");line.className="trace";
  add(line,"small",new Date(e.observed*1000).toISOString()+" · "+e.source+" ");
  add(line,"button",human(e.kind||"Unclassified event"),inspect);
 }
 if(!current.timeline.length)add($("timeline"),"p","No ordered events are linked.");
 if(current.unresolved_time.length)add($("timeline"),"p",current.unresolved_time.length+" unresolved timestamps omitted.");
}
function displayEvidence(c){
 put("xai","");
 if(c.model_evidence){
  const x=c.model_evidence;
  if(x.input_quality?.needs_check){
   const q=x.input_quality;
   add($("xai"),"p",q.observed+" of "+q.expected+" measurements supplied. "+q.warning);
  }
  add($("xai"),"small",x.scope+" · "+human(x.method));
  if(x.verified){
   add($("xai"),"p",x.scope+" score verified · "+x.units+". Signed effects explain this stage only.");
   if(x.limitation)add($("xai"),"p",x.limitation);
   if(x.reference)add($("xai"),"small","Reference: "+x.reference+" · average coalition error "+percent(x.coalition_mae)+". Group effects depend on the reference.");
   for(const f of x.features)add($("xai"),"div",f.feature+"  "+(f.contribution>0?"+":"")+f.contribution.toPrecision(4));
   add($("xai"),"small","Base "+x.base.toPrecision(4)+" · remaining effects "+x.remainder.toPrecision(4)+" · total "+x.total.toPrecision(4)+". Model associations do not establish cause.");
  }else if(x.verified===false)add($("xai"),"p","Specialist explanation unavailable. Check the underlying evidence.");
  else add($("xai"),"p",x.features.map(item=>item.feature).join(" · "));
 }
}
async function show(id){
 const request=++ticket;
 clearInterval(timer);
 const c=await api("/incidents/"+id+"/report?criticality="+$("tier").value);
 if(request!==ticket)return;
 if(current?.incident_id!==id){$("note").value="";clearPreview()}
 if(current?.incident_id!==id)$("dialogue").replaceChildren();
 put("chatCase","Case #"+id+" · "+c.prediction.predicted_attack+" · "+c.linked.length+" linked events");
 current=c;put("activeCase","#"+id+" · "+c.prediction.predicted_attack);$("empty").hidden=true;queue();$("details").hidden=false;
 put("number","Incident #"+id);put("status",human(c.status));put("title",c.prediction.predicted_attack);
 put("summary",c.executive_summary+" "+c.recommendation);put("risk",c.triage.score+" / 100 · "+c.triage.band);
 $("bar").value=c.triage.score;put("score",percent(c.prediction.confidence));
 put("points",Object.entries(c.triage.points).map(([k,v])=>k+" +"+v).join(" · "));
 put("sensitivity","Holding all other policy points fixed");
 for(const [factor,band] of Object.entries(c.triage.without))add($("sensitivity"),"div","Without "+factor+" → "+band);
 put("related","");
 if(c.findings?.length || c.story.success_refs.length)add($("related"),"p",c.story.limitation);
 for(const prior of c.related_cases)add($("related"),"button","Related #"+prior.id+" · "+prior.predicted_attack,()=>show(prior.id));
 if(c.entities.length){
  const details=add($("related"),"details","");
  add(details,"summary","Entity history · "+c.entities.length+" linked observations of entities");
  for(const e of c.entities)add(details,"p",human(e.category)+" · "+e.identity+" · "+e.event_count+" observed · "+e.suspicious_count+" flagged · "+(e.baseline_ready?percent(e.deviation)+" novel fields":"insufficient baseline"));
 }
 for(const finding of c.findings)add($("related"),"p",finding.summary+" · "+finding.evidence.length+" events. Alternative: "+finding.alternative);
 for(const signal of c.novelty)add($("related"),"p","New values for "+signal.category+" · "+signal.novel_fields.join(", "));
 for(const ref of c.unresolved_time)add($("related"),"small","Time unresolved · "+ref);
 put("mitre",c.attack_candidates.length?"ATT&CK candidates":"No supported ATT&CK mapping");
 for(const t of c.attack_candidates){
  const link=add($("mitre"),"a",t.id+" · "+t.name+" (v"+t.version+")");
  link.href=t.source;link.target="_blank";link.rel="noreferrer";link.style.display="block";
 }
 put("intel",c.indicators.map(i=>(i.value||"Indicator")+" · "+i.verdict+" · "+(i.source||i.state)).join(" / "));
 displayEvidence(c);
 drawNetwork(c);timeline(c.timeline.length);put("answer",c.findings.map(x=>x.summary).join(" · ")||"No corroborating finding yet.");
 $("history").replaceChildren();
 for(const entry of c.history)add($("history"),"p",entry.created_at+" UTC · "+(entry.actor||"unknown")+" · "+entry.action+" · "+[entry.next_status,entry.notes,entry.evidence_ref,entry.assessment?.summary].filter(Boolean).join(" / "));
}
for(const [q,label] of Object.entries({why:"Why flagged?",contrast:"Why this family?",alternatives:"Other explanations",next:"Next check",status:"Status",history:"Prior cases",indicators:"Indicators",outlook:"Event outlook",changes:"What changed?"})){
 add($("questions"),"button",label,async()=>{
  const c=current;
  const a=await api("/incidents/"+c.incident_id+"/answer?question="+q);
  if(current!==c)return;
  put("answer",a.answer||a.recommendation||a.answers.map(item=>item.text+" · "+item.evidence.map(x=>x.slice(0,10)).join(", ")).join("\n")||"Insufficient linked evidence.");
 });
}
$("refresh").onclick=()=>run(()=>refresh());
$("filter").oninput=queue;
$("tier").onchange=()=>current&&run(()=>show(current.incident_id));
$("replay").onclick=()=>{
 if(!current?.timeline.length)return;
 clearInterval(timer);
 if(matchMedia("(prefers-reduced-motion: reduce)").matches){timeline(current.timeline.length);return}
 let n=0;timeline(n);
 timer=setInterval(()=>{timeline(++n);if(n>=current.timeline.length)clearInterval(timer)},650);
};
$("print").onclick=()=>{if(current){clearInterval(timer);timeline(current.timeline.length);window.print()}};
$("export").onclick=()=>{
 if(!current)return;
 const a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:"application/json"}));
 a.download="case-"+current.incident_id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
let pendingNote=null;
for(const action of ["save","review"])$(action).onclick=()=>run(async()=>{
 const text=$("note").value.trim(),id=current.incident_id;
 if(!text)throw Error("Add a rationale before saving.");
 $(action).disabled=true;
 try{
  if(action==="save"){
   const kind=$("kind").value;
   if(pendingNote?.id!==id || pendingNote.kind!==kind || pendingNote.text!==text)
    pendingNote={id,kind,text,key:crypto.randomUUID()};
   await api("/incidents/"+id+"/notes","POST",{kind,text,request_id:pendingNote.key});
   pendingNote=null;
  }
  else await api("/incidents/"+id+"/status","PUT",{status:$("decision").value,analyst_notes:text});
  if(id===current?.incident_id && $("note").value.trim()===text){$("note").value="";await refresh(id)}
 }finally{$(action).disabled=false}
});
$("sampleRun").onclick=()=>run(async()=>{
 const button=$("sampleRun");
 button.disabled=true;
 put("sampleResult","Scoring the bundled flow…");
 try{
  const response=await fetch("/console/flow-template.csv");
  if(!response.ok)throw Error("Sample unavailable.");
  const body=new FormData();
  body.append("file",await response.blob(),"sample.csv");
  const output=await api("/predict","POST",body);
  const row=output.results[0];
  put("sampleResult",human(row.predicted_family)+" · "+human(row.predicted_attack)+" · Family confidence "+percent(row.stage1_confidence)+". This is a synthetic input, not proof of an incident.");
  await refresh();
 }catch(error){put("sampleResult","Sample unavailable. "+error.message)}
 finally{button.disabled=false}
});
function displayFlows(output){
 const rows=output.results;
 const picker=$("flowChoice");
 const family=row=>row.predicted_family==="Infilteration"?"Infiltration":human(row.predicted_family);
 picker.replaceChildren();
 $("flowPicker").hidden=rows.length===1;
 if(rows.length>1)rows.forEach((r,i)=>picker.add(new Option(
  (i+1)+" · "+family(r)+(r.input_quality?.needs_check?" · Check inputs":r.review_required?" · Review":""),String(i))));
 put("flowTotals",rows.length+" scored · "+output.benign_records+" benign · "+output.review_required+" marked for review · "+output.incidents_created+" new incidents");
 function inspect(){
  const index=Number(picker.value)||0;
  const row=rows[index], id=row.incident?.incident_id, q=row.input_quality;
  const benign=row.predicted_family==="Benign";
  put("flowHeading","Record "+(index+1)+" · "+family(row));
  put("flowScore","Family confidence "+percent(row.stage1_confidence)+" · Risk "+human(row.risk_level));
  put("flowMeaning",(benign?"The model favored Benign, but it can still miss threats. ":
    "Possible attack: "+human(row.predicted_attack)+". Verify it against the original activity. ")+
    "Confidence measures the model’s preference for a category, not the chance of harm.");
  const warning=[q?.needs_check?q.observed+" of "+q.expected+" measurements supplied. "+q.warning+" Compare with the template and re-export the original measurements.":"",
    row.review_required?"The model flagged uncertainty. Check the source and timing before deciding.":""].filter(Boolean).join(" ");
  $("flowWarning").hidden=!warning;put("flowWarning",warning);
  put("flowLink",id?"This record links to incident #"+id+". Review its evidence before exporting a case report.":
   "No incident is linked to this record. Any open case and its report are separate.");
  const demo=synthetic&&cases.some(c=>c.id===3);
  put("flowAction",id?"Investigate #"+id+" →":q?.needs_check?"Check file format →":demo?"Try the separate guided case →":"See model health →");
  $("flowAction").onclick=()=>run(async()=>{
   if(id){await show(id);if(current?.incident_id===id)navigate("evidence")}
   else if(q?.needs_check)navigate("help");
   else if(demo)await startTour();
   else navigate("models");
  });
 }
 picker.onchange=inspect;
 inspect();
 $("flowResult").hidden=false;
 $("quick").hidden=true;
 if(view==="ingest")$("flowResult").focus();
}
$("csv").onchange=()=>run(async()=>{
 if(!$("csv").files.length)return;
 const data=new FormData();data.append("file",$("csv").files[0]);$("csv").value="";
 $("csv").disabled=true;
 $("flowResult").hidden=true;
 $("quick").hidden=false;
 put("notice","Checking the upload…");
 try{
  const output=await api($("requireComplete").checked?"/predict?require_complete=true":"/predict","POST",data);
  const n=output.total_records;
  put("notice",n+(n===1?" record":" records")+" analyzed · "+output.incidents_created+" new incidents"+(output.input_quality?.warning?" · "+output.input_quality.warning:""));
  displayFlows(output);
  try{await refresh(output.results.find(r=>r.incident?.incident_id)?.incident.incident_id)}
  catch{put("notice","Scoring finished. Case refresh failed. Reload the case list before acting.")}
 }finally{$("csv").disabled=false}
});
$("snapshot").onclick=()=>run(async()=>{
 const id=current.incident_id;
 await api("/incidents/"+id+"/assessment?criticality="+$("tier").value,"POST");
 if(current.incident_id===id)await show(id);
});
let staged=[];
function clearPreview(){
 staged=[];$("preview").hidden=true;$("events").value="";
 $("eventChoice").replaceChildren();put("eventText","");
}
function inspect(){
 const e=staged[Number($("eventChoice").value)];
 put("eventText",JSON.stringify(Object.fromEntries(Object.entries(e).filter(([k])=>k!=="raw_event")),null,2));
}
$("cancel").onclick=clearPreview;
$("eventChoice").onchange=inspect;
$("events").onchange=()=>run(async()=>{
 const file=$("events").files[0],id=current.incident_id;
 clearPreview();
 if(!file)return;
 if(file.size>2000000)throw Error("Select a file up to 2 MB.");
 const format=$("format").value;
 let values;
 if(format==="json")values=JSON.parse(await file.text());
 else{
  const params=new URLSearchParams();
  for(const key of ["zone","year"])if($(key).value.trim())params.set(key,$(key).value.trim());
  const body=new FormData();body.append("file",file);
  const parsed=await api("/evidence/preview/"+format+"?"+params,"POST",body);
  values=parsed.events;
  if(parsed.unresolved)put("notice",parsed.unresolved+" events lack reliable time. Confirm source timezone and year.");
 }
 if(id!==current.incident_id)return;
 if(!Array.isArray(values)||!values.length||values.length>500||values.some(v=>!v?.event_id||!v.source_type||!v.log_source))
  throw Error("Provide 1 to 500 normalized events with event_id, source_type and log_source.");
 staged=values;
 staged.forEach((e,i)=>{add($("eventChoice"),"option",e.source_type+" · "+e.event_id+" · "+(e.timestamp||"No time")).value=String(i)});
 $("preview").hidden=false;inspect();
});
$("link").onclick=()=>run(async()=>{
 const id=current.incident_id;
 const event={...staged[Number($("eventChoice").value)]};
 delete event.raw_event;
 $("link").disabled=true;
 try{
  const saved=await api("/evidence/","POST",[event]);
  const ref=saved.references[0];
  await api("/incidents/"+id+"/evidence/"+ref,"POST");
  if(id===current.incident_id){clearPreview();await show(id)}
  put("notice","Evidence linked to case #"+id);
 }finally{$("link").disabled=false}
});
function comparison(summary){
 const menu=$("experiment"),prior=menu.value;
 menu.replaceChildren();
 put("serving",summary.serving+" · "+summary.fallback);
 for(const [id,e] of Object.entries(summary.experiments).reverse()){
  add(menu,"option",e.labels+" labels · "+e.test_rows+" test rows").value=id;
 }
 if(prior&&summary.experiments[prior])menu.value=prior;
 menu.onchange=()=>{
  const e=summary.experiments[menu.value],box=$("scores");
  box.replaceChildren();
  add(box,"p","Validation choice: "+e.validation_choice.toUpperCase()+". "+e.promotion_blockers.join(" · "));
  put("benchBars","Test macro F1 · attack labels");
  for(const [key,row] of Object.entries(e.rows)){
   const div=add($("benchBars"),"div","");div.className="benchRow";add(div,"span",key.toUpperCase());
   const meter=add(div,"progress","");meter.value=row.test_f1;meter.max=1;meter.setAttribute("aria-label",key+" test macro F1");
   add(div,"span",row.test_f1.toFixed(3));
  }
  const table=add(box,"table","");table.style.width="100%";
  const row=add(table,"tr","");
  for(const key of ["Model","Validation","Test","Family","ms/row"])add(row,"th",key).scope="col";
  for(const [model,r] of Object.entries(e.rows)){
   const tr=add(table,"tr","");
   for(const val of [model.toUpperCase(),r.validation_f1.toFixed(3),r.test_f1.toFixed(3),r.family_f1.toFixed(3),r.latency_ms.toFixed(3)])
    add(tr,"td",val).style.textAlign="center";
  }
  add(box,"small","Diagnostic attack F1 · "+Object.entries(e.diagnostics).map(([k,v])=>human(k)+" "+v.toFixed(3)).join(" · "));
  for(const [model,r] of Object.entries(e.anomaly))
   add(box,"div",model+" · recall "+percent(r.recall)+" · false positive rate "+percent(r.fpr));
 };
 menu.onchange();
}

$("brief").onclick=()=>{
 if(current)window.location.assign("/incidents/"+current.incident_id+"/brief.pdf?criticality="+$("tier").value);
};
function drawNetwork(c){
 const root=$("network");root.replaceChildren();
 const refs=c.linked.slice(-6);
 if(!refs.length){put("network","Link an event to build the graph.");return}
 const items=c.entities.filter(e=>refs.includes(e.ref));
 const identities=[...new Set(items.map(e=>e.category+" · "+e.identity))].slice(0,9);
 const height=66+50*Math.max(identities.length,refs.length);
 const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
 svg.setAttribute("viewBox","0 0 740 "+height);
 svg.style.cssText="display:block;min-width:650px;width:100%";
 root.append(svg);
 function element(tag,attrs,parent=svg){
  const el=document.createElementNS(svg.namespaceURI,tag);
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
  parent.append(el);return el;
 }
 function caption(x,y,text){
  element("text",{x,y,fill:"#95b5c4","font-size":12}).textContent=text;
 }
 caption(18,24,"Case");caption(213,24,"Latest links ("+refs.length+"/"+c.linked.length+")");
 caption(465,24,"Shared entities · select to inspect");
 const y=(i,len)=>45+(height-54)*(i+.5)/len;
 const edges=[];
 function edge(x1,y1,x2,y2,ref,key){
  const mid=(x1+x2)/2;
  const path=element("path",{d:"M"+x1+" "+y1+" C"+mid+" "+y1+" "+mid+" "+y2+" "+x2+" "+y2,
    stroke:"#8d8bea",fill:"none","stroke-width":1.6});
  edges.push({path,ref,key});
 }
 for(const [i,ref] of refs.entries()){
  const cy=y(i,refs.length);
  edge(146,y(0,1),213,cy,ref,null);
  for(const item of items.filter(e=>e.ref===ref)){
   const key=item.category+" · "+item.identity;
   const index=identities.indexOf(key);
   if(index!==-1)edge(379,cy,465,y(index,identities.length),ref,key);
  }
 }
 function node(x,cy,width,title,description,select){
  const g=element("g",{role:"button",tabindex:0,"aria-label":title,style:"cursor:pointer"});
  element("rect",{x,y:cy-17,width,height:34,rx:8,fill:"#182d50",stroke:"#6993bf"},g);
  const limit=Math.floor(width/8)-2;
  element("text",{x:x+10,y:cy+5,fill:"#e7fcf9","font-size":13},g).textContent=title.length>limit?title.slice(0,limit-1)+"…":title;
  function inspect(){
   put("ref",description);
   for(const item of edges)item.path.setAttribute("stroke",select(item)?"#53efde":"#426375");
  }
  g.onclick=inspect;
  g.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();inspect()}};
 }
 node(18,y(0,1),128,"Case #"+c.incident_id,"Linked observations: "+c.linked.length,()=>true);
 refs.forEach((ref,i)=>node(213,y(i,refs.length),166,ref.slice(0,12),"Linked observation "+ref,e=>e.ref===ref));
 identities.forEach((key,i)=>node(465,y(i,identities.length),254,key,key,e=>e.key===key));
}

const screens={help:"Help Academy",copilot:"Case copilot",welcome:"Start here",home:"Security overview",cases:"Incident investigation",ingest:"Ingest & replay",evidence:"Evidence & ATT&CK",models:"Model health & benchmarks",reports:"Case reports"};
const helpPages={
 copilot:["Ask about the selected incident in everyday language.","A warning may have an innocent explanation. Ask what is unknown, then check the linked records.","evidence"],
 home:["See which cases need attention first.","A high priority is a reason to check sooner. Choose a case to see what triggered it.","cases"],
 cases:["Choose an incident, review the warning and record your decision.","A password typo can look suspicious. Compare the warning with linked activity before marking it harmless.","evidence"],
 evidence:["Follow the timeline and select a connection to see which events belong together.","A shared address may represent several people. Check the timestamps and account before drawing conclusions.","cases"],
 ingest:["Bring in authorized records or replay an example.","A network summary can be classified. A sign-in log adds context. Preview the fields before linking records.","cases"],
 models:["See how often the detector made mistakes in past tests.","A model may miss rare threats even with high overall accuracy. Compare results from the same test set.","home"],
 reports:["Save the findings for the next person reviewing this case.","A short PDF explains the decision. Keep the full JSON record for a detailed review. Store both privately.","home"]
};
function fold(closed){
 $("rail").hidden=closed;document.body.classList.toggle("collapsed",closed);
 $("menu").setAttribute("aria-expanded",String(!closed));
}
$("menu").onclick=()=>fold(!$("rail").hidden);
const narrow=matchMedia("(max-width:1040px)");
fold(narrow.matches);narrow.onchange=()=>fold(narrow.matches);
function route(){const key=location.hash.slice(1);return Object.hasOwn(screens,key)?key:"welcome"}
window.addEventListener("hashchange",()=>{if(view!==route()){endTour();navigate(route(),true,false)}});
let view=route(),guideStep=-1,synthetic=false;
function navigate(name,focus=true,push=true){
 if(!Object.hasOwn(screens,name))return;
 if(view!==name&&push)history.pushState(null,"","#"+name);
 view=name;
 document.title=screens[name]+" · SentriX";
 if(narrow.matches&&focus)fold(true);
 $("words").open=false;
 if(helpPages[name]){
  const [intro,why,next]=helpPages[name];put("purpose",intro);put("why",why);
  $("pageHelp").querySelector("details").open=false;
  put("forward","Go to "+screens[next]+" →");$("forward").onclick=()=>{endTour();navigate(next)};
 }
 put("heading",screens[name]);
 for(const el of document.querySelectorAll("[data-section]")){
  el.hidden=!el.dataset.section.split(" ").includes(name);
  el.classList.toggle("viewIn",!el.hidden);
 }
 for(const b of document.querySelectorAll("[data-nav]")){
  if(b.dataset.nav===name)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
 }
 $("empty").hidden=!!current||["help","welcome","home","models","ingest"].includes(view);
 if(focus){$("heading").focus({preventScroll:true});window.scrollTo(0,0)}
}
for(const b of document.querySelectorAll("[data-nav],[data-go]"))b.onclick=()=>{endTour();navigate(b.dataset.nav||b.dataset.go)};
const tones={CRITICAL:"#ff7794",HIGH:"#ffb869",MEDIUM:"#b49cff",LOW:"#59e3cd",UNKNOWN:"#9db3cc"};
function overview(data){
 synthetic=data.synthetic;
 const count=key=>cases.filter(c=>c.status===key).length;
 put("openCount",count("OPEN"));put("workingCount",count("INVESTIGATING"));
 put("closedCount",count("FALSE_POSITIVE")+count("RESOLVED"));
 put("highCount",cases.filter(c=>["HIGH","CRITICAL"].includes(c.risk_level)).length);
 put("total",cases.length);
 put("sync","Refreshed "+new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"}));
 put("access",human(data.role)+" access");
 $("readOnly").hidden=data.role!=="viewer";
 $("chat").hidden=$("prompts").hidden=data.role==="viewer";
 $("viewerHelp").hidden=data.role!=="viewer";
 $("legend").replaceChildren();let edge=0;const parts=[];
 for(const [k,color] of Object.entries(tones)){
  const n=cases.filter(c=>(Object.hasOwn(tones,c.risk_level)?c.risk_level:"UNKNOWN")===k).length;
  if(!n&&k==="UNKNOWN")continue;
  const row=add($("legend"),"div","");
  const icon=add(row,"i","");icon.className="dot";icon.style.setProperty("--tone",color);
  add(row,"span",k[0]+k.slice(1).toLowerCase());add(row,"strong",n);
  const next=edge+n/Math.max(1,cases.length)*360;
  if(n)parts.push(color+" "+edge+"deg "+next+"deg");edge=next;
 }
 $("ring").style.background=parts.length?"conic-gradient("+parts.join(",")+")":"#263653";
 const demo=synthetic&&cases.some(c=>c.id===3);
 $("tour").hidden=!demo;
 put("heroLabel",demo?"Guided replay   /   Case 03":"Analyst workspace");
 put("heroTitle",demo?"Investigate a suspicious sign-in":cases.length?"Review your incident queue":"Start with a network capture");
 put("heroText",demo?"Four failed SSH sign-ins. Then a success. Follow the evidence and decide what to verify before closing the case. This is a synthetic example.":"Review the latest saved cases and their model evidence. The queue updates on refresh or after analysis.");
 put("begin",demo?"Start guided case →":cases.length?"Open incidents →":"Open ingest →");
 $("begin").onclick=()=>run(async()=>{if(demo)await startTour();else navigate(cases.length?"cases":"ingest")});
 $("launch").disabled=false;put("launch",$("begin").textContent);$("launch").onclick=()=>$("begin").click();
 $("quick").replaceChildren();
 if(demo)add($("quick"),"button","Replay the sample investigation",startTour);
 navigate(view,false);
}
const steps=[
 ["evidence","Follow the sign-ins","Watch the timeline or drag the slider. The successful login is linked directly. Earlier events share context. Select a graph node to inspect it.","Check alternatives"],
 ["cases","Consider another explanation","Use Other explanations below. A saved password can cause repeated failures. The confidence score alone cannot confirm a compromise.","Review the case"],
 ["cases","Record your reasoning","In the analyst notebook, add a note or save an assessment. Change the asset tier to see what changes priority. The detector score stays fixed.","Open reports"],
 ["reports","Keep a record","Use Download PDF for a short brief or Export JSON for the full case. This temporary session clears on shutdown.","Finish guide"]
];
function endTour(){guideStep=-1;$("guide").hidden=true}
async function startTour(){
 if(!synthetic)return;
 await show(3);guideStep=0;renderStep();
}
function renderStep(){
 if(guideStep>=steps.length){endTour();navigate("home");return}
 const [page,title,text,next]=steps[guideStep];
 navigate(page);$("guide").hidden=false;put("stepNo","Guided case   /   "+(guideStep+1)+" of "+steps.length);
 put("stepName",title);put("stepText",text);put("nextStep",next);
 if(guideStep===0)$("replay").click();
 if(guideStep===1)$("questions").children[2].click();
 const target=[$("scrub"),$("questions"),$("history"),$("brief")][guideStep];

 target.closest("article").before($("guide"));
 $("guide").scrollIntoView({block:"start"});
}
$("exitGuide").onclick=()=>{endTour();navigate(view)};
$("nextStep").onclick=()=>{guideStep++;renderStep()};
$("tour").onclick=()=>run(startTour);
$("scrub").oninput=()=>{clearInterval(timer);timeline(Number($("scrub").value))};
navigate(route(),false,false);
run(()=>refresh());

for(const prompt of ["Why was this flagged?","Could this be a mistake?","What should I check next?"]){
 add($("prompts"),"button",prompt,()=>{$("query").value=prompt;$("chat").requestSubmit()});
}
$("chat").onsubmit=e=>{
 e.preventDefault();
 if(!current){put("notice","Select an incident first.");return}
 if($("ask").disabled)return;
 const id=current.incident_id,question=$("query").value.trim();
 $("ask").disabled=true;
 run(async()=>{
  try{
   const answer=await api("/incidents/"+id+"/copilot","POST",{question});
   if(current?.incident_id!==id)return;
   const log=$("dialogue");
   while(log.children.length>=6)log.firstElementChild.remove();
   const turn=add(log,"article","");
   add(turn,"h3",question);add(turn,"small",answer.mode);add(turn,"p",answer.text);
   if(answer.followup)add(turn,"p","Suggested question · "+answer.followup);
   for(const ref of answer.citations)add(turn,"p","Evidence · "+ref);
   $("query").value="";
  }finally{$("ask").disabled=false}
 });
};

const lessons=[
 ["First 30 seconds","Select Start guided case on the welcome page. Move the timeline to compare four failures with a later success. Ask what else could explain this. Save your review before exporting.","The sample is synthetic. No login is needed for the temporary loopback demo. Closing the launcher clears its case database.","welcome"],
 ["Flow CSV · run the detector","Download the synthetic flow, then use Choose flow CSV. A row represents a network conversation. The example tests the format only. It has no known attack label.","UTF-8 .csv with unique headers. Use all 78 numeric fields in the downloaded header. At least one recognized finite value per row is required. Missing columns become zero. Invalid values use column medians then zero. Extra fields and Timestamp are ignored by inference. Do not rely on incomplete rows. Limit 2,000 rows and 256 columns. Keep the whole request below 8 MiB.","ingest","synthetic-flow.csv"],
 ["Can I trust a prediction?","A high score can still be wrong. A Benign result can miss a threat. Model health shows how predictions change over time.","For an input warning, compare the file with the 78-column template. Re-export missing measurements from the original source instead of guessing zeros. Even a complete file can use different units. For suspected infiltration, check a separate device log for the same time and host before escalating.","models"],
 ["Read a prediction","Family names a broad threat. The specific prediction is a narrower guess. Confidence is how strongly the detector favors it. Risk is a review priority.","An alert is not a confirmed compromise. Compare the evidence and alternative explanations. A high score can still be wrong. The incident queue contains saved incidents, not every uploaded row.","cases"],
 ["Link a log safely","Choose an incident first. Under Link evidence, select the format, choose Inspect events and check the preview. Save and link only the intended observation.","Use UTF-8 text up to 2 MB, 1,000 newlines and 500 events. Provide the original timezone and year for undated local timestamps. Unresolved times can prevent reliable ordering. Remove sensitive data before importing.","evidence"],
 ["SecurityEvent JSON","Use a JSON array. Each item needs event_id, source_type and log_source. Include an unambiguous timestamp to order it.","Use unique synthetic IDs. An event may supply context even when no prediction is available.","evidence","event.json",'[{"event_id":"example-1","source_type":"linux","log_source":"auth.log","timestamp":"2026-01-10T09:07:00Z","event_type":"authentication_success","hostname":"lab","username":"demo","status":"SUCCESS"}]'],
 ["Linux auth","Use a syslog line with month, day, time, host, process and message. For this example enter UTC and 2026.","One event per line. Use Linux auth in the format menu.","evidence","auth.log","Jan 10 09:00:00 lab sshd[42]: Failed password for demo from 192.0.2.17 port 2200 ssh2"],
 ["Windows text","Export text rather than uploading a binary EVTX file.","Separate timestamp, hostname, event ID, username, source IP and message with vertical bars.","evidence","security.log","2026-01-10T09:00:00Z|lab|4625|demo|192.0.2.17|Logon failed"],
 ["Firewall","Choose Firewall to inspect a blocked or allowed connection.","Separate timestamp, hostname, action, protocol, source IP, source port, destination IP, destination port and message with vertical bars.","evidence","firewall.log","2026-01-10T09:00:00Z|lab|BLOCKED|TCP|192.0.2.17|44000|192.0.2.20|443|Lab policy"],
 ["Network CSV · evidence only","Choose Network CSV under Link evidence. Address and port metadata helps investigate a case. This is separate from classifier input.","Use these column names for the example. Time and endpoint identities help connect observations.","evidence","network.csv","Timestamp,Source IP,Destination IP,Source Port,Destination Port,Protocol\n2026-01-10T09:00:00Z,192.0.2.17,192.0.2.20,44000,443,6"],
 ["Zeek HTTP, DNS and connections","Use a tab-separated #fields header and matching rows. HTTP records add context only.","Use epoch seconds, uid and endpoint fields. For HTTP include method and status_code. DNS uses query and rcode_name. Connection logs use proto, service, duration, orig_bytes, resp_bytes and conn_state.","evidence","http.log","#fields\tts\tuid\tid.orig_h\tid.orig_p\tid.resp_h\tid.resp_p\tmethod\thost\tstatus_code\n1768035600\tC1\t192.0.2.17\t44000\t192.0.2.20\t80\tGET\tlab.example\t200"],
 ["Ask Copilot","Select a case and ask ‘Could this be a mistake?’ or ‘What should I check next?’ Compare each reference with the linked evidence.","The reply label indicates whether AI was used. Missing links mean there is too little evidence. Never paste credentials or identifying details. Copilot cannot take response actions.","copilot"],
 ["Analyst feedback and reports","Use Analyst notebook to record what you verified. Mark a false positive only when you have evidence the warning was mistaken. Then open Reports.","A review records a decision. It does not retrain the detector. PDF gives a short brief. JSON includes history and references. Protect both as incident records.","reports"],
 ["Model health and drift","Open the evaluation selector to compare test results. Check the split before comparing scores.","Macro F1 gives each class equal weight. Drift indicates a shift in predictions across batches. Two different uploads are needed. A change alone does not establish an attack.","models"],
 ["Login, access and troubleshooting","The local synthetic demo uses no credentials. Private staging uses assigned accounts. Viewers can read reports. Analysts can submit data, ask questions and review cases. Admins can also access metrics.","401 means authentication is missing. 403 means check your role or origin. For 413 reduce the upload. For 422 check the exact example and encoding. If an old launcher returns 404 for new features, restart the ONNX launcher.","home"]
];
for(const [title,intro,body,page,file,sample] of lessons){
 const el=add($("lessons"),"article","");
 add(el,"h3",title);add(el,"p",intro);
 const more=add(el,"details","");add(more,"summary","Instructions and example");add(more,"p",body);
 if(sample)add(more,"pre",sample);
 if(file){
  const a=add(el,"a","Download "+file);a.className="btn";a.download=file;
  a.href=sample?URL.createObjectURL(new Blob([sample+"\n"],{type:"text/plain"})):"/console/flow-template.csv";
 }
 add(el,"button","Open "+screens[page],()=>{endTour();navigate(page)});
}
$("findHelp").oninput=()=>{
 const q=$("findHelp").value.trim().toLowerCase();let n=0;
 for(const item of $("lessons").children){item.hidden=!item.textContent.toLowerCase().includes(q);if(!item.hidden)n++}
 put("hits",n?n+" topics":"Try a shorter term such as CSV or risk.");
};
$("findHelp").oninput();
