function task(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') {
    throw new TypeError('Ожидаются две строки.');
  }
  if (a.length !== b.length) {
    throw new RangeError('Строки должны иметь одинаковую длину.');
  }
  let distance = 0;
  for (let i = 0; i < a.length; i += 1) {
    if (a[i] !== b[i]) distance += 1;
  }
  return { login: '1153319', distance };
}
