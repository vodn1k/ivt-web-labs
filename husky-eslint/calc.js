/** Return the sum. */
export function add(a, b) {
  return a + b;
}

/** Return the difference. */
export function sub(a, b) {
  return a - b;
}

/** Return the product. */
export function mul(a, b) {
  return a * b;
}

/** Preserve the starter contract: division by zero returns null. */
export function div(a, b) {
  return b === 0 ? null : a / b;
}

console.log(add(2, 3));
