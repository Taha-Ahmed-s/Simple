'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { analyze, similarity, bestMatch } = require('../analyzer');

test('known SIMPLE keywords and built-ins are marked correct', () => {
  const result = analyze('show length("hello")');
  assert.ok(result.decorations.some((item) => item.kind === 'correct' && item.start === 0 && item.end === 4));
  assert.ok(result.decorations.some((item) => item.kind === 'correct' && item.start === 5 && item.end === 11));
  assert.equal(result.diagnostics.length, 0);
});

test('likely misspelled command gets red diagnostic and green suggestion', () => {
  const result = analyze('shwo "hello"');
  assert.equal(result.diagnostics.length, 1);
  assert.equal(result.diagnostics[0].word, 'shwo');
  assert.equal(result.diagnostics[0].suggestion, 'show');
  assert.ok(result.diagnostics[0].confidence >= 0.60);
  assert.equal(result.decorations.find((item) => item.kind === 'incorrect').suggestion, 'show');
});

test('function typo is checked against built-ins and declared functions', () => {
  const result = analyze('define function greet():\n    show "hi"\ngreett()');
  assert.equal(result.diagnostics.length, 1);
  assert.equal(result.diagnostics[0].suggestion, 'greet');
});

test('unknown identifiers are not automatically treated as errors', () => {
  const result = analyze('show customer_name');
  assert.equal(result.diagnostics.length, 0);
});

test('comments and quoted text are ignored', () => {
  const result = analyze('# shwo\nshow "shwo"');
  assert.equal(result.diagnostics.length, 0);
});

test('confidence threshold is enforced', () => {
  assert.ok(similarity('shwo', 'show') >= 0.60);
  assert.equal(bestMatch('xyzq', ['show', 'define'], 0.60), null);
  assert.equal(analyze('shwo "x"', 0.99).diagnostics.length, 0);
});

test('unfinished prefixes of known names are not reported as errors', () => {
  assert.equal(analyze('sho "hello"').diagnostics.length, 0);
  assert.equal(analyze('to_tex("hello")').diagnostics.length, 0);
});
