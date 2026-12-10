'use strict';

// Lightweight live identifier analysis for the SIMPLE VS Code extension.
// Keep these names aligned with the registries and grammar in simple.py.
const KEYWORDS = new Set([
  'set', 'let', 'create', 'increase', 'decrease', 'show', 'ask', 'if', 'else', 'end',
  'repeat', 'until', 'while', 'do', 'for', 'each', 'in', 'add', 'remove', 'insert',
  'define', 'function', 'validation', 'call', 'return', 'break', 'continue',
  'import', 'as', 'read', 'file', 'write', 'append', 'try', 'except', 'true',
  'false', 'not', 'and', 'or', 'minus', 'from', 'with', 'between', 'and',
  'required', 'choose', 'choice', 'number', 'user', 'text', 'until'
]);

// These names come from simple.py's BUILTIN_FEATURES registry.
const BUILTINS = new Set([
  'type_of', 'to_text', 'to_number', 'contains', 'index_of', 'keys', 'values',
  'length'
]);

const METHODS = new Set([
  'append', 'insert', 'remove', 'index', 'index_of', 'contains', 'set', 'get',
  'keys', 'values'
]);

function similarity(a, b) {
  // Normalized Levenshtein similarity. Kept deterministic for editor feedback.
  const left = String(a);
  const right = String(b);
  if (left === right) return 1;
  if (!left.length || !right.length) return 0;
  // Damerau-Levenshtein treats an adjacent transposition (shwo/show) as
  // one edit, which is a common typing mistake in source code.
  const matrix = Array.from({ length: left.length + 1 }, () =>
    Array(right.length + 1).fill(0)
  );
  for (let i = 0; i <= left.length; i += 1) matrix[i][0] = i;
  for (let j = 0; j <= right.length; j += 1) matrix[0][j] = j;
  for (let i = 1; i <= left.length; i += 1) {
    for (let j = 1; j <= right.length; j += 1) {
      const cost = left[i - 1] === right[j - 1] ? 0 : 1;
      matrix[i][j] = Math.min(
        matrix[i - 1][j] + 1,
        matrix[i][j - 1] + 1,
        matrix[i - 1][j - 1] + cost
      );
      if (i > 1 && j > 1 && left[i - 1] === right[j - 2] && left[i - 2] === right[j - 1]) {
        matrix[i][j] = Math.min(matrix[i][j], matrix[i - 2][j - 2] + 1);
      }
    }
  }
  return 1 - matrix[left.length][right.length] / Math.max(left.length, right.length);
}

function bestMatch(word, candidates, threshold = 0.60) {
  let best = null;
  let score = 0;
  for (const candidate of candidates) {
    const candidateScore = similarity(word.toLowerCase(), candidate.toLowerCase());
    if (candidateScore > score) {
      best = candidate;
      score = candidateScore;
    }
  }
  return score >= threshold ? { value: best, confidence: Number(score.toFixed(3)) } : null;
}

function stripComment(line) {
  let quote = null;
  let escaped = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (quote) {
      if (escaped) escaped = false;
      else if (ch === '\\') escaped = true;
      else if (ch === quote) quote = null;
    } else if (ch === '"' || ch === "'") {
      quote = ch;
    } else if (ch === '#') {
      return line.slice(0, i);
    }
  }
  return line;
}

function analyze(source, threshold = 0.60) {
  const lines = String(source).split(/\r?\n/);
  const declared = new Set();
  const functions = new Set();
  const tokensByLine = lines.map((line, lineIndex) => {
    const code = stripComment(line);
    const tokens = [];
    const pattern = /[A-Za-z_][A-Za-z0-9_]*|[(){}\[\],.:]|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g;
    let match;
    while ((match = pattern.exec(code)) !== null) {
      const value = match[0];
      if (value.startsWith('"') || value.startsWith("'")) continue;
      tokens.push({ value, start: match.index, end: match.index + value.length, line: lineIndex });
    }
    return { code, tokens };
  });

  // Collect declarations before checking references, allowing forward calls.
  for (const { tokens } of tokensByLine) {
    for (let i = 0; i < tokens.length; i += 1) {
      const word = tokens[i].value.toLowerCase();
      const next = tokens[i + 1];
      if ((word === 'let' || word === 'set' || word === 'create') && next) declared.add(next.value);
      if (word === 'define' && next && ['function', 'validation'].includes(next.value.toLowerCase()) && tokens[i + 2]) {
        functions.add(tokens[i + 2].value);
        // Function parameters are valid names too; recognize them before
        // checking references so they are not mistaken for misspellings.
        let parameterIndex = i + 3;
        if (tokens[parameterIndex] && tokens[parameterIndex].value === '(') {
          parameterIndex += 1;
          while (tokens[parameterIndex] && tokens[parameterIndex].value !== ')') {
            if (/^[A-Za-z_][A-Za-z0-9_]*$/.test(tokens[parameterIndex].value)) {
              declared.add(tokens[parameterIndex].value);
            }
            parameterIndex += 1;
          }
        }
      }
      if (word === 'except' && next && next.value.toLowerCase() !== 'end') {
        declared.add(next.value);
      }
      if (word === 'ask') {
        const forIndex = tokens.findIndex((token, index) => index > i && token.value.toLowerCase() === 'for');
        if (forIndex >= 0 && tokens[forIndex + 1]) declared.add(tokens[forIndex + 1].value);
      }
      if (word === 'for' && next) {
        const loopName = next.value.toLowerCase() === 'each' ? tokens[i + 2] : next;
        const inToken = next.value.toLowerCase() === 'each' ? tokens[i + 3] : tokens[i + 1];
        if (loopName && inToken && inToken.value.toLowerCase() === 'in') declared.add(loopName.value);
      }
    }
  }

  const decorations = [];
  const diagnostics = [];
  const suggestions = [];

  for (const { code, tokens } of tokensByLine) {
    if (!tokens.length) continue;
    const first = tokens[0];
    const firstLower = first.value.toLowerCase();
    const isDeclarationName = ['let', 'set', 'create'].includes(firstLower);

    for (let i = 0; i < tokens.length; i += 1) {
      const token = tokens[i];
      const lower = token.value.toLowerCase();
      const previous = tokens[i - 1];
      const next = tokens[i + 1];
      const isMember = code.slice(0, token.start).trimEnd().endsWith('.');
      const isCall = /^\s*\(/.test(code.slice(token.end));

      if (KEYWORDS.has(lower) || BUILTINS.has(token.value) || functions.has(token.value) || declared.has(token.value) || (isMember && METHODS.has(token.value))) {
        decorations.push({ line: token.line, start: token.start, end: token.end, kind: 'correct', confidence: 1 });
        continue;
      }

      // Diagnose only likely language positions. Ordinary user-defined names are not
      // marked red merely because they are absent from the standard library.
      let candidates = [];
      let reason = '';
      if (isCall && !isMember) {
        candidates = [...BUILTINS, ...functions];
        reason = 'Unknown function';
      } else if (i === 0 && !isDeclarationName && !isMember) {
        candidates = [...KEYWORDS].filter((word) => word.length > 1);
        reason = 'Unknown SIMPLE command';
      } else if (previous && ['show', 'return', 'not'].includes(previous.value.toLowerCase())) {
        candidates = [...declared, ...functions, ...BUILTINS];
        reason = 'Unknown name';
      }

      if (candidates.length) {
        const match = bestMatch(token.value, candidates, threshold);
        // A valid prefix is normal while the user is still typing; do not flag it.
        const isKnownPrefix = match && match.value.toLowerCase().startsWith(token.value.toLowerCase());
        if (match && match.value !== token.value && !isKnownPrefix) {
          const diagnostic = {
            line: token.line,
            start: token.start,
            end: token.end,
            word: token.value,
            suggestion: match.value,
            confidence: match.confidence,
            message: `${reason}: '${token.value}'. Did you mean '${match.value}'? (${Math.round(match.confidence * 100)}% confidence)`
          };
          diagnostics.push(diagnostic);
          suggestions.push(diagnostic);
          decorations.push({ ...diagnostic, kind: 'incorrect' });
        }
      }
    }
  }

  return { decorations, diagnostics, suggestions, threshold };
}

module.exports = { analyze, similarity, bestMatch, KEYWORDS, BUILTINS, METHODS };
