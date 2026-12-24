import test from 'node:test';
import assert from 'node:assert/strict';
import {handler} from '../yandex-handler.mjs';
test('Yandex HTTP adapter serves identity and escaped query greeting',async()=>{
  const identity=await handler({httpMethod:'GET',path:'/login',headers:{}});
  assert.equal(Buffer.from(identity.body,'base64').toString(),'1153319');
  const greeting=await handler({httpMethod:'GET',path:'/',queryStringParameters:{user:'Бильбо'}});
  assert.equal(greeting.statusCode,200);
  assert.equal(Buffer.from(greeting.body,'base64').toString(),'<h1>Привет, Бильбо!</h1>');
});
