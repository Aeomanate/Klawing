#!/usr/bin/env node
"use strict";
const fs = require("fs");
const path = require("path");
module.exports = async ({ github, context, core }) => {
  const fail = (message) => { throw new Error("[repo-snapshot] " + message); };
  const configPath = ".github/ci-config.json";
  const absolutePath = path.join(process.env.GITHUB_WORKSPACE, configPath);
  let config;
  try { config = JSON.parse(fs.readFileSync(absolutePath, "utf8")); }
  catch (error) { fail("Cannot read " + configPath + ": " + error.message); }
  if (config.schema_version !== 1 ||
      !(config.request === null ||
        (config.request && typeof config.request === "object" && !Array.isArray(config.request)))) {
    fail("Invalid config schema");
  }
  let checkoutSha = context.sha;
  if (context.eventName === "workflow_dispatch") {
    if (config.request !== null) fail("A pending one-shot request exists; let its push run consume it first");
  } else {
    if (!config.request || config.request.mode !== "snapshot" ||
        Object.keys(config.request).some((key) => key !== "mode")) {
      fail('Push-triggered request must be exactly { mode: "snapshot" }');
    }
    const prefix = "refs/heads/";
    if (!context.ref.startsWith(prefix)) fail("Snapshot requests require a branch ref");
    const branch = context.ref.slice(prefix.length);
    const { owner, repo } = context.repo;
    const currentRef = await github.rest.git.getRef({ owner, repo, ref: "heads/" + branch });
    if (currentRef.data.object.sha !== context.sha) fail("Stale run: branch head differs from the triggering commit");
    const file = await github.rest.repos.getContent({ owner, repo, path: configPath, ref: branch });
    if (Array.isArray(file.data) || !file.data.sha) fail("Cannot resolve the config blob on " + branch);
    const cleared = { ...config, request: null };
    const content = Buffer.from(JSON.stringify(cleared, null, 2) + "\n", "utf8").toString("base64");
    const reset = await github.rest.repos.createOrUpdateFileContents({
      owner, repo, path: configPath, branch, sha: file.data.sha,
      message: "[CI request consumed] Reset repository snapshot request", content
    });
    const afterReset = await github.rest.git.getRef({ owner, repo, ref: "heads/" + branch });
    if (afterReset.data.object.sha !== reset.data.commit.sha) {
      fail("Branch advanced while consuming the request; re-arm the snapshot request");
    }
    checkoutSha = reset.data.commit.sha;
    core.info("[repo-snapshot] consumed request; exact snapshot commit=" + checkoutSha);
  }
  core.setOutput("checkout_sha", checkoutSha);
  core.info("[repo-snapshot] event=" + context.eventName + " commit=" + checkoutSha);
};
