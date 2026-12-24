const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
function run(search) {
  const document = { title: '1153319', getElementById: () => ({ textContent: '' }) };
  const context = vm.createContext({ document, location: { search } });
  vm.runInContext(fs.readFileSync(__dirname + '/correlation.html', 'utf8')
    .match(/<script>([\s\S]*?)<\/script>/)[1], context);
  return document.title;
}
test('positive and negative perfect Pearson both produce 1', () => {
  assert.equal(run('?A=1,2,3&B=2,4,6'), '1');
  assert.equal(run('?A=1,2,3&B=6,4,2'), '1');
});
test('zero and intermediate correlations use three digits without rounding', () => {
  assert.equal(run('?A=-1,0,1&B=1,-2,1'), '0.000');
  assert.equal(run('?A=1,2,3&B=1,3,2'), '0.500');
  assert.equal(run('?A=55,33,44&B=21,32,43'), '0.500');
  assert.equal(run('?A=1,2,3,4&B=1,4,2,3'), '0.400');
  // r = 0.981980506..., must be 0.981 rather than 0.982.
  assert.equal(run('?A=1,2,3&B=1,2,4'), '0.981');
});
test('constant, unequal and undersized series have no defined correlation', () => {
  for (const query of ['?A=1,1,1&B=1,2,3', '?A=1,2&B=1', '?A=1&B=2']) {
    assert.equal(run(query), 'Корреляция не определена');
  }
});
test('malformed integer values or missing series are errors, no unsafe parsing', () => {
  for (const query of ['?A=1,x&B=2,3', '?A=1.5,2&B=2,3', '?A=1,2',
    '?A=1,,2&B=1,2,3', '?A=9007199254740992,2&B=1,2']) {
    assert.equal(run(query), 'Ошибка входных данных');
  }
});
