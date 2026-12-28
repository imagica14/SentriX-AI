import {load,generate} from './engine.mjs';
const revision='12fd25f77366fa6b3b4b768ec3050bf629380bac';
const files={
 'tokenizer.json':[2104556,'9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c'],
 'tokenizer_config.json':[3764,'4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df'],
 'onnx/model_quantized.onnx':[137147981,'ecc1a19eece6494e2963cf74f78ace35916e8d0b803168ddd41db00979f18e39']
};
async function get(file){
 const [size,hash]=files[file];
 const r=await fetch('https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/'+revision+'/'+file,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(150000)});
 if(!r.ok)throw Error('Download failed');
 const buffer=new Uint8Array(size),reader=r.body.getReader();
 let count=0,percent=0;
 while(true){
  const {done,value}=await reader.read();
  if(done)break;
  buffer.set(value,count); count+=value.length;
  if(size>10000000 && Math.floor(count*20/size)>percent){
   percent=Math.floor(count*20/size);
   self.postMessage({status:'Downloading model · '+percent*5+'%'});
  }
 }
 const sum=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),n=>n.toString(16).padStart(2,'0')).join('');
 if(count!==size||sum!==hash)throw Error('Integrity check failed');
 return buffer;
}
let ready=false;
self.onmessage=async ({data})=>{
 try{
  if(!ready){await load(get);ready=true}
  self.postMessage({status:'Composing with verified evidence…'});
  const result=await generate(data);
  self.postMessage({result});
 }catch(e){self.postMessage({error:'Local AI unavailable. Check model access, browser support and available memory. No answer was generated.'})}
};
