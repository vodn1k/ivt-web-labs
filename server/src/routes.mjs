import Busboy from 'busboy';
import { PNG } from 'pngjs';
import { gzipSync } from 'node:zlib';
import { insertUser } from './mongo.mjs';

const LOGIN = '1153319';
const MAX_FILE = 8 * 1024 * 1024;
const MAX_PIXELS = 16 * 1024 * 1024;
const FETCH_PAGE = `<!doctype html><html lang="ru"><meta charset="UTF-8"><title>Fetch</title><input id="inp"><button id="bt">Загрузить</button><script>document.getElementById('bt').addEventListener('click',async()=>{const inp=document.getElementById('inp');try{const response=await fetch(inp.value);inp.value=await response.text();}catch(error){inp.value=String(error);}});</script></html>`;

function respond(res, status, value, type = 'text/plain; charset=UTF-8') {
  res.writeHead(status, {'Content-Type': type});
  res.end(typeof value === 'string' || Buffer.isBuffer(value) ? value : JSON.stringify(value));
}
function json(res, status, value) { respond(res, status, value, 'application/json; charset=UTF-8'); }
function fail(message, statusCode = 400) { return Object.assign(new Error(message), {statusCode}); }
function escapeHTML(value) {
  return value.replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}
async function rawBody(req, limit = MAX_FILE) {
  const chunks = []; let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw fail('Request body too large', 413);
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}
function upload(req, expectedField) {
  const expected = Array.isArray(expectedField) ? expectedField : [expectedField];
  return new Promise((resolve, reject) => {
    if (!req.headers['content-type']?.toLowerCase().startsWith('multipart/form-data')) {
      req.resume(); return reject(fail('Expected multipart/form-data', 415));
    }
    let parser;
    try { parser = Busboy({headers:req.headers, limits:{fileSize:MAX_FILE,files:expected.length + 1,fields:8,parts:10}}); }
    catch { req.resume(); return reject(fail('Invalid multipart boundary')); }
    const files = {}; let count = 0, invalid = false, large = false;
    parser.on('file', (field, stream) => {
      count++;
      if (!expected.includes(field) || files[field]) invalid = true;
      const chunks = []; files[field] = chunks;
      stream.on('limit', () => { large = true; });
      stream.on('data', chunk => { if (!invalid && !large) chunks.push(chunk); });
      stream.on('error', reject);
    });
    for (const event of ['filesLimit','fieldsLimit','partsLimit']) parser.on(event, () => { invalid = true; });
    parser.on('error', () => reject(fail('Malformed multipart body')));
    req.on('aborted', () => reject(fail('Upload aborted')));
    parser.on('close', () => {
      if (large) reject(fail('File exceeds 8 MiB',413));
      else if (invalid || count !== expected.length || expected.some(field=>!files[field])) reject(fail(`Expected files: ${expected.join(', ')}`));
      else resolve(Array.isArray(expectedField) ? Object.fromEntries(expected.map(field=>[field,Buffer.concat(files[field])])) : Buffer.concat(files[expectedField]));
    });
    req.pipe(parser);
  });
}
function readPNG(buffer) {
  const signature = Buffer.from([137,80,78,71,13,10,26,10]);
  if (buffer.length < 33 || !buffer.subarray(0,8).equals(signature) || buffer.toString('ascii',12,16) !== 'IHDR') throw fail('Invalid PNG');
  const width=buffer.readUInt32BE(16),height=buffer.readUInt32BE(20);
  if (!width || !height || width*height > MAX_PIXELS) throw fail('Invalid image dimensions');
  try { return PNG.sync.read(buffer,{checkCRC:true}); }
  catch { throw fail('Invalid PNG'); }
}
/** Route requests; dependencies permit deterministic date and isolated Mongo tests. */
export async function handleRequest(req,res,{now=()=>new Date(),insert=insertUser}={}) {
  res.setHeader('X-Author',LOGIN);
  res.setHeader('Access-Control-Allow-Origin','*');
  res.setHeader('Access-Control-Allow-Methods','*');
  res.setHeader('Access-Control-Allow-Headers','x-test,ngrok-skip-browser-warning,Content-Type,Accept,Access-Control-Allow-Headers');
  try {
    const url=new URL(req.url,'http://localhost'), path=url.pathname;
    // This task explicitly requires the same JSON response for every method.
    if (path === '/result4/') return json(res,200,{message:LOGIN,'x-result':req.headers['x-test'] ?? '', 'x-body':(await rawBody(req)).toString('utf8')});
    if (req.method === 'OPTIONS') return respond(res,204,'');
    if (path === '/size2json/' || path === '/zipper') {
      if (req.method !== 'POST') throw fail('Method not allowed',405);
      const data=await upload(req,path === '/zipper' ? 'file' : 'image');
      if (path === '/zipper') {
        res.setHeader('Content-Disposition','attachment; filename="result.gz"');
        return respond(res,200,gzipSync(data),'application/gzip');
      }
      const image=readPNG(data);
      return json(res,200,{width:image.width,height:image.height});
    }
    if (path === '/decypher') {
      if (req.method !== 'POST') throw fail('Method not allowed',405);
      const files=await upload(req,['key','secret']);
      const {decryptSecret}=await import('./keys.mjs');
      return respond(res,200,decryptSecret(files.key,files.secret));
    }
    if (path === '/insert/') {
      if (req.method !== 'POST') throw fail('Method not allowed',405);
      if (!req.headers['content-type']?.toLowerCase().startsWith('application/x-www-form-urlencoded')) throw fail('Expected form URL encoding',415);
      const fields=new URLSearchParams((await rawBody(req,65536)).toString('utf8'));
      for (const name of ['login','password','URL']) if (fields.getAll(name).length !== 1) throw fail(`Expected one ${name}`);
      return json(res,200,await insert({login:fields.get('login'),password:fields.get('password'),URL:fields.get('URL')}));
    }
    if (!['GET','HEAD'].includes(req.method)) throw fail('Method not allowed',405);
    if (path === '/' && url.searchParams.has('user')) return respond(res,200,`<h1>Привет, ${escapeHTML(url.searchParams.get('user'))}!</h1>`,'text/html; charset=UTF-8');
    if (['/','/login','/login/'].includes(path)) return respond(res,200,LOGIN);
    if (path === '/sample/') return respond(res,200,'function task(x){return x*this*this;}');
    if (path === '/promise/') return respond(res,200,"function task(x){return x<18?Promise.resolve('yes'):Promise.reject('no');}");
    if (path === '/fetch/') return respond(res,200,FETCH_PAGE,'text/html; charset=UTF-8');
    if (path === '/makeimage') {
      const values=['width','height'].map(name=>url.searchParams.get(name));
      if (!values.every(value=>value !== null && /^[1-9]\d*$/.test(value))) throw fail('Positive integer width and height required');
      const [width,height]=values.map(Number);
      if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width*height > MAX_PIXELS) throw fail('Image exceeds 16 megapixels');
      const png=new PNG({width,height}); png.data.fill(255);
      return respond(res,200,PNG.sync.write(png),'image/png');
    }
    const today=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Moscow',day:'2-digit',month:'2-digit',year:'numeric'}).format(now()).split('/');
    if (path === `/${today[0]}${today[1]}${today[2].slice(-2)}`) return json(res,200,{date:today.join('-'),login:LOGIN});
    const reverse=path.match(/^\/api\/rv\/([a-z]+)$/);
    if (reverse) return respond(res,200,[...reverse[1]].reverse().join(''));
    return respond(res,404,'Not found');
  } catch (error) {
    if (!res.writableEnded && !res.destroyed) json(res,error.statusCode || 500,{error:error.statusCode ? error.message : 'Internal error'});
  }
}
