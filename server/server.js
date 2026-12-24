import http from 'node:http';
import { pathToFileURL } from 'node:url';
import { handleRequest } from './src/routes.mjs';

export function createServer(dependencies = {}) {
  return http.createServer((req, res) => handleRequest(req, res, dependencies));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = Number(process.env.PORT || 3000);
  const host = process.env.HOST || '127.0.0.1';
  createServer().listen(port, host, () => console.log(`Listening on http://${host}:${port}`));
}
