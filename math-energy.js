(function () {
  'use strict';
  const m = 20, h = 10, v = 95, g = 9.8, portion = 50;
  const E = m * g * h + m * v ** 2 / 2;
  const cycles = Math.floor(E / portion);
  const remainder = E % portion;
  console.log(`E = ${E}; cycles=${cycles}; remainder=${remainder}`);
}());
