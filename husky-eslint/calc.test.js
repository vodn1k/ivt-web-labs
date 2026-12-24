import test from 'node:test';
import assert from 'node:assert/strict';
import { add, sub, mul, div } from './calc.js';

test('four operations preserve arithmetic and zero division contract', () => {
  assert.equal(add(2, 3), 5);
  assert.equal(sub(2, 3), -1);
  assert.equal(mul(-2, 3), -6);
  assert.equal(div(3, 2), 1.5);
  assert.equal(div(3, 0), null);
  assert.equal(add(0, 0), 0);
});
