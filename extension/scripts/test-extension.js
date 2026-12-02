const assert = require("assert");
const fs = require("fs");
const path = require("path");

const distDir = path.resolve(__dirname, "..", "dist");

// 1. Validate Manifest V3 structure and referenced files
const manifestPath = path.join(distDir, "manifest.json");
assert(fs.existsSync(manifestPath), "dist/manifest.json missing");
const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
assert.strictEqual(manifest.manifest_version, 3);
assert(manifest.permissions.includes("sidePanel"), "sidePanel permission missing");
assert(fs.existsSync(path.join(distDir, manifest.side_panel.default_path)), "sidepanel.html missing");
assert(fs.existsSync(path.join(distDir, manifest.background.service_worker)), "service_worker.js missing");
assert(fs.existsSync(path.join(distDir, manifest.action.default_popup)), "popup.html missing");
for (const sz of ["16", "48", "128"]) {
  assert(fs.existsSync(path.join(distDir, manifest.icons[sz])), `icon ${sz} missing`);
}
for (const cs of manifest.content_scripts) {
  for (const jsFile of cs.js) {
    assert(fs.existsSync(path.join(distDir, jsFile)), `content script ${jsFile} missing`);
  }
}

// 2. Verify all 5 sidebar tabs exist in sidepanel.html
const sidepanelHtml = fs.readFileSync(path.join(distDir, "sidepanel.html"), "utf8");
for (const tab of ["overview", "commit", "readme", "config", "history"]) {
  assert(sidepanelHtml.includes(`data-tab="${tab}"`), `Missing nav tab: ${tab}`);
  assert(sidepanelHtml.includes(`id="tab-${tab}"`), `Missing tab panel: ${tab}`);
}

// 3. Verify compiled JS bundles exist
for (const rel of [
  "js/services/types.js",
  "js/services/engineClient.js",
  "js/services/markdown.js",
  "js/views/sidepanel.js",
  "js/views/popup.js",
]) {
  assert(fs.existsSync(path.join(distDir, rel)), `Missing compiled JS: ${rel}`);
}

console.log("Chrome MV3 extension manifest, assets, and compiled modules verified.");
