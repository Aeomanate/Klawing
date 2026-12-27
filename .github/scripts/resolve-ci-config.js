#!/usr/bin/env node
"use strict";

const fs = require("fs");
const path = require("path");

module.exports = async ({ github, context, core }) => {
  const fail = (message) => { throw new Error("[ci-config] " + message); };
  const configPath = ".github/ci-config.json";
  const absolutePath = path.join(process.env.GITHUB_WORKSPACE, configPath);
  let config;

  try {
    config = JSON.parse(fs.readFileSync(absolutePath, "utf8"));
  } catch (error) {
    fail("Cannot read " + configPath + ": " + error.message);
  }

  if (config.schema_version !== 1 ||
      !(config.request === null ||
        (config.request && typeof config.request === "object" && !Array.isArray(config.request)))) {
    fail("Invalid config schema; request must be null or an object");
  }

  let checkoutSha = context.sha;
  let snapshotRequested = false;

  if (config.request !== null) {
    if (config.request.mode !== "snapshot") {
      fail("One-shot request mode must be snapshot");
    }

    const prefix = "refs/heads/";
    if (!context.ref.startsWith(prefix)) {
      fail("Snapshot requests require a branch ref, got " + context.ref);
    }

    const branch = context.ref.slice(prefix.length);
    const { owner, repo } = context.repo;
    const ref = await github.rest.git.getRef({ owner, repo, ref: "heads/" + branch });

    if (ref.data.object.sha !== context.sha) {
      fail("Stale run: branch head " + ref.data.object.sha +
        " differs from event SHA " + context.sha);
    }

    const file = await github.rest.repos.getContent({ owner, repo, path: configPath, ref: branch });
    if (Array.isArray(file.data) || !file.data.sha) {
      fail("Cannot resolve the current config blob on " + branch);
    }

    const cleared = { ...config, request: null };
    const content = Buffer.from(JSON.stringify(cleared, null, 2) + "\n", "utf8").toString("base64");
    const reset = await github.rest.repos.createOrUpdateFileContents({
      owner,
      repo,
      path: configPath,
      branch,
      sha: file.data.sha,
      message: "[Integrate Harness into Klawing] Consume one-shot snapshot request: clear the consumed config [skip ci]",
      content
    });

    const afterReset = await github.rest.git.getRef({ owner, repo, ref: "heads/" + branch });
    if (afterReset.data.object.sha !== reset.data.commit.sha) {
      fail("Branch advanced while consuming the request; re-arm the snapshot request");
    }

    checkoutSha = reset.data.commit.sha;
    snapshotRequested = true;
    core.info("[ci-config] consumed snapshot request; reset config in " + checkoutSha);
  }

  core.setOutput("snapshot_requested", String(snapshotRequested));
  core.setOutput("checkout_sha", checkoutSha);
  core.info("[ci-config] event=" + context.eventName +
    " snapshot_requested=" + snapshotRequested + " checkout_sha=" + checkoutSha);
};
