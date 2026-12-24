import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { gunzipSync } from 'node:zlib';
import { PNG } from 'pngjs';
import vm from 'node:vm';
import { createServer } from '../server.js';

async function run(callback, dependencies={}) {
  const server=createServer(dependencies); server.listen(0,'127.0.0.1'); await once(server,'listening');
  try { await callback(`http://127.0.0.1:${server.address().port}`); }
  finally { await new Promise(resolve=>server.close(resolve)); }
}
test('gzip multipart roundtrip, generated PNG and dimension errors',()=>run(async base=>{
  const data=Buffer.from('Тест gzip\n'.repeat(100));
  const form=new FormData();form.append('file',new Blob([data]),'data.txt');
  const zipped=await fetch(base+'/zipper',{method:'POST',body:form});
  assert.equal(zipped.status,200);assert.match(zipped.headers.get('content-disposition'),/result.gz/);
  assert.deepEqual(gunzipSync(Buffer.from(await zipped.arrayBuffer())),data);
  const image=await fetch(base+'/makeimage?width=100&height=200');
  assert.equal(image.headers.get('content-type'),'image/png');
  const png=PNG.sync.read(Buffer.from(await image.arrayBuffer()));assert.equal(png.width,100);assert.equal(png.height,200);
  for(const query of ['width=0&height=2','width=1.5&height=2','width=999999999&height=2','height=2']) assert.equal((await fetch(base+'/makeimage?'+query)).status,400);
}));
test('Moscow date boundary, reverse string and escaped query greeting',()=>run(async base=>{
  assert.deepEqual(await(await fetch(base+'/101126')).json(),{date:'10-11-2026',login:'1153319'});
  assert.equal(await(await fetch(base+'/api/rv/abc')).text(),'cba');
  assert.equal((await fetch(base+'/api/rv/Abc')).status,404);
  assert.equal(await(await fetch(base+'/?user='+encodeURIComponent('<Бильбо&>'))).text(),'<h1>Привет, &lt;Бильбо&amp;&gt;!</h1>');
},{now:()=>new Date('2026-11-09T22:00:00Z')}));
test('promise task and fetch page execute using DOM-like input and button',()=>run(async base=>{
  const source=await(await fetch(base+'/promise/')).text();const task=Function(`return (${source});`)();
  assert.equal(await task(17),'yes');await assert.rejects(task(18),error=>error==='no');
  const html=await(await fetch(base+'/fetch/')).text();
  assert.equal((html.match(/<input\b/g)||[]).length,1);assert.equal((html.match(/<button\b/g)||[]).length,1);assert.doesNotMatch(html,/<form\b/);
  const input={value:'https://example.test/'};let handler, requested;
  const context={document:{getElementById:id=>id==='inp'?input:{addEventListener:(event,fn)=>{assert.equal(event,'click');handler=fn;}}},fetch:async url=>{requested=url;return{text:async()=>'loaded'};}};
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],context);await handler();
  assert.equal(requested,'https://example.test/');assert.equal(input.value,'loaded');
}));
test('result4 returns header and raw body for POST PUT and OPTIONS',()=>run(async base=>{
  for(const method of ['POST','PUT','OPTIONS']){
    const res=await fetch(base+'/result4/',{method,headers:{'x-test':'abc','Content-Type':'text/plain'},body:'a=1&b=2'});
    assert.equal(res.status,200);assert.equal(res.headers.get('access-control-allow-origin'),'*');
    assert.deepEqual(await res.json(),{message:'1153319','x-result':'abc','x-body':'a=1&b=2'});
  }
}));
test('Mongo route decodes form fields, invokes writer and rejects malformed input',()=>run(async base=>{
  const values={login:'Тест',password:'p&=',URL:'mongodb://kodaktor.ru/db'};
  const response=await fetch(base+'/insert/',{method:'POST',body:new URLSearchParams(values)});
  assert.equal(response.status,200);assert.deepEqual(await response.json(),{insertedId:'test-id'});
  assert.equal((await fetch(base+'/insert/',{method:'POST',body:new URLSearchParams({login:'x'})})).status,400);
},{insert:async values=>{assert.deepEqual(values,{login:'Тест',password:'p&=',URL:'mongodb://kodaktor.ru/db'});return{insertedId:'test-id'};}}));

test('decypher HTTP multipart accepts PEM key and ciphertext file',async()=>{
  const {generateKeyPairSync,publicEncrypt}=await import('node:crypto');
  const {publicKey,privateKey}=generateKeyPairSync('rsa',{modulusLength:2048});
  const encrypted=publicEncrypt(publicKey,Buffer.from('HTTP secret'));
  await run(async base=>{
    for(const content of [encrypted,Buffer.from(encrypted.toString('base64'))]){
      const form=new FormData();
      form.append('key',new Blob([privateKey.export({type:'pkcs8',format:'pem'})]),'key.pem');
      form.append('secret',new Blob([content]),'secret');
      const result=await fetch(base+'/decypher',{method:'POST',body:form});
      assert.equal(result.status,200);assert.equal(await result.text(),'HTTP secret');
    }
    assert.equal((await fetch(base+'/decypher',{method:'POST',body:new FormData()})).status,400);
  });
});
