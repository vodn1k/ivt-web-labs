const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function page() {
  const elements = Object.fromEntries(
    ['n1', 'n2', 'n3', 'n4', 'n5', 'n6', 'result1', 'result2', 'status', 'bt']
      .map(id => [id, { value: '', textContent: '', addEventListener(event, fn) { this.click = fn; } }]),
  );
  const html = fs.readFileSync(__dirname + '/kramer.html', 'utf8');
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const context = vm.createContext({ document: { getElementById: id => elements[id] } });
  vm.runInContext(script, context);
  return { elements, solve: context.solveSystem };
}

test('matches the pictured system: 2x+3y=18, 4x-5y=-8', () => {
  const { solve } = page();
  const result = solve([2, 3, 18, 4, -5, -8]);
  assert.equal(result.kind, 'unique');
  assert.equal(result.x, 3);
  assert.equal(result.y, 4);
});
test('ordinary fractional and negative solutions satisfy both original equations', () => {
  const { solve } = page();
  for (const row of [[1, 1, 1, 1, -1, 0], [-7, 8, -98, 20, -19, 253], [0, 2, 6, 3, 0, -6]]) {
    const { kind, x, y } = solve(row);
    assert.equal(kind, 'unique');
    assert.ok(Math.abs(row[0] * x + row[1] * y - row[2]) < 1e-9);
    assert.ok(Math.abs(row[3] * x + row[4] * y - row[5]) < 1e-9);
  }
});
test('distinguishes dependent, inconsistent, and entirely zero equations', () => {
  const { solve } = page();
  for (const row of [[1, 2, 3, 2, 4, 6], [0, 0, 0, 0, 0, 0], [0, 0, 0, 2, 3, 4]]) {
    assert.equal(solve(row).kind, 'infinite');
  }
  for (const row of [[1, 2, 3, 2, 4, 7], [0, 0, 1, 0, 0, 0], [0, 0, 1, 2, 3, 4]]) {
    assert.equal(solve(row).kind, 'none');
  }
});
test('button writes results to required inputs and clears stale answers for invalid/singular data', () => {
  const { elements } = page();
  [2, 3, 18, 4, -5, -8].forEach((value, i) => { elements['n' + (i + 1)].value = String(value); });
  elements.bt.click();
  assert.equal(elements.result1.value, 3);
  assert.equal(elements.result2.value, 4);
  elements.n1.value = '';
  elements.bt.click();
  assert.equal(elements.result1.value, '');
  assert.match(elements.status.textContent, /шесть/);
  [1, 2, 3, 2, 4, 6].forEach((value, i) => { elements['n' + (i + 1)].value = String(value); });
  elements.bt.click();
  assert.equal(elements.result2.value, '');
  assert.match(elements.status.textContent, /Бесконечно/);
});
test('rejects nonfinite or missing coefficients', () => {
  const { solve } = page();
  assert.throws(() => solve([1, 2]));
  assert.throws(() => solve([Infinity, 1, 2, 3, 4, 5]));
  assert.throws(() => solve(['1', 1, 2, 3, 4, 5]));
});
