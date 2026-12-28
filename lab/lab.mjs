const el=id=>document.getElementById(id);
const cases=[[4,8,2],[1,38,1],[8,3,3]];
let x,score,result,worker,timer,busy=false,ready=false;
function lock(value){
 busy=value;
 for(const id of ['ask','topic','run','case','save'])el(id).disabled=value;
 el('stop').hidden=!value;
 if(!value)clearTimeout(timer);
}
function cancel(text){
 worker?.terminate();worker=null;ready=false;lock(false);
 el('answer').textContent=text;el('ask').textContent='Load AI and answer';
}
function clear(){
 result=null;el('answer').textContent='';el('proof').textContent='';
}
function select(){
 clear();x=cases[el('case').selectedIndex];score=null;
 el('fail').textContent=x[0];el('gap').textContent=x[1]+' seconds';el('devices').textContent=x[2];
 el('copilot').hidden=true;el('score').textContent='Ready';el('bar').value=0;
 el('why').textContent='Run the classifier to see which observations influenced the result.';
}
el('case').onchange=select;select();
el('topic').onchange=clear;
el('stop').onclick=()=>cancel('Cancelled. Model memory released.');
el('run').onclick=async()=>{
 if(busy)return;
 clear();el('run').disabled=el('case').disabled=true;
 try{
  const model=await (await fetch('./retry.json')).json();
  const terms=x.map((v,i)=>v*model.weights[i]);
  const logit=terms.reduce((a,b)=>a+b,model.intercept);
  score=(100/(1+Math.exp(-logit))).toFixed(2);
  el('score').textContent=score+'%';el('bar').value=Number(score);
  el('why').textContent=(logit>=0?'Automation-like':'Human-like')+' pattern at a 50% threshold. More failures and devices push the score up. A longer gap pushes it down. Identity and permission are unknown.';
  el('copilot').hidden=false;
 }catch{el('score').textContent='Unavailable';el('copilot').hidden=true}
 finally{el('run').disabled=el('case').disabled=false}
};
el('ask').onclick=()=>{
 if(!score||busy)return;
 lock(true);clear();
 el('answer').textContent=ready?'Reviewing evidence…':'Downloading and verifying model files…';
 timer=setTimeout(()=>cancel('Timed out. No answer was generated.'),200000);
 try{
  worker??=new Worker('./worker.mjs',{type:'module'});
  worker.onerror=()=>cancel('Browser engine unavailable. No answer was generated.');
  worker.onmessage=({data})=>{
   if(data.error)return cancel(data.error);
   if(data.status){el('answer').textContent=data.status;return}
   lock(false);ready=true;el('ask').textContent='Ask local AI';
   if(!data.result?.text?.includes('[E'))return cancel('Missing citation. Answer withheld.');
   result=data.result.text;
   el('answer').textContent=result;
   el('proof').textContent='SmolLM2 · '+data.result.generated+' generated tokens · '+data.result.choicesMade+' token choices within evidence constraints. Identity remains unknown.';
  };
  worker.postMessage({x,topic:el('topic').selectedIndex,score});
 }catch{cancel('This browser does not support local inference.')}
};
el('save').onclick=()=>{
 if(!score||busy)return;
 const lines=['SentriX | Synthetic reviewer exercise','E1: '+x[0]+' failed attempts before success','E2: '+x[1]+' seconds median gap','E3: '+x[2]+' devices','M1: '+score+'% simulated automation score','Unknown: identity, permission and intent.',result?'SmolLM2 constrained generation | '+el('topic').selectedOptions[0].textContent+'\n'+result:'No AI answer included.','For teaching only. No private detector or real data.'];
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain'}));link.download='sentrix-review.txt';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
