// © Каменский Ярослав, 2026
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { measurePng, readUpload } from './src/png.mjs';

const assets = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/lab5', ['lab5.html', 'text/html; charset=utf-8']],
  ['/app.css', ['app.css', 'text/css; charset=utf-8']],
  ['/app.js', ['app.js', 'text/javascript; charset=utf-8']],
]);
const conversions = {
  'C→F': value => value * 1.8 + 32,
  'F→C': value => (value - 32) / 1.8,
};

function json(res, status, value, headers = {}) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', ...headers });
  res.end(JSON.stringify(value));
}

async function parseJson(req) {
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size <= 4096) chunks.push(chunk);
  }
  if (size > 4096) throw new Error('JSON превышает 4 КиБ');
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

export function createApp() {
  return createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://localhost').pathname;
    try {
      if (req.method === 'GET' && assets.has(pathname)) {
        const [name, type] = assets.get(pathname);
        const body = await readFile(new URL(`./public/${name}`, import.meta.url));
        res.writeHead(200, { 'Content-Type': type });
        return res.end(body);
      }
      if (pathname === '/login' && req.method === 'GET') return json(res, 200, { author: '1153319' });
      if (pathname === '/size2json' && req.method === 'POST') {
        try {
          return json(res, 200, measurePng(await readUpload(req)));
        } catch {
          return json(res, 400, { result: 'invalid filetype' });
        }
      }
      if (pathname === '/api/conversions' && req.method === 'GET') {
        return json(res, 200, { directions: Object.keys(conversions), unit: 'degree' });
      }
      if (pathname === '/api/conversions' && req.method === 'POST') {
        if (!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type'] || '')) {
          req.resume();
          return json(res, 415, { error: 'Ожидается application/json' });
        }
        const data = await parseJson(req).catch(() => null);
        if (!data || typeof data.direction !== 'string' || !Object.hasOwn(conversions, data.direction)
            || !Number.isFinite(data.value) || Math.abs(data.value) > 1e9) {
          return json(res, 400, { error: 'Укажите направление C→F или F→C и число от −10⁹ до 10⁹' });
        }
        const converted = conversions[data.direction](data.value);
        return json(res, 200, { direction: data.direction, value: data.value, result: Number(converted.toFixed(6)) });
      }
      const method = { '/login': 'GET', '/size2json': 'POST', '/api/conversions': 'GET, POST' }[pathname];
      if (method) return json(res, 405, { error: 'Метод не поддерживается' }, { Allow: method });
      return json(res, 404, { error: 'Маршрут не найден' });
    } catch {
      if (!res.headersSent && !res.destroyed) json(res, 500, { error: 'Внутренняя ошибка' });
    }
  });
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const port = Number(process.env.PORT || 18768);
  createApp().listen(port, process.env.HOST || '127.0.0.1', () => console.log(`Listening on port ${port}`));
}
