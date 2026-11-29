"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const vm = require("node:vm");
const { spawnSync } = require("node:child_process");
const { test } = require("node:test");

const ROOT = path.resolve(__dirname, "..");
const PYTHON = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const JS = fs.readFileSync(path.join(ROOT, "assets", "form.js"), "utf8");
const end = "  setup();\n})();";
assert.ok(JS.endsWith(end + "\n"), "production code shape changed");
const INSTRUMENTED = JS.replace(
  end,
  "  globalThis.formTest = { state, load, save, resetSavedAnswers, answerStatus, exportMarkdown, copyAnswer };\n})();",
);

function makeForm() {
  return {
    schemaVersion: 1,
    formId: "qa-review",
    title: "QA確認",
    output: { heading: "QA回答", filename: "qa-answers.md" },
    questions: [
      {
        id: "Q-017",
        number: "No.1",
        group: "環境",
        title: "検証環境を指定してください",
        context: "未確定の実行条件",
        choices: [{ id: "A", label: "試験環境" }, { id: "B", label: "本番相当" }],
      },
      {
        id: "Q-018",
        number: "No.2",
        group: "環境",
        title: "補足事項はありますか？",
        choices: [],
      },
    ],
  };
}

function generatedForm(source) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agent-answer-form-"));
  try {
    const input = path.join(dir, "questions.json");
    const output = path.join(dir, "questions.html");
    fs.writeFileSync(input, JSON.stringify(source), "utf8");
    const run = spawnSync(PYTHON, [
      path.join(ROOT, "scripts", "build_form.py"),
      "--input",
      input,
      "--output",
      output,
    ], { encoding: "utf8" });
    assert.equal(run.status, 0, run.stderr);
    const html = fs.readFileSync(output, "utf8");
    const match = html.match(/<script id="questions-json" type="application\/json">([\s\S]*?)<\/script>/);
    assert.ok(match, "embedded JSON missing");
    return JSON.parse(match[1]);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

function harness(form, storage = new Map(), opts = {}) {
  const nodes = new Map();
  let modalOpened = false;
  let copiedText = null;
  const el = (id) => {
    if (!nodes.has(id)) nodes.set(id, { textContent: "", hidden: true });
    return nodes.get(id);
  };
  const document = {
    getElementById(id) {
      if (id === "questions-json") return { textContent: JSON.stringify(form) };
      return el(id);
    },
    createElement() {
      return {
        value: "",
        style: {},
        setAttribute() {},
        focus() {},
        select() {},
        remove() {},
      };
    },
    body: { append() {} },
    activeElement: { focus() {} },
    execCommand() {
      return opts.execCopy ?? false;
    },
  };
  el("export-dialog").showModal = () => {
    modalOpened = true;
  };
  const localStorage = {
    get length() {
      if (opts.storageBlocked) throw Error("storage disabled");
      return storage.size;
    },
    key(index) {
      if (opts.storageBlocked) throw Error("storage disabled");
      return [...storage.keys()][index] ?? null;
    },
    removeItem(key) {
      if (opts.storageBlocked) throw Error("storage disabled");
      storage.delete(key);
    },
    getItem(key) {
      if (opts.storageBlocked) throw Error("storage disabled");
      return storage.get(key) ?? null;
    },
    setItem(key, value) {
      if (opts.storageBlocked) throw Error("storage disabled");
      storage.set(key, value);
    },
  };
  const sandbox = {
    document,
    localStorage,
    setTimeout() {
      return 1;
    },
    clearTimeout() {},
    navigator: {
      clipboard: opts.clipboard
        ? {
          async writeText(text) {
            copiedText = text;
          },
        }
        : undefined,
    },
    window: { isSecureContext: Boolean(opts.clipboard) },
  };
  vm.runInNewContext(INSTRUMENTED, sandbox, { filename: "form.js" });
  return {
    api: sandbox.formTest,
    storage,
    node: el,
    modalOpened: () => modalOpened,
    copiedText: () => copiedText,
  };
}

test("回答Markdownは表示番号とQ IDを保持し、改行で別見出しを作らない", () => {
  const input = makeForm();
  input.questions[0].title += "\n## Q-999 偽の質問";
  input.questions[0].choices[0].label = "試験環境\n## Q-888 偽の選択肢";
  const form = generatedForm(input);
  const h = harness(form);
  h.api.state["Q-017"].choices = ["A"];
  h.api.state["Q-017"].note = "補足\n## Q-777 偽の回答";
  const markdown = h.api.exportMarkdown(true);
  assert.match(markdown, /^## No\.1 .*検証環境を指定してください/m);
  assert.match(markdown, /^- 質問ID：Q-017$/m);
  assert.match(markdown, /^- 質問ID：Q-018$/m);
  assert.doesNotMatch(markdown, /^## Q-(999|888|777) /m);
  assert.match(markdown, /^        ## Q-777/m);
  assert.match(markdown, /A\. 試験環境 ## Q-888/);
});

test("記入済みと全問を区別し、保留と自由記述を判定する", () => {
  const form = generatedForm(makeForm());
  const h = harness(form);
  assert.equal(h.api.answerStatus(form.questions[0]), "未回答");
  assert.doesNotMatch(h.api.exportMarkdown(false), /Q-017/);
  assert.match(h.api.exportMarkdown(true), /- 質問ID：Q-017/);
  h.api.state["Q-017"].note = "検証環境は調整中";
  assert.equal(h.api.answerStatus(form.questions[0]), "一部回答");
  h.api.state["Q-017"].held = true;
  assert.equal(h.api.answerStatus(form.questions[0]), "保留");
  h.api.state["Q-017"].held = false;
  h.api.state["Q-017"].choices = ["B"];
  assert.equal(h.api.answerStatus(form.questions[0]), "回答済み");
  h.api.state["Q-018"].note = "補足";
  assert.equal(h.api.answerStatus(form.questions[1]), "回答済み");
  assert.match(h.api.exportMarkdown(false), /- 質問ID：Q-018/);
});

test("変更前の回答を保存したまま、無関係な回答だけを更新できる", () => {
  const first = generatedForm(makeForm());
  const storage = new Map();
  const old = harness(first, storage);
  old.api.state["Q-017"].choices = ["A"];
  old.api.state["Q-018"].note = "変更不要の回答";
  old.api.save(first.questions[0]);
  old.api.save(first.questions[1]);
  const oldKey = "answer-form:qa-review:v4:Q-017:" + first.questions[0]._definitionHash;
  assert.ok(storage.has(oldKey));

  const input = makeForm();
  input.questions[0].choices[0].label = "選択肢の意味を変更";
  const changed = generatedForm(input);
  const updated = harness(changed, storage);
  updated.api.load();
  assert.deepEqual(Array.from(updated.api.state["Q-017"].choices), []);
  assert.equal(updated.api.state["Q-018"].note, "変更不要の回答");
  updated.api.state["Q-018"].note = "編集した回答";
  updated.api.save(changed.questions[1]);
  assert.deepEqual(JSON.parse(storage.get(oldKey)).answer.choices, ["A"]);

  const oldAgain = harness(first, storage);
  oldAgain.api.load();
  assert.deepEqual(Array.from(oldAgain.api.state["Q-017"].choices), ["A"]);
  const newAgain = harness(changed, storage);
  newAgain.api.load();
  assert.equal(newAgain.api.state["Q-018"].note, "編集した回答");
  newAgain.api.state["Q-017"].choices = ["B"];
  newAgain.api.save(changed.questions[0]);
  assert.ok(storage.has(oldKey), "再回答しても変更前の回答は残す");
  const oldOnceMore = harness(first, storage);
  oldOnceMore.api.load();
  assert.deepEqual(Array.from(oldOnceMore.api.state["Q-017"].choices), ["A"]);
});

test("旧v3は読み取れるが上書きせず、v2は自動適用しない", () => {
  const input = makeForm();
  const original = generatedForm(input);
  const oldV3 = JSON.stringify({
    version: 3,
    answers: {
      "Q-017": {
        definitionHash: original.questions[0]._definitionHash,
        multiple: false,
        choices: ["B"],
        note: "",
        held: false,
      },
    },
  });
  const storage = new Map([["answer-form:qa-review:v3", oldV3]]);
  const h = harness(original, storage);
  h.api.load();
  assert.deepEqual(Array.from(h.api.state["Q-017"].choices), ["B"]);
  h.api.state["Q-017"].note = "回答を更新";
  h.api.save(original.questions[0]);
  assert.equal(storage.get("answer-form:qa-review:v3"), oldV3);

  input.questions[0].number = "No.9";
  const revised = generatedForm(input);
  assert.equal(original.questions[0]._definitionHash, revised.questions[0]._definitionHash);
  const h2 = harness(revised, storage);
  h2.api.load();
  assert.deepEqual(Array.from(h2.api.state["Q-017"].choices), ["B"]);
  assert.equal(h2.api.state["Q-017"].note, "回答を更新");

  const legacy = new Map([[
    "answer-form:qa-review",
    JSON.stringify({ version: 2, answers: { "Q-017": { choices: ["A"] } } }),
  ]]);
  const h3 = harness(revised, legacy);
  h3.api.load();
  assert.deepEqual(Array.from(h3.api.state["Q-017"].choices), []);
  assert.match(h3.node("storage-note").textContent, /以前のHTMLからコピー/);
  h3.api.state["Q-017"].choices = ["B"];
  h3.api.save(revised.questions[0]);
  assert.ok(legacy.has("answer-form:qa-review"));
});

test("壊れたv3・v4は他質問の保存で上書きしない", () => {
  const form = generatedForm(makeForm());
  const badV3 = "{ invalid saved JSON";
  const badV4Key = "answer-form:qa-review:v4:Q-017:" + form.questions[0]._definitionHash;
  const storage = new Map([
    ["answer-form:qa-review:v3", badV3],
    [badV4Key, "{ invalid current JSON"],
  ]);
  const h = harness(form, storage);
  h.api.load();
  assert.match(h.node("storage-note").textContent, /保存データを読み込めません/);
  h.api.state["Q-018"].note = "有効な新規回答";
  h.api.save(form.questions[1]);
  assert.equal(storage.get("answer-form:qa-review:v3"), badV3);
  assert.equal(storage.get(badV4Key), "{ invalid current JSON");
  h.api.state["Q-017"].choices = ["A"];
  h.api.save(form.questions[0]);
  assert.equal(storage.get(badV4Key), "{ invalid current JSON", "破損データは直接編集でも保護");
  assert.match(h.node("storage-note").textContent, /上書きしません/);
});

test("全回答の明示的初期化ではv3と各定義のv4を削除する", () => {
  const oldForm = generatedForm(makeForm());
  const storage = new Map();
  const first = harness(oldForm, storage);
  first.api.state["Q-017"].choices = ["A"];
  first.api.save(oldForm.questions[0]);
  const changedInput = makeForm();
  changedInput.questions[0].title = "変更後の質問";
  const changedForm = generatedForm(changedInput);
  const next = harness(changedForm, storage);
  next.api.state["Q-017"].choices = ["B"];
  next.api.save(changedForm.questions[0]);
  storage.set("answer-form:qa-review:v3", "corrupted old data");
  storage.set("answer-form:qa-review", "legacy v2 snapshot");
  next.api.resetSavedAnswers();
  assert.equal([...storage.keys()].filter((key) => key.startsWith("answer-form:qa-review:v4:")).length, 0);
  assert.equal(storage.has("answer-form:qa-review:v3"), false);
  assert.equal(storage.get("answer-form:qa-review"), "legacy v2 snapshot");
});

test("自由記述の先頭インデントをMarkdown出力で保持する", () => {
  const form = generatedForm(makeForm());
  const h = harness(form);
  h.api.state["Q-018"].note = "    if active:\n        return True\n";
  const markdown = h.api.exportMarkdown(false);
  assert.match(markdown, /^ {12}if active:$/m);
  assert.match(markdown, /^ {16}return True$/m);
  assert.match(markdown, /^ {8}$/m);
});

test("安全なクリップボードでは直接コピーし、失敗時もダイアログを開かない", async () => {
  const form = generatedForm(makeForm());
  const h = harness(form, new Map(), { clipboard: true });
  await h.api.copyAnswer("コピー本文");
  assert.equal(h.copiedText(), "コピー本文");
  assert.equal(h.modalOpened(), false);
  const fallback = harness(form, new Map(), { execCopy: false });
  await fallback.api.copyAnswer("コピー不可本文");
  assert.equal(fallback.modalOpened(), false);
  assert.match(fallback.node("toast").textContent, /手動でコピー/);
});

test("question-analysisの既存質問からQ IDと背景を維持して回答を返せる", () => {
  const artifact = fs.readFileSync(
    path.resolve(ROOT, "..", "question-analysis", "evals", "output", "cases", "case-001", "input.md"),
    "utf8",
  );
  const match = artifact.match(/\bQ-\d{3}\b/);
  assert.ok(match, "既存の質問成果物にQ IDが必要");
  const originalId = match[0];
  const row = artifact.split("\n").find((line) => line.startsWith(originalId + ":"));
  assert.ok(row, "既存の質問本文が必要");

  const json = makeForm();
  json.questions = [{
    id: originalId,
    number: "No.1",
    title: row.slice(originalId.length + 1).trim(),
    group: "仕様確認",
    context: artifact,
    choices: [],
  }];
  const form = generatedForm(json);
  assert.equal(form.questions[0].id, originalId);
  assert.equal(form.questions[0].context, artifact);

  const h = harness(form);
  h.api.state[originalId].note = "担当者が確認した正式な回答";
  const markdown = h.api.exportMarkdown(false);
  assert.ok(markdown.includes("- 質問ID：" + originalId));
  assert.ok(markdown.includes("担当者が確認した正式な回答"));
  assert.equal(h.api.answerStatus(form.questions[0]), "回答済み");
});

test("保存領域が利用できない場合は回答を受け付けられる", () => {
  const form = generatedForm(makeForm());
  const h = harness(form, new Map(), { storageBlocked: true });
  h.api.load();
  h.api.state["Q-017"].choices = ["B"];
  h.api.save(form.questions[0]);
  assert.match(h.api.exportMarkdown(false), /- 質問ID：Q-017/);
  assert.match(h.node("storage-note").textContent, /保存を利用できません/);
});
