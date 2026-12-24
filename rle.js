function task(value) {
  if (typeof value !== 'string') {
    throw new TypeError('Ожидается строка.');
  }
  let previous = '';
  let count = 0;
  const runs = [];
  for (const character of value) {
    if (count > 0 && character !== previous) {
      runs.push(previous + count);
      count = 0;
    }
    previous = character;
    count += 1;
  }
  if (count > 0) runs.push(previous + count);
  return { login: '1153319', encoded: runs.join('') };
}
