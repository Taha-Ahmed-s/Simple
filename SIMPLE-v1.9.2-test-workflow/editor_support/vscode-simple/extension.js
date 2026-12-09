'use strict';

const vscode = require('vscode');
const { analyze } = require('./analyzer');

let correctDecoration;
let incorrectDecoration;
let suggestionDecoration;
let diagnosticCollection;
let timer;

function refresh(document, editor) {
  if (!document || document.languageId !== 'simple') return;
  const result = analyze(document.getText(), 0.60);
  const correct = [];
  const incorrect = [];
  const suggestions = [];
  const diagnostics = [];

  for (const item of result.decorations) {
    const range = new vscode.Range(item.line, item.start, item.line, item.end);
    if (item.kind === 'correct') correct.push(range);
    if (item.kind === 'incorrect') {
      incorrect.push(range);
      const diagnostic = new vscode.Diagnostic(
        range,
        item.message,
        vscode.DiagnosticSeverity.Warning
      );
      diagnostic.source = 'SIMPLE live analyzer';
      diagnostic.code = 'simple-possible-typo';
      diagnostics.push(diagnostic);
      suggestions.push({
        range: new vscode.Range(item.line, item.end, item.line, item.end),
        renderOptions: { after: { contentText: `  → ${item.suggestion}`, color: '#35A853', fontStyle: 'italic' } }
      });
    }
  }

  diagnosticCollection.set(document.uri, diagnostics);
  const activeEditor = editor || vscode.window.visibleTextEditors.find((entry) => entry.document.uri.toString() === document.uri.toString());
  if (activeEditor) {
    activeEditor.setDecorations(correctDecoration, correct);
    activeEditor.setDecorations(incorrectDecoration, incorrect);
    activeEditor.setDecorations(suggestionDecoration, suggestions);
  }
}

function scheduleRefresh(document) {
  clearTimeout(timer);
  timer = setTimeout(() => {
    for (const editor of vscode.window.visibleTextEditors) {
      if (editor.document.uri.toString() === document.uri.toString()) refresh(document, editor);
    }
    if (!vscode.window.visibleTextEditors.some((editor) => editor.document.uri.toString() === document.uri.toString())) refresh(document);
  }, 120);
}

function activate(context) {
  correctDecoration = vscode.window.createTextEditorDecorationType({ color: '#35A853' });
  incorrectDecoration = vscode.window.createTextEditorDecorationType({ color: '#E53935', textDecoration: 'underline wavy #E53935' });
  suggestionDecoration = vscode.window.createTextEditorDecorationType({});
  diagnosticCollection = vscode.languages.createDiagnosticCollection('simple');

  context.subscriptions.push(
    correctDecoration,
    incorrectDecoration,
    suggestionDecoration,
    diagnosticCollection,
    vscode.workspace.onDidOpenTextDocument((document) => scheduleRefresh(document)),
    vscode.workspace.onDidChangeTextDocument((event) => scheduleRefresh(event.document)),
    vscode.window.onDidChangeActiveTextEditor((editor) => {
      if (editor && editor.document.languageId === 'simple') refresh(editor.document, editor);
    }),
    vscode.languages.registerCodeActionsProvider({ language: 'simple' }, {
      provideCodeActions(document, range, codeActionContext) {
        const actions = [];
        for (const diagnostic of codeActionContext.diagnostics) {
          if (diagnostic.code !== 'simple-possible-typo') continue;
          const match = diagnostic.message.match(/Did you mean '([^']+)'/);
          if (!match) continue;
          const action = new vscode.CodeAction(`Replace with '${match[1]}'`, vscode.CodeActionKind.QuickFix);
          action.diagnostics = [diagnostic];
          action.edit = new vscode.WorkspaceEdit();
          action.edit.replace(document.uri, diagnostic.range, match[1]);
          actions.push(action);
        }
        return actions;
      }
    })
  );

  for (const document of vscode.workspace.textDocuments) scheduleRefresh(document);
}

function deactivate() {
  clearTimeout(timer);
  if (diagnosticCollection) diagnosticCollection.dispose();
}

module.exports = { activate, deactivate };
