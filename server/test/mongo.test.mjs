import test from 'node:test';
import assert from 'node:assert/strict';
import { insertUser, validateMongoUrl } from '../src/mongo.mjs';

const URL = 'mongodb://writer:secret@kodaktor.ru/test_users';
const resolve = async () => [{ address: '93.184.216.34', family: 4 }];

function fixture(failure) {
  const calls = [];
  return { calls, resolve, clientFactory(uri, options) {
    calls.push(['factory', uri, options]);
    return {
      async connect() { calls.push('connect'); if (failure === 'connect') throw Error('secret'); },
      db(name) {
        calls.push(['db', name]);
        return { collection(name) {
          calls.push(['collection', name]);
          return { async insertOne(document) {
            calls.push(['insert', document]);
            if (failure === 'insert') throw Error('secret');
            return { insertedId: 'test-id' };
          } };
        } };
      },
      async close() { calls.push('close'); },
    };
  } };
}

test('inserts only login/password strings into users, pins DNS and closes', async () => {
  const deps = fixture();
  assert.deepEqual(await insertUser({ login: 'student', password: 'pass', URL }, deps),
    { insertedId: 'test-id' });
  assert.equal(deps.calls[0][1], 'mongodb://writer:secret@93.184.216.34:27017/test_users');
  assert.equal(deps.calls[0][2].directConnection, true);
  assert.deepEqual(deps.calls[2], ['db', 'test_users']);
  assert.deepEqual(deps.calls[3], ['collection', 'users']);
  assert.deepEqual(deps.calls[4], ['insert', { login: 'student', password: 'pass' }]);
  assert.equal(deps.calls.at(-1), 'close');
});

test('URI restrictions block arbitrary targets and connection options', () => {
  for (const uri of ['mongodb://localhost/db', 'mongodb://127.0.0.1/db',
    'mongodb://kodaktor.ru.evil.test/db', 'mongodb://kodaktor.ru:80/db',
    'mongodb+srv://kodaktor.ru/db', 'mongodb://kodaktor.ru,localhost/db',
    'mongodb://kodaktor.ru/db?replicaSet=evil', 'mongodb://kodaktor.ru/db#x',
    'mongodb://kodaktor.ru/admin', 'mongodb://kodaktor.ru/', '']) {
    assert.throws(() => validateMongoUrl(uri), { statusCode: 400 }, uri);
  }
});

test('private/reserved/IPv6 DNS and mixed answers rejected before factory', async () => {
  for (const address of ['127.0.0.1', '10.0.0.1', '172.16.0.1', '192.168.1.1',
    '169.254.169.254', '0.0.0.0', '100.64.0.1', '198.18.0.1', '192.0.2.1',
    '198.51.100.1', '203.0.113.1', '224.0.0.1', '::1']) {
    const deps = fixture();
    deps.resolve = async () => [...await resolve(), { address, family: address.includes(':') ? 6 : 4 }];
    await assert.rejects(insertUser({ login: 'x', password: 'y', URL }, deps), { statusCode: 400 });
    assert.equal(deps.calls.length, 0);
  }
});

test('rejects nonstring credential fields before network activity', async () => {
  for (const value of [null, undefined, 3, {}, [], true]) {
    const deps = fixture();
    await assert.rejects(insertUser({ login: value, password: 'y', URL }, deps), { statusCode: 400 });
    await assert.rejects(insertUser({ login: 'x', password: value, URL }, deps), { statusCode: 400 });
    assert.equal(deps.calls.length, 0);
  }
});

test('connect/insert failures close client and hide secrets', async () => {
  for (const failure of ['connect', 'insert']) {
    const deps = fixture(failure);
    await assert.rejects(insertUser({ login: 'x', password: 'y', URL }, deps),
      { message: 'Не удалось записать пользователя в MongoDB', statusCode: 502 });
    assert.equal(deps.calls.at(-1), 'close');
  }
});

test('DNS failure and empty responses never create a client', async () => {
  for (const resolver of [async () => [], async () => { throw Error('details'); }]) {
    const deps = fixture();
    deps.resolve = resolver;
    await assert.rejects(insertUser({ login: 'x', password: 'y', URL }, deps));
    assert.equal(deps.calls.length, 0);
  }
});

test('factory failure is sanitized; URI credential encoding is preserved', async () => {
  const deps = fixture();
  await insertUser({ login: '', password: '', URL: 'mongodb://a%40b:p%3Aq@kodaktor.ru/test' }, deps);
  assert.equal(deps.calls[0][1], 'mongodb://a%40b:p%3Aq@93.184.216.34:27017/test');
  await assert.rejects(insertUser({ login: 'x', password: 'y', URL }, {
    resolve, clientFactory() { throw Error('secret URI'); },
  }), { message: 'Не удалось записать пользователя в MongoDB', statusCode: 502 });
});
