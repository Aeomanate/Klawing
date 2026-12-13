#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const resolve = require("./resolve-ci-config.js");

async function runCase(request, options = {}) {
  const workspace = fs.mkdtempSync(path.join(os.tmpdir(), "klawing-ci-config-"));
  fs.mkdirSync(path.join(workspace, ".github"), { recursive: true });
  fs.writeFileSync(path.join(workspace, ".github/ci-config.json"),
    JSON.stringify({ schema_version: 1, request }, null, 2) + "\n");
  const outputs = {};
  const calls = [];
  const eventSha = options.eventSha || "a".repeat(40);
  const resetSha = options.resetSha || "b".repeat(40);
  let refCalls = 0;
  const github = {
    rest: {
      git: {
        getRef: async (args) => {
          calls.push(["getRef", args]);
          refCalls += 1;
          const sha = refCalls === 1 ? (options.branchHead || eventSha) :
            (options.afterResetHead || resetSha);
          return { data: { object: { sha } } };
        }
      },
      repos: {
        getContent: async (args) => {
          calls.push(["getContent", args]);
          return { data: { sha: "c".repeat(40) } };
        },
        createOrUpdateFileContents: async (args) => {
          calls.push(["createOrUpdateFileContents", args]);
          return { data: { commit: { sha: resetSha } } };
        }
      }
    }
  };
  const context = {
    sha: eventSha,
    ref: options.ref || "refs/heads/harness/ci-snapshot",
    eventName: "push",
    repo: { owner: "Aeomanate", repo: "Klawing" }
  };
  const core = {
    setOutput: (name, value) => { outputs[name] = value; },
    info: () => {}
  };

  const previousWorkspace = process.env.GITHUB_WORKSPACE;
  process.env.GITHUB_WORKSPACE = workspace;
  try {
    await resolve({ github, context, core });
  } finally {
    if (previousWorkspace === undefined) delete process.env.GITHUB_WORKSPACE;
    else process.env.GITHUB_WORKSPACE = previousWorkspace;
    fs.rmSync(workspace, { recursive: true, force: true });
  }
  return { outputs, calls };
}

async function expectFailure(request, options, pattern) {
  const original = process.env.GITHUB_WORKSPACE;
  const workspace = fs.mkdtempSync(path.join(os.tmpdir(), "klawing-ci-config-fail-"));
  fs.mkdirSync(path.join(workspace, ".github"), { recursive: true });
  fs.writeFileSync(path.join(workspace, ".github/ci-config.json"),
    JSON.stringify({ schema_version: 1, request }, null, 2) + "\n");
  process.env.GITHUB_WORKSPACE = workspace;
  const sha = "a".repeat(40);
  let refCalls = 0;
  const github = { rest: {
    git: { getRef: async () => ({ data: { object: { sha: ++refCalls === 1 ? (options.branchHead || sha) : (options.afterResetHead || "b".repeat(40)) } } }) },
    repos: {
      getContent: async () => ({ data: { sha: "c".repeat(40) } }),
      createOrUpdateFileContents: async () => ({ data: { commit: { sha: "b".repeat(40) } } })
    }
  } };
  try {
    await assert.rejects(resolve({
      github,
      context: { sha, ref: options.ref || "refs/heads/harness/ci-snapshot", eventName: "push", repo: { owner: "Aeomanate", repo: "Klawing" } },
      core: { setOutput: () => {}, info: () => {} }
    }), pattern);
  } finally {
    if (original === undefined) delete process.env.GITHUB_WORKSPACE;
    else process.env.GITHUB_WORKSPACE = original;
    fs.rmSync(workspace, { recursive: true, force: true });
  }
}

(async () => {
  const idle = await runCase(null);
  assert.deepEqual(idle.outputs, {
    snapshot_requested: "false",
    checkout_sha: "a".repeat(40)
  });
  assert.equal(idle.calls.length, 0, "null request must not call GitHub write APIs");

  const requested = await runCase({ mode: "snapshot" });
  assert.equal(requested.outputs.snapshot_requested, "true");
  assert.equal(requested.outputs.checkout_sha, "b".repeat(40));
  const write = requested.calls.find(([name]) => name === "createOrUpdateFileContents")[1];
  assert.match(write.message, /\[skip ci\]/, "consumption commit must not recursively start CI");
  assert.deepEqual(JSON.parse(Buffer.from(write.content, "base64").toString("utf8")), {
    schema_version: 1,
    request: null
  });

  await expectFailure({ mode: "snapshot" }, { branchHead: "d".repeat(40) }, /Stale run/);
  await expectFailure({ mode: "snapshot" }, { afterResetHead: "e".repeat(40) }, /Branch advanced/);
  await expectFailure({ mode: "release" }, {}, /One-shot request mode/);
  await expectFailure({ mode: "snapshot" }, { ref: "refs/tags/v1" }, /branch ref/);

  console.log("CI config resolver tests passed (idle, consume, skip-CI, stale, race, schema, ref).");
})().catch((error) => {
  console.error(error.stack || error);
  process.exitCode = 1;
});
