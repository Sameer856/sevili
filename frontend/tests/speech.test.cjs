const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const ts=require('typescript');
const path=require('node:path');
const compiled=ts.transpileModule(fs.readFileSync(path.join(__dirname,'../src/speech.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
function setup(native,voices=[]) {
 const calls=[],notices=[];
 const speech={cancel:()=>calls.push('browser cancel'),getVoices:()=>voices,speak:u=>calls.push(u)};
 const window={speechSynthesis:speech};
 if(native)window.webkit={messageHandlers:{seviliSpeech:{postMessage:body=>{calls.push(body);return native(body);}}}};
 const exports={};
 vm.runInNewContext(compiled,{exports,window,speechSynthesis:speech,SpeechSynthesisUtterance:class {constructor(text){this.text=text}}});
 return {api:exports,calls,notices,notice:t=>notices.push(t)};
}
test('native iOS host receives spoken replies instead of browser speech',async()=>{
 const s=setup(()=>Promise.resolve({accepted:true}));
 s.api.speak('Practice report','en',s.notice);
 assert.equal(s.calls.length,1);assert.equal(s.calls[0].action,'speak');assert.equal(s.calls[0].text,'Practice report');assert.equal(s.calls[0].language,'en');
});
test('native failure keeps text visible without falling back to another service',async()=>{
 const s=setup(()=>Promise.reject(new Error('no voice')));
 s.api.speak('Practice report','ta',s.notice);await new Promise(resolve=>setImmediate(resolve));
 assert.equal(s.notices.length,1);assert.equal(s.calls.length,1);assert.match(s.notices[0],/displayed below/);
});
test('mute and recording preparation cancel browser and native speech',()=>{
 const s=setup(()=>Promise.resolve());s.api.stopSpeech();
 assert.equal(s.calls[0],'browser cancel');assert.equal(s.calls[1].action,'cancel');
});
test('browser clients select a matching local voice',()=>{
 const voice={lang:'hi-IN',localService:true};const s=setup(null,[voice]);
 s.api.speak('Example','hi',s.notice);assert.equal(s.calls[1].voice,voice);assert.equal(s.calls[1].lang,'hi-IN');assert.equal(s.notices.length,0);
});
test('browser clients reject remote-only or wrong-language voices',()=>{
 const s=setup(null,[{lang:'ta-IN',localService:false},{lang:'en-IN',localService:true}]);s.api.speak('Example','ta',s.notice);
 assert.deepEqual(s.calls,['browser cancel']);assert.equal(s.notices.length,1);
});
