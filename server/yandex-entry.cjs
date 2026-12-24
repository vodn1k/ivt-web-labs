/** CommonJS entry point compatible with the Cloud Functions handler loader. */
exports.handler = async function (event) {
  const { handler } = await import('./yandex-handler.mjs');
  return handler(event);
};
