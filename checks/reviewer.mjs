import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const root='https://imagica14.github.io/SentriX-AI/lab/';
const browser=await chromium.launch({channel:'chrome'});
const errors=[];
try{
 const context=await browser.newContext({acceptDownloads:true});
 context.on('request',r=>{
  const u=new URL(r.url());
  if(r.method()!=='GET'||!(u.origin==='https://imagica14.github.io'||u.hostname==='huggingface.co'||u.hostname.endsWith('.hf.co')||u.protocol==='blob:'))errors.push('Unexpected request');
 });
 const p=await context.newPage();
 p.on('pageerror',e=>errors.push(e.name));
 const response=await p.goto(root);
 assert.equal(response.status(),200);
 for(const [idx,score] of ['85.66%','0.91%','99.97%'].entries()){
  await p.setViewportSize({width:idx===1?390:1366,height:850});
  await p.selectOption('#case',{index:idx});
  await p.locator('#run').focus();
  await p.keyboard.press('Enter');
  await p.locator('#copilot').waitFor();
  assert.equal(await p.innerText('#score'),score);
  await p.selectOption('#topic',{index:idx});
  await p.click('#ask');
  await p.locator('#ask:enabled').waitFor({timeout:215000});
  const answer=await p.innerText('#answer');
  console.log(score,answer,await p.innerText('#proof'));
  assert.match(answer,[/4 .*\[E1\].*8 seconds \[E2\]/,/0\.91% \[M1\].*\[E1, E2\]/,/\[E1\].*\(3\).*\[E3\]/][idx]);
  assert.match(await p.innerText('#proof'),/generated tokens/);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const download=p.waitForEvent('download');
  await p.click('#save');
  const text=await readFile(await (await download).path(),'utf8');
  assert(text.includes(answer)&&text.includes(score)&&text.includes('Unknown:'));
 }
 const other=await browser.newContext();
 await other.route('https://huggingface.co/**',r=>r.abort());
 const tab=await other.newPage();
 await tab.goto(root);
 assert.equal(await tab.innerText('#score'),'Ready');
 await tab.click('#run');
 await tab.click('#ask');
 await tab.locator('#ask:enabled').waitFor({timeout:25000});
 assert.match(await tab.innerText('#answer'),/unavailable/);
 assert.deepEqual(errors,[]);
 console.log('Isolated context and blocked download passed');
}finally{await browser.close()}
