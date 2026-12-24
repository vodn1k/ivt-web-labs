import assert from 'node:assert/strict';
import { constants, generateKeyPairSync, publicEncrypt } from 'node:crypto';
import test from 'node:test';
import { decryptSecret } from '../src/keys.mjs';

const pair = generateKeyPairSync('rsa', { modulusLength: 2048 });
const pem = pair.privateKey.export({ type: 'pkcs8', format: 'pem' });
const text = 'Учебный секрет: hello, world!';
const cipher = publicEncrypt(pair.publicKey, Buffer.from(text)).toString('base64');
const badRequest = error => error.statusCode === 400 && error.status === 400;

test('OAEP SHA-1 ciphertext decrypts with PKCS8 PEM', () => {
  assert.equal(decryptSecret(pem, cipher), text);
});

test('PKCS1 PEM and wrapped base64 are accepted', () => {
  const key = pair.privateKey.export({ type: 'pkcs1', format: 'pem' });
  const wrapped = cipher.match(/.{1,60}/g).join('\n');
  assert.equal(decryptSecret(key, wrapped), text);
});

test('invalid input is rejected as a 400 without leaking key details', () => {
  for (const [key, secret] of [
    [null, cipher], [pem, null], ['', cipher], [pem, ''],
    ['not a PEM key', cipher], [pem, '!not-base64!'],
    [pem, 'aGVsbG8='], [pem, cipher.slice(1)],
  ]) {
    assert.throws(() => decryptSecret(key, secret), badRequest);
  }
});

test('wrong RSA key and non-RSA private key are rejected', () => {
  const wrong = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const ec = generateKeyPairSync('ec', { namedCurve: 'prime256v1' });
  for (const key of [wrong.privateKey, ec.privateKey]) {
    assert.throws(() => decryptSecret(
      key.export({ type: 'pkcs8', format: 'pem' }), cipher,
    ), badRequest);
  }
});

test('OAEP with a different hash is not silently retried', () => {
  const ciphertext = publicEncrypt({
    key: pair.publicKey,
    padding: constants.RSA_PKCS1_OAEP_PADDING,
    oaepHash: 'sha256',
  }, Buffer.from(text)).toString('base64');
  assert.throws(() => decryptSecret(pem, ciphertext), badRequest);
});

test('uploaded text file buffers decrypt without trimming plaintext', () => {
  const plaintext = '  Строка\n\n';
  const encrypted = publicEncrypt(pair.publicKey, Buffer.from(plaintext));
  assert.equal(decryptSecret(Buffer.from(pem),
    Buffer.from(encrypted.toString('base64'))), plaintext);
});

test('non-UTF-8 plaintext is rejected rather than corrupted', () => {
  const encrypted = publicEncrypt(pair.publicKey, Buffer.from([0xff, 0xfe]));
  assert.throws(() => decryptSecret(pem,
    encrypted.toString('base64')), badRequest);
});

test('raw uploaded RSA ciphertext Buffer decrypts without UTF-8 conversion', () => {
  const plaintext = 'Бинарный файл секрета\n';
  const raw = publicEncrypt(pair.publicKey, Buffer.from(plaintext));
  assert.equal(raw.length, 256);
  assert.equal(decryptSecret(Buffer.from(pem), raw), plaintext);
});

test('non-modulus-size Buffer must contain ASCII canonical Base64', () => {
  for (const value of [Buffer.from([0xff, 0xfe]), Buffer.from('!bad!'),
    Buffer.from(`\u00a0${cipher}`)]) {
    assert.throws(() => decryptSecret(pem, value), badRequest);
  }
});
