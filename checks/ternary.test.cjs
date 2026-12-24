const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

const expression = fs.readFileSync(__dirname + '/ternary.js', 'utf8').trim();

test('two ternary operators on a single line with the second nested in operand three', () => {
  assert.equal(expression.split('\n').length, 1);
  assert.equal((expression.match(/\?/g) || []).length, 2);
  assert.ok(expression.indexOf('?') < expression.indexOf(':'));
  assert.ok(expression.indexOf(':') < expression.lastIndexOf('?'));
});
test('boundary ages 17, 18 and 19 return exactly the required strings', () => {
  for (const [age, expected] of [[17, 'yes'], [18, '1153319'], [19, 'no']]) {
    assert.equal(vm.runInNewContext(expression, { age }), expected);
  }
});
