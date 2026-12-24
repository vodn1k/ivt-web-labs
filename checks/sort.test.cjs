const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

function run(search) {
  const document = { title: '1153319', getElementById: () => ({ textContent: '' }) };
  const context = vm.createContext({ document, location: { search } });
  const html = fs.readFileSync(__dirname + '/sort.html', 'utf8');
  vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], context);
  return document.title;
}
test('numeric ascending order differs from lexicographic order', () => {
  assert.equal(run('?[55,33,44]'), '33,44,55');
  assert.equal(run('?[10,2,1]'), '1,2,10');
});
test('negative values, zero, fractions and duplicates are retained', () => {
  assert.equal(run('?[-1,10,-3,2,-1,0,0.5]'), '-3,-1,-1,0,0.5,2,10');
});
test('encoded URL and empty/single arrays', () => {
  assert.equal(run('?%5B55%2C33%2C44%5D'), '33,44,55');
  assert.equal(run('?[]'), '');
  assert.equal(run('?[2]'), '2');
});
test('invalid JSON or nonnumber arrays produce explicit error title', () => {
  for (const search of ['?oops', '?{}', '?[1,"2"]', '?[null]', '?[1e400]', '?%zz']) {
    assert.equal(run(search), 'Ошибка входных данных');
  }
  assert.equal(run(''), '1153319');
});
