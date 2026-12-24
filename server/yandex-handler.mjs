import { Readable } from 'node:stream';
import { handleRequest } from './src/routes.mjs';

/** Adapt Yandex Cloud HTTP events to the same tested application routes. */
export async function handler(event) {
  const body=Buffer.from(event.body || '',event.isBase64Encoded?'base64':'utf8');
  const req=Readable.from(body.length?[body]:[]);
  req.method=event.httpMethod || 'GET';
  req.headers=Object.fromEntries(Object.entries(event.headers || {}).map(([key,value])=>[key.toLowerCase(),value]));
  const query=new URLSearchParams(event.queryStringParameters || {}).toString();
  req.url=(event.path || '/')+(query?'?'+query:'');
  const headers={};let statusCode=200,result=Buffer.alloc(0);
  const res={writableEnded:false,destroyed:false,
    setHeader(key,value){headers[key]=value;},
    writeHead(status,extra){statusCode=status;Object.assign(headers,extra);},
    end(value=''){result=Buffer.isBuffer(value)?value:Buffer.from(value);this.writableEnded=true;}
  };
  await handleRequest(req,res);
  return {statusCode,headers,isBase64Encoded:true,body:result.toString('base64')};
}
