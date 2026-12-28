"use strict";
const el=id=>document.getElementById(id);
const choices=[...document.querySelectorAll(".choices button")];
const responses=[
 ["A breach is still a hypothesis.","Four failures followed by success deserve attention. Those observations alone cannot identify the person who signed in. Verify with the owner through a trusted channel."],
 ["Good call. Check who signed in.","Ask the account owner whether they recognize the time and device. Compare their answer with independent sign-in records before escalating or closing."],
 ["What if the fifth attempt wasn’t theirs?","A typo is plausible. An unauthorized sign-in is also possible. Verify the time and device with the owner before closing."]];
let position=1,timer=null;
function stop(){clearInterval(timer);timer=null;el("play").textContent=position===5?"Replay again":"Replay events →"}
function show(n){
 position=n;el("scrub").value=n;el("count").textContent=n+" / 5";
 [...el("track").children].forEach((b,i)=>{b.classList.toggle("seen",i<n);b.setAttribute("aria-pressed",String(i+1===n))});
 el("event").textContent="E"+n+"   ·   09:0"+(n-1)+" UTC   /   "+(n===5?"Success":"Failed")+"\nDemo operator   →   Lab gateway";
 el("review").hidden=n!==5;
 if(n===5)stop();
 else{
   if(!timer)el("play").textContent="Replay events →";
   el("result").hidden=true;
   choices.forEach(b=>b.removeAttribute("aria-pressed"));
 }
}
for(let n=1;n<=5;n++){const b=document.createElement("button");b.textContent="E"+n;b.onclick=()=>{stop();show(n)};el("track").append(b)}
el("scrub").oninput=e=>{stop();show(Number(e.target.value))};
el("play").onclick=()=>{
 if(timer){stop();return}
 if(position===5)show(1);
 el("play").textContent="Pause";
 timer=setInterval(()=>show(position+1),850);
};
el("skip").onclick=()=>{show(5);el("heading").focus()};
choices.forEach((button,i)=>button.onclick=()=>{
 choices.forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
 el("result").hidden=false;el("verdict").textContent=responses[i][0];el("reason").textContent=responses[i][1];
});
el("save").onclick=()=>{
 const choice=choices.find(b=>b.getAttribute("aria-pressed")==="true");
 const body=["SentriX | Synthetic exercise","E1–E4 09:00–09:03 UTC · Four failed attempts","E5 09:04 UTC · Successful sign-in","Identity and authorization unknown.","Your choice: "+choice.textContent,el("reason").textContent].join("\n");
 const a=document.createElement("a");a.download="sentrix-exercise.txt";a.href=URL.createObjectURL(new Blob([body],{type:"text/plain"}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
el("reset").onclick=()=>{stop();show(1);el("play").focus()};
show(1);
