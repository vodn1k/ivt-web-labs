import { constants, createPrivateKey, privateDecrypt } from 'node:crypto';
import { TextDecoder } from 'node:util';

/** A request error that the HTTP adapter can turn into status 400. */
export class DecryptionError extends Error {
  constructor(message) {
    super(message);
    this.name = 'DecryptionError';
    this.statusCode = 400;
    this.status = 400;
  }
}

/**
 * Decrypt raw or standard Base64 RSA ciphertext with a private PEM key.
 *
 * PEM can be PKCS1 or PKCS8. Strings are strictly Base64 ciphertext.
 * A Buffer whose length equals the RSA modulus byte length is raw ciphertext;
 * any other Buffer must contain canonical ASCII Base64 text (line wrapping
 * is allowed). This deterministic rule never tries multiple encodings.
 * RSA OAEP with SHA-1 is explicit, matching the Node crypto default.
 * The teaching form specifies uploaded files, but does not specify padding.
 * This function makes no padding guesses and returns only valid UTF-8 text.
 *
 * @param {string | Buffer} key Private PEM key or uploaded PEM contents.
 * @param {string | Buffer} secret Base64 string, raw Buffer or Base64 file.
 * @returns {string} Plaintext, preserving its whitespace and line breaks.
 * @throws {DecryptionError} Invalid inputs, key, ciphertext or plaintext.
 */
export function decryptSecret(key, secret) {
  if (Buffer.isBuffer(key)) key = key.toString('utf8');
  if (typeof key !== 'string' || !key.trim()
      || !(typeof secret === 'string' || Buffer.isBuffer(secret))
      || secret.length === 0) {
    throw new DecryptionError('Нужны приватный PEM ключ key и secret.');
  }

  try {
    const privateKey = createPrivateKey(key);
    if (privateKey.asymmetricKeyType !== 'rsa') {
      throw new Error('Expected RSA');
    }
    const modulusBytes = Math.ceil(
      privateKey.asymmetricKeyDetails.modulusLength / 8,
    );
    let ciphertext;
    if (Buffer.isBuffer(secret) && secret.length === modulusBytes) {
      ciphertext = secret;
    } else {
      if (Buffer.isBuffer(secret)) {
        // ASCII decoding alone can mask high bits; inspect bytes first.
        if (secret.some(byte => byte > 0x7f)) {
          throw new Error('Base64 text must be ASCII');
        }
        secret = secret.toString('ascii');
      }
      // Buffer.from ignores invalid characters, so validate before decoding.
      const encoded = secret.replace(/[ \t\r\n]/g, '');
      if (!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)
          || encoded.length % 4 !== 0) {
        throw new Error('Expected standard Base64');
      }
      ciphertext = Buffer.from(encoded, 'base64');
      if (ciphertext.toString('base64') !== encoded) {
        throw new Error('Expected canonical Base64');
      }
    }
    const plaintext = privateDecrypt({
      key: privateKey,
      padding: constants.RSA_PKCS1_OAEP_PADDING,
      oaepHash: 'sha1',
    }, ciphertext);
    return new TextDecoder('utf-8', { fatal: true }).decode(plaintext);
  } catch {
    // Do not disclose OpenSSL diagnostics or submitted key material.
    throw new DecryptionError(
      'Не удалось расшифровать RSA OAEP SHA-1: проверьте key и secret.',
    );
  }
}
