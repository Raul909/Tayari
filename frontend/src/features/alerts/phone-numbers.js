// Loose E.164 check (+ then 8-15 digits): enough to catch a typo or a pasted
// wrong thing before it reaches Twilio and costs a message.
const PHONE_NUMBER = /^\+[1-9]\d{7,14}$/;

/** The numbers in a comma-separated list, or an Error fit to show. */
export function parsePhoneNumbers(text) {
  const numbers = text
    .split(',')
    .map((number) => number.trim())
    .filter(Boolean);
  if (!numbers.length) throw new Error('Enter at least one phone number.');

  const invalid = numbers.filter((number) => !PHONE_NUMBER.test(number));
  if (invalid.length) {
    throw new Error(`Use international format, e.g. +254712345678: ${invalid.join(', ')}`);
  }
  return numbers;
}
