const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
function solve(value) {
  const context = vm.createContext({});
  vm.runInContext(fs.readFileSync(__dirname + '/rle.js', 'utf8'), context);
  return context.task(value);
}
test('encodes adjacent runs with count including one', () => {
  const result = solve('aaabbccccd');
  assert.equal(result.login, '1153319');
  assert.equal(result.encoded, 'a3b2c4d1');
  assert.equal(Object.keys(result).length, 2);
});
test('empty, singleton and separated repetitions', () => {
  assert.equal(solve('').encoded, '');
  assert.equal(solve('x').encoded, 'x1');
  assert.equal(solve('abaca').encoded, 'a1b1a1c1a1');
});
test('long runs retain multi-digit counts', () => {
  assert.equal(solve('a'.repeat(120) + 'b'.repeat(11)).encoded, 'a120b11');
});
test('supports Unicode code points and rejects nonstrings', () => {
  assert.equal(solve('😀😀я').encoded, '😀2я1');
  assert.throws(() => solve(null));
  assert.throws(() => solve(12));
});
