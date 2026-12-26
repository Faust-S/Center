// Public, generated data only. No Agent code or private credentials.
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {performance} from 'node:perf_hooks';
const {transform,version}=await import(pathToFileURL(process.argv[2]).href);
assert.equal(version,'0.28.0');
const parts=[];
for(let i=0;i<700;i++){
  parts.push(`function ordinaryFunction${i}(inputValue) {
    // A synthetic operation with observable function name and result.
    const computedValue = (inputValue + ${i}) * 3;
    return {name: ordinaryFunction${i}.name, value: computedValue === 0 ? 0 : computedValue};
  }`);
}
const names=Array.from({length:700},(_,i)=>`ordinaryFunction${i}`);
const source=parts.join('\n')+'\n globalThis.result=['+names.join(',')+'].map(f=>f(123));';
const options={target:'chrome100',format:'iife',legalComments:'eof'};
const a=(await transform(source,options)).code;
const b=(await transform(source,{...options,minify:true,keepNames:true})).code;
const evaluate=code=>{const context=vm.createContext({});new vm.Script(code).runInContext(context);return JSON.parse(JSON.stringify(context.result))};
assert.deepEqual(evaluate(a),evaluate(b));
assert.equal(evaluate(b)[699].name,'ordinaryFunction699');
assert(b.length<a.length,'minified bundle must be smaller');
const median=rows=>rows.sort((a,b)=>a-b)[Math.floor(rows.length/2)];
const timeParse=(code,trial)=>{const input=code+"\n// cold trial "+trial;const start=performance.now();new vm.Script(input);return performance.now()-start};
let plain=[],compact=[];
for(let i=0;i<21;i++){
  if(i%2){plain.push(timeParse(a,i));compact.push(timeParse(b,i))}
  else{compact.push(timeParse(b,i));plain.push(timeParse(a,i))}
}
console.log(JSON.stringify({scope:'public_synthetic_V8_not_Android',esbuild:version,plainBytes:Buffer.byteLength(a),compactBytes:Buffer.byteLength(b),plainParseMedianMs:median(plain),compactParseMedianMs:median(compact),semanticCases:700,passed:700},null,2));
