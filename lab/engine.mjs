import * as ort from './lib/ort.wasm.min.mjs';
import {Tokenizer} from './lib/tokenizers.min.mjs';
ort.env.wasm.numThreads=1;
ort.env.wasm.wasmPaths=new URL('lib/',import.meta.url).href;
let model,tokens;
export async function load(get){
 const files=await Promise.all(['tokenizer.json','tokenizer_config.json'].map(async f=>JSON.parse(new TextDecoder().decode(await get(f)))));
 tokens=new Tokenizer(...files);
 model=await ort.InferenceSession.create(await get('onnx/model_quantized.onnx'),{executionProviders:['wasm']});
}
function tensor(values){return new ort.Tensor('int64',BigInt64Array.from(values,BigInt),[1,values.length])}
export async function generate({x,topic,score}){
 const [n,seconds,devices]=x;
 const questions=['What happened?','What influenced the score?','What should I verify next?'];
 const prompt='Sign-in review. E1: '+n+' failures followed by one success. E2: median interval '+seconds+' seconds. E3: '+devices+' device(s). M1: '+score+'% automation score. Identity unknown. '+questions[topic];
 const timing=['The median gap','The median interval','The typical interval between attempts'];
 const history=[n+' failed '+(n===1?'attempt':'attempts'),n+' unsuccessful '+(n===1?'sign-in':'sign-ins')];
 const clauses=[
  [history,[' preceded',' came before'],[' one successful login',' a successful sign-in'],[' [E1]. '],timing,[' was '+seconds+' seconds [E2].']],
  [['The classifier','The model'],[' estimated',' calculated',' returned'],[' an automation score of '+score+'% [M1]. '],history,[' and a median interval of '+seconds+' seconds',' and a '+seconds+'-second median gap'],[' were inputs',' were used by the model'],[' [E1, E2].']],
  [['Check','Verify','Confirm'],[' the successful login',' the sign-in'],[' with the account owner',' through a trusted contact'],[' [E1]. '],['Compare','Review','Check'],[' the device count',' the recorded device total'],[' ('+devices+')'],[' against the owner’s records',' with known devices'],[' [E3].']]
 ][topic];
 const grammar=clauses.map(choices=>choices.map(c=>tokens.encode(c,{add_special_tokens:false}).ids));
 let options=grammar.shift(), choicesMade=0;

 const message='<|im_start|>system\nYou summarize verified evidence in one sentence.<|im_end|>\n<|im_start|>user\n'+prompt+'<|im_end|>\n<|im_start|>assistant\n';
 let ids=tokens.encode(message).ids, total=0, output=[];
 let past={};
 for(const name of model.inputNames.slice(3))past[name]=new ort.Tensor('float32',new Float32Array(),[1,3,0,64]);
 for(let i=0;i<96;i++){
  let positions=ids.map((_,k)=>total+k);
  total+=ids.length;
  const result=await model.run({...past,input_ids:tensor(ids),attention_mask:tensor(Array(total).fill(1)),position_ids:tensor(positions)});
  for(const name of Object.keys(past)){
   past[name].dispose();
   past[name]=result[name.replace('past_key_values','present')];
  }
  const scores=result.logits.data.subarray(-49152);
  const allowed=[...new Set(options.map(seq=>seq[0]))];
  if(allowed.length>1)choicesMade++;
  const next=allowed.reduce((best,j)=>scores[j]>scores[best]?j:best);
  options=options.filter(seq=>seq[0]===next).map(seq=>seq.slice(1));

  if(!Number.isInteger(next)||!Number.isFinite(scores[next]))throw Error('No valid model output');
  result.logits.dispose();
  ids=[next];output.push(next);
  if(options.some(seq=>!seq.length)){options=grammar.shift();if(!options)break;}
 }
 for(const value of Object.values(past))value.dispose();
 if(options||choicesMade<2)throw Error('Incomplete answer');
 return {text:tokens.decode(output).trim(),choicesMade,generated:output.length};
}
