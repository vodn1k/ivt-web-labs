/** Restricted teaching MongoDB writer. Never accepts arbitrary network targets. */
import { lookup } from 'node:dns/promises';
import { isIP } from 'node:net';

function problem(message, statusCode = 400) {
  return Object.assign(new Error(message), { statusCode });
}

/** Parse a single approved MongoDB host; disallow SRV, options and system DBs. */
export function validateMongoUrl(value) {
  if (typeof value !== 'string' || value.length > 2048) {
    throw problem('Некорректная строка MongoDB');
  }
  let parsed;
  try {
    parsed = new URL(value);
    decodeURIComponent(parsed.username);
    decodeURIComponent(parsed.password);
  } catch {
    throw problem('Некорректная строка MongoDB');
  }
  const database = parsed.pathname.slice(1);
  if (parsed.protocol !== 'mongodb:' || parsed.hostname !== 'kodaktor.ru'
      || (parsed.port && parsed.port !== '27017')
      || parsed.search || parsed.hash
      || !/^[A-Za-z0-9_-]{1,64}$/.test(database)
      || ['admin', 'config', 'local'].includes(database)) {
    throw problem('Разрешён только учебный MongoDB kodaktor.ru:27017');
  }
  return { parsed, database };
}

/** Deliberately support only ordinary public IPv4 on this teaching endpoint. */
function isPublicIPv4(address) {
  if (isIP(address) !== 4) return false;
  const [a, b, c] = address.split('.').map(Number);
  return !(a === 0 || a === 10 || a === 127 || a >= 224
    || (a === 100 && b >= 64 && b <= 127)
    || (a === 169 && b === 254)
    || (a === 172 && b >= 16 && b <= 31)
    || (a === 192 && (b === 0 || b === 168 || (b === 88 && c === 99)))
    || (a === 198 && (b === 18 || b === 19 || (b === 51 && c === 100)))
    || (a === 203 && b === 0 && c === 113));
}

async function defaultFactory(uri, options) {
  // Lazy import permits honest unit tests without a MongoDB dependency/server.
  const { default: mongodb } = await import('mongodb');
  return new mongodb.MongoClient(uri, options);
}

async function resolveBounded(resolve, hostname) {
  let timer;
  try {
    return await Promise.race([
      resolve(hostname, { all: true, family: 4 }),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(problem('DNS MongoDB недоступен', 502)), 3000);
      }),
    ]);
  } catch {
    throw problem('DNS MongoDB недоступен', 502);
  } finally {
    clearTimeout(timer);
  }
}

/** Insert two strings into users, closing even after connect/write failures.
 *
 * Only kodaktor.ru:27017 is supported. DNS is resolved once, checked and pinned
 * to a public IPv4. directConnection prevents following replica-set peers.
 * Inject clientFactory/resolve only in trusted server code, never HTTP input.
 * This implements the exercise's plaintext-password contract, not a production
 * authentication database.
 */
export async function insertUser(
  { login, password, URL: connectionUrl } = {},
  { clientFactory = defaultFactory, resolve = lookup } = {},
) {
  if (typeof login !== 'string' || typeof password !== 'string'
      || login.length > 1024 || password.length > 4096) {
    throw problem('login и password должны быть строками допустимой длины');
  }
  const { parsed, database } = validateMongoUrl(connectionUrl);
  const records = await resolveBounded(resolve, parsed.hostname);
  if (!Array.isArray(records) || !records.length
      || records.some(record => !isPublicIPv4(record.address))) {
    throw problem('Адрес MongoDB не является разрешённым публичным IPv4');
  }
  // Preserve encoded credentials, but never pass user-controlled query options.
  const auth = parsed.username || parsed.password
    ? `${parsed.username}:${parsed.password}@` : '';
  const uri = `mongodb://${auth}${records[0].address}:27017/${database}`;
  let client;
  try {
    client = await clientFactory(uri, {
      useNewUrlParser: true,
      useUnifiedTopology: true,
      directConnection: true,
      connectTimeoutMS: 3000,
      serverSelectionTimeoutMS: 3000,
      socketTimeoutMS: 5000,
      poolSize: 1,
      retryWrites: false,
    });
    await client.connect();
    const result = await client.db(database).collection('users')
      .insertOne({ login, password }, { w: 1, wtimeout: 3000 });
    return { insertedId: result.insertedId };
  } catch {
    // Driver errors can contain the full URI; do not expose them to callers.
    throw problem('Не удалось записать пользователя в MongoDB', 502);
  } finally {
    if (client) await client.close().catch(() => {});
  }
}
