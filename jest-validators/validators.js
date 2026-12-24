/** Validate the simplified registration email format from the assignment. */
function isValidEmail(email) {
  return typeof email === 'string'
    && /^[^\s@.]+(?:\.[^\s@.]+)*@[^\s@.]+(?:\.[^\s@.]+)+$/u.test(email);
}

/** Require at least eight Unicode characters, one letter and one digit. */
function isValidPassword(password) {
  return typeof password === 'string'
    && [...password].length >= 8
    && /\p{L}/u.test(password)
    && /[0-9]/u.test(password);
}

/** Accept integer ages from 14 through 120 inclusive. */
function isValidAge(age) {
  return Number.isInteger(age) && age >= 14 && age <= 120;
}

/** Report all invalid registration fields without throwing on missing data. */
function validateUser(user) {
  const data = user !== null && typeof user === 'object' && !Array.isArray(user)
    ? user : {};
  const errors = [];
  if (!isValidEmail(data.email)) errors.push('Некорректный email');
  if (!isValidPassword(data.password)) errors.push('Некорректный пароль');
  if (!isValidAge(data.age)) errors.push('Некорректный возраст');
  return { isValid: errors.length === 0, errors };
}

module.exports = { isValidEmail, isValidPassword, isValidAge, validateUser };
