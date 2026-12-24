const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
function task() {
  const context = vm.createContext({});
  vm.runInContext(fs.readFileSync(__dirname + '/hamming.js', 'utf8'), context);
  return context.task;
}
test('counts differing ASCII positions, returns fixed login', () => {
  const solve = task();
  for (const [a, b, expected] of [['karolin', 'kathrin', 3], ['1011101', '1001001', 2], ['same', 'same', 0], ['', '', 0], ['abc', 'xyz', 3]]) {
    const result = solve(a, b);
    assert.equal(result.login, '1153319');
    assert.equal(result.distance, expected);
    assert.equal(Object.keys(result).length, 2);
  }
});
test('UTF16 code units are the documented positions', () => {
  assert.equal(task()('😀', '😁').distance, 1);
  assert.equal(task()('😀', 'ab').distance, 2);
});
test('rejects nonstrings and unequal UTF16 lengths', () => {
  assert.throws(() => task()('abc', 'ab'));
  assert.throws(() => task()(null, 'ab'));
});
