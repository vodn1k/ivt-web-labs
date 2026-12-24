const { isValidEmail, isValidPassword, isValidAge, validateUser } = require('./validators');

describe('isValidEmail', () => {
  test('accepts local part, domain and dot', () => expect(isValidEmail('student@example.com')).toBeTruthy());
  test('accepts plus and subdomain', () => expect(isValidEmail('a+b@mail.example.org')).toBe(true));
  test('rejects missing domain dot', () => expect(isValidEmail('student@example')).toBeFalsy());
  test('rejects empty local part', () => expect(isValidEmail('@example.com')).toBe(false));
  test('rejects spaces and two @', () => {
    expect(isValidEmail('a b@example.com')).toBe(false);
    expect(isValidEmail('a@@example.com')).toBe(false);
  });
  test.each([null, undefined, 123, {}, []])('rejects type %p', input => expect(isValidEmail(input)).toBe(false));
  test.each(['', 'a@.com', 'a@example.', 'a@ex..com'])('rejects malformed %p', input => expect(isValidEmail(input)).toBe(false));
});
describe('isValidPassword', () => {
  test('accepts eight characters with letter and digit', () => expect(isValidPassword('abc12345')).toBeTruthy());
  test('rejects seven characters', () => expect(isValidPassword('abc1234')).toBe(false));
  test('rejects digits only', () => expect(isValidPassword('12345678')).toBeFalsy());
  test('rejects letters only', () => expect(isValidPassword('abcdefgh')).toBe(false));
  test('accepts Cyrillic letter and digit', () => expect(isValidPassword('пароль12')).toBe(true));
  test.each([null, undefined, 12345678, {}, []])('rejects type %p', input => expect(isValidPassword(input)).toBe(false));
});
describe('isValidAge', () => {
  test('accepts lower boundary', () => expect(isValidAge(14)).toBeTruthy());
  test('accepts upper boundary', () => expect(isValidAge(120)).toBe(true));
  test('rejects below lower boundary', () => expect(isValidAge(13)).toBeFalsy());
  test('rejects above upper boundary', () => expect(isValidAge(121)).toBe(false));
  test('rejects fraction', () => expect(isValidAge(18.5)).toBe(false));
  test.each([null, undefined, '18', {}, NaN, Infinity, true])('rejects type/value %p', input => expect(isValidAge(input)).toBe(false));
});
describe('validateUser', () => {
  test('accepts valid registration', () => expect(validateUser({email:'student@example.com',password:'abc12345',age:18})).toEqual({isValid:true,errors:[]}));
  test('returns all errors in field order', () => expect(validateUser({email:'student',password:'123',age:10})).toEqual({isValid:false,errors:['Некорректный email','Некорректный пароль','Некорректный возраст']}));
  test.each([null, undefined, [], 42, {}])('rejects missing fields in %p', input => expect(validateUser(input).errors).toHaveLength(3));
  test('returns only the failed field', () => expect(validateUser({email:'a@b.com',password:'abcdefgh',age:14})).toEqual({isValid:false,errors:['Некорректный пароль']}));
});
