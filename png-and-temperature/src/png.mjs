// © Каменский Ярослав, 2026
import Busboy from 'busboy';
import { PNG } from 'pngjs';

export const MAX_UPLOAD = 8 * 1024 * 1024;
const MAX_PIXELS = 16 * 1024 * 1024;
const SIGNATURE = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

export async function readUpload(req) {
  return new Promise((resolve, reject) => {
    let parser;
    try {
      parser = Busboy({ headers: req.headers, limits: { fileSize: MAX_UPLOAD, files: 1, fields: 0, parts: 2 } });
    } catch (cause) {
      req.resume();
      reject(cause);
      return;
    }
    let valid = false;
    let limit = false;
    const chunks = [];
    parser.on('file', (name, file) => {
      valid = name === 'image';
      file.on('data', chunk => { if (valid) chunks.push(chunk); });
      file.on('limit', () => { limit = true; });
      file.on('error', reject);
    });
    for (const event of ['filesLimit', 'fieldsLimit', 'partsLimit']) {
      parser.on(event, () => { valid = false; });
    }
    parser.on('error', reject);
    req.once('aborted', () => reject(new Error('Upload aborted')));
    parser.on('close', () => {
      if (!valid || limit || !chunks.length) reject(new Error('Invalid image upload'));
      else resolve(Buffer.concat(chunks));
    });
    req.pipe(parser);
  });
}

export function measurePng(buffer) {
  if (buffer.length < 33 || !SIGNATURE.equals(buffer.subarray(0, 8))
      || buffer.toString('ascii', 12, 16) !== 'IHDR') throw new Error('Invalid PNG');
  const width = buffer.readUInt32BE(16);
  const height = buffer.readUInt32BE(20);
  if (!width || !height || width * height > MAX_PIXELS) throw new Error('Image too large');
  const png = PNG.sync.read(buffer, { checkCRC: true });
  return { width: png.width, height: png.height };
}
