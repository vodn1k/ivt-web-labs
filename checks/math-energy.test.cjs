const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
test('task 6 computes total energy, whole portions and remainder exactly', () => {
  const messages = [];
  const source = fs.readFileSync(__dirname + '/math-energy.js', 'utf8');
  vm.runInNewContext(source, { console: { log: message => messages.push(message) } });
  assert.deepEqual(messages, ['E = 92210; cycles=1844; remainder=10']);
  assert.equal(1844 * 50 + 10, 92210);
});
