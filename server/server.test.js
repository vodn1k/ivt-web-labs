import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { PNG } from 'pngjs';
import { createServer } from './server.js';

async function withServer(run) {
  const server = createServer();
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try { await run(`http://127.0.0.1:${server.address().port}`); }
  finally { await new Promise(resolve => server.close(resolve)); }
}

test('HTTP identity, CORS, login and callable sample', () => withServer(async base => {
  for (const path of ['/', '/login/']) {
    const res = await fetch(base + path);
    assert.equal(res.status, 200);
    assert.equal(await res.text(), '1153319');
    assert.equal(res.headers.get('x-author'), '1153319');
    assert.equal(res.headers.get('access-control-allow-origin'), '*');
    assert.equal(res.headers.get('access-control-allow-methods'), '*');
    assert.match(res.headers.get('content-type'), /text\/plain; charset=UTF-8/i);
  }
  const sample = await (await fetch(base + '/sample/')).text();
  const task = Function(`return (${sample});`)();
  assert.equal(task.call(3, 4), 36);
  assert.equal(task.call(-2, 5), 20);
  const options = await fetch(base + '/size2json/', {method: 'OPTIONS'});
  assert.equal(options.status, 204);
}));

test('real multipart PNG upload and error responses', () => withServer(async base => {
  const image = new PNG({width: 3, height: 2});
  image.data.fill(255);
  const form = new FormData();
  form.append('image', new Blob([PNG.sync.write(image)], {type: 'image/png'}), 'fixture.png');
  const result = await fetch(base + '/size2json/', {method: 'POST', body: form});
  assert.equal(result.status, 200);
  assert.deepEqual(await result.json(), {width: 3, height: 2});
  const invalid = new FormData();
  invalid.append('image', new Blob(['not png']), 'broken.png');
  assert.equal((await fetch(base + '/size2json/', {method: 'POST', body: invalid})).status, 400);
  assert.equal((await fetch(base + '/size2json/', {method: 'POST', body: new FormData()})).status, 400);
  assert.equal((await fetch(base + '/size2json/', {method: 'POST', body: 'x'})).status, 415);
  assert.equal((await fetch(base + '/size2json/')).status, 405);
  assert.equal((await fetch(base + '/missing/')).status, 404);
}));
