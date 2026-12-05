#!/usr/bin/env node
/**
 * Layer 1 offline CI validator for AbstractMeld/whatcameofit-skills.
 *
 * Verifies:
 * 1. All 5 skill directories exist with valid YAML frontmatter and required metadata.
 * 2. All 7 distribution manifests (.mcp.json, skills.sh.json, server.json,
 *    gemini-extension.json, .claude-plugin/plugin.json, .claude-plugin/marketplace.json,
 *    llms-install.md) parse cleanly and stay in sync with skills/.
 * 3. Every SKILL.md contains zero verdict/advice/enrolment FORBIDDEN_WORDS
 *    (matching shared/lab/trial-page.mjs in AbstractMeld/whatcameofit).
 * 4. Mandatory safety/wording clauses exist where applicable (untrusted-content boundary
 *    on every skill; ADR 0018 lot/firm recall caution on regulatory skills; preprint
 *    non-peer-reviewed boundary on preprint skills; human vs preclinical separation on
 *    pair-evidence skills).
 * 5. Every MCP tool name and parameter referenced in SKILL.md matches
 *    tests/fixtures/mcp/tools_schema.json.
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SKILLS_DIR = path.join(ROOT, "skills");

const FORBIDDEN_WORDS =
  /\b(success\w*|fail\w*|positive|negative|promising|effective\w*|ineffective\w*|work(?:s|ed)|prove[nsd]?|breakthrough\w*|cure[sd]?|met|missed|significan\w*|dead|abandon\w*|late|overdue|missing|recruit\w*|enrol+ing|enrol+ now|join|eligib\w*|options?|available|participat\w*|take part|taking part|contact\w*|sign up|should|recommend\w*|advice|advis\w*)\b/i;

const EXPECTED_SKILLS = [
  "whatcameofit-headline-check",
  "whatcameofit-evidence-scout",
  "whatcameofit-indication-landscape",
  "whatcameofit-research-delta-brief",
  "whatcameofit-trial-dossier",
];

const errors = [];

function fail(msg) {
  errors.push(msg);
}

function readJson(relPath) {
  const full = path.join(ROOT, relPath);
  try {
    return JSON.parse(fs.readFileSync(full, "utf8"));
  } catch (err) {
    fail(`Invalid JSON in ${relPath}: ${err.message}`);
    return null;
  }
}

function parseFrontmatter(content, relPath) {
  const match = content.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  if (!match) {
    fail(`${relPath}: missing YAML frontmatter delimited by ---`);
    return { meta: {}, body: content };
  }
  const meta = {};
  for (const line of match[1].split("\n")) {
    const kv = line.match(/^([a-zA-Z0-9_-]+):\s*(.+)$/);
    if (kv) {
      meta[kv[1]] = kv[2].trim().replace(/^["']|["']$/g, "");
    }
  }
  return { meta, body: match[2] };
}

// 1. Load live MCP tool schema fixture
const schema = readJson("tests/fixtures/mcp/tools_schema.json");
const liveTools = new Map();
if (schema && Array.isArray(schema.tools)) {
  assert.equal(schema.tools.length, 10, "tools_schema.json must contain all 10 live MCP tools");
  for (const tool of schema.tools) {
    const props = Object.keys(tool.inputSchema?.properties ?? {});
    liveTools.set(tool.name, new Set(props));
  }
} else {
  fail("tests/fixtures/mcp/tools_schema.json missing tools array");
}

// 2. Verify skills/ directory matches EXPECTED_SKILLS
const actualSkills = fs
  .readdirSync(SKILLS_DIR, { withFileTypes: true })
  .filter((d) => d.isDirectory())
  .map((d) => d.name)
  .sort();

if (JSON.stringify(actualSkills) !== JSON.stringify([...EXPECTED_SKILLS].sort())) {
  fail(
    `skills/ mismatch: expected ${EXPECTED_SKILLS.join(", ")}, found ${actualSkills.join(", ")}`,
  );
}

// 3. Validate each SKILL.md
for (const skill of EXPECTED_SKILLS) {
  const relPath = `skills/${skill}/SKILL.md`;
  const fullPath = path.join(ROOT, relPath);
  if (!fs.existsSync(fullPath)) {
    fail(`Missing ${relPath}`);
    continue;
  }
  const content = fs.readFileSync(fullPath, "utf8");
  const { meta, body } = parseFrontmatter(content, relPath);

  if (meta.name !== skill) {
    fail(`${relPath}: frontmatter name (${meta.name}) must equal directory name (${skill})`);
  }
  if (!meta.description || meta.description.length < 40) {
    fail(`${relPath}: frontmatter description missing or too short`);
  }
  if (meta.license !== "MIT") {
    fail(`${relPath}: frontmatter license must be MIT`);
  }
  if (!content.includes("permissions: no-phi;no-diagnosis;no-dosing;no-clinical-decision-making")) {
    fail(`${relPath}: missing permissions metadata line`);
  }
  if (!content.includes("https://api.whatcameofit.com/mcp")) {
    fail(`${relPath}: missing MCP endpoint https://api.whatcameofit.com/mcp`);
  }
  if (!content.includes("<!-- untrusted-content-contract:v1 -->")) {
    fail(`${relPath}: missing <!-- untrusted-content-contract:v1 --> marker`);
  }

  // Size budget: keep distilled skills crisp (< 150 lines)
  const lineCount = content.split("\n").length;
  if (lineCount > 150) {
    fail(`${relPath}: exceeds 150-line budget (${lineCount} lines)`);
  }

  // Check FORBIDDEN_WORDS across frontmatter description and prose (excluding fenced code blocks & inline code)
  const descHit = (meta.description ?? "").match(FORBIDDEN_WORDS);
  if (descHit) {
    fail(`${relPath}: forbidden word "${descHit[0]}" in frontmatter description`);
  }
  const proseOnly = body.replace(/```[\s\S]*?```/g, "");
  for (const [idx, line] of proseOnly.split("\n").entries()) {
    // Strip inline code spans (e.g. `has_results`, `works` would not appear, `not_yet_recruiting` if quoted)
    const stripped = line.replace(/`[^`]*`/g, "");
    const hit = stripped.match(FORBIDDEN_WORDS);
    if (hit) {
      fail(`${relPath}: forbidden word "${hit[0]}" on body line ${idx + 1}: ${line.trim()}`);
    }
  }

  // Domain-specific mandatory clauses
  if (content.includes("get_treatment_regulatory")) {
    if (!/lot|batch|firm|distributor/i.test(content)) {
      fail(`${relPath}: references get_treatment_regulatory without ADR 0018 lot/firm recall caution`);
    }
  }
  if (content.includes("list_treatment_preprints")) {
    if (!/peer-reviewed|peer review/i.test(content)) {
      fail(`${relPath}: references list_treatment_preprints without non-peer-reviewed notice`);
    }
  }
  if (content.includes("get_pair_evidence")) {
    if (!/human_clinical/i.test(content) || !/preclinical/i.test(content)) {
      fail(`${relPath}: references get_pair_evidence without human_clinical vs preclinical separation`);
    }
  }

  // Verify tool invocations like `tool_name(arg1, arg2?)` match live MCP schema
  const toolCallRegex = /`([a-z_]+)\(([^)]*)\)`/g;
  for (const match of content.matchAll(toolCallRegex)) {
    const [, toolName, rawArgs] = match;
    if (!liveTools.has(toolName)) {
      fail(`${relPath}: references unknown MCP tool "${toolName}()"`);
      continue;
    }
    const allowedArgs = liveTools.get(toolName);
    const argTokens = rawArgs
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean)
      .map((s) => s.split("=")[0].replace(/\?$/, "").trim());
    for (const arg of argTokens) {
      if (!allowedArgs.has(arg)) {
        fail(`${relPath}: tool ${toolName}() references unknown parameter "${arg}"`);
      }
    }
  }
}

// 4. Validate distribution manifests
const skillsSh = readJson("skills.sh.json");
if (skillsSh) {
  const paths = skillsSh.paths ?? [];
  if (!Array.isArray(paths) || !paths.includes("./skills")) {
    fail(`skills.sh.json must include "./skills" in paths`);
  }
  for (const rel of paths) {
    if (!fs.existsSync(path.join(ROOT, rel))) {
      fail(`skills.sh.json path does not exist: ${rel}`);
    }
  }
}

const mcpJson = readJson(".mcp.json");
if (mcpJson) {
  const srv = mcpJson.mcpServers?.whatcameofit;
  if (!srv || srv.url !== "https://api.whatcameofit.com/mcp") {
    fail(".mcp.json must define mcpServers.whatcameofit with url https://api.whatcameofit.com/mcp");
  }
}

const serverJson = readJson("server.json");
if (serverJson) {
  if (serverJson.remotes?.[0]?.url !== "https://api.whatcameofit.com/mcp") {
    fail("server.json remotes[0].url must be https://api.whatcameofit.com/mcp");
  }
}

const geminiJson = readJson("gemini-extension.json");
if (geminiJson) {
  if (geminiJson.mcpServers?.whatcameofit?.httpUrl !== "https://api.whatcameofit.com/mcp") {
    fail("gemini-extension.json mcpServers.whatcameofit.httpUrl mismatch");
  }
}

const claudePlugin = readJson(".claude-plugin/plugin.json");
if (claudePlugin) {
  for (const field of ["name", "version", "description", "license", "homepage", "repository"]) {
    if (!claudePlugin[field]) {
      fail(`.claude-plugin/plugin.json missing required field "${field}"`);
    }
  }
}

const marketplace = readJson(".claude-plugin/marketplace.json");
if (marketplace) {
  if (!Array.isArray(marketplace.plugins) || marketplace.plugins.length < 1) {
    fail(".claude-plugin/marketplace.json must declare at least one plugin");
  }
}

if (!fs.existsSync(path.join(ROOT, "llms-install.md"))) {
  fail("Missing llms-install.md");
}

if (errors.length > 0) {
  console.error("Skill lint failed with", errors.length, "error(s):");
  for (const e of errors) {
    console.error("  -", e);
  }
  process.exit(1);
}

console.log(
  `OK: ${EXPECTED_SKILLS.length} skills, 7 distribution manifests, and 10 MCP tool contracts verified.`,
);
