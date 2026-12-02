import { EngineClient } from "../services/engineClient.js";
import { escapeHtml, renderSafeMarkdown, renderUnifiedDiffHtml } from "../services/markdown.js";
import {
  COMMIT_PREFIXES,
  type CommitClassification,
  type CommitPrefix,
  type GitHubTabContext,
  type ReadmeGenerationResult,
  type WhackflowConfig,
} from "../services/types.js";

const DEFAULT_ENGINE_URL = "http://127.0.0.1:8765";

const client = new EngineClient(DEFAULT_ENGINE_URL);
let currentRepoPath = "";
let currentClassification: CommitClassification | null = null;
let currentReadme: ReadmeGenerationResult | null = null;
let currentConfig: WhackflowConfig | null = null;

function $(id: string): HTMLElement {
  const el = document.getElementById(id);
  if (!el) {
    throw new Error(`Missing DOM element: #${id}`);
  }
  return el;
}

function showToast(message: string, kind: "ok" | "warn" | "info" = "info"): void {
  const toast = $("global-toast");
  toast.textContent = message;
  toast.className = kind === "warn" ? "notice warn" : kind === "ok" ? "notice ok" : "notice";
  toast.style.display = "block";
  window.setTimeout(() => {
    toast.style.display = "none";
  }, 4500);
}

function switchTab(tabName: string): void {
  document.querySelectorAll<HTMLButtonElement>(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll<HTMLElement>(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

function populatePrefixControls(): void {
  const select = $("commit-prefix-select") as HTMLSelectElement;
  select.innerHTML = COMMIT_PREFIXES.map(
    (p) => `<option value="${p.prefix}">${p.prefix} — ${escapeHtml(p.label)}</option>`
  ).join("");

  const legend = $("prefix-legend");
  legend.innerHTML = COMMIT_PREFIXES.map(
    (p) => `<span class="chip" title="${escapeHtml(p.label)}">${p.prefix}</span>`
  ).join("");
}

async function checkEngineAndRefresh(): Promise<void> {
  const dot = $("engine-dot");
  const pill = $("engine-pill");
  try {
    const h = await client.health();
    dot.classList.add("online");
    pill.className = "status-pill online";
    pill.textContent = `engine v${h.version}`;
  } catch {
    dot.classList.remove("online");
    pill.className = "status-pill offline";
    pill.textContent = "engine offline (run: whackflow serve)";
    return;
  }

  if (currentRepoPath) {
    await refreshRepoState();
  }
}

async function refreshRepoState(): Promise<void> {
  if (!currentRepoPath) {
    return;
  }
  try {
    const st = await client.getStatus(currentRepoPath);
    $("ov-repo").textContent = st.repo_path;
    $("ov-branch").textContent = st.branch ?? (st.is_git_repo ? "unborn / detached" : "not a git repo");
    $("ov-staged").textContent = st.is_git_repo ? `${st.staged_count} file(s)` : "n/a";
    $("ov-provider").textContent = `${st.provider} (${st.model})`;
    $("ov-hook").textContent = st.hook.installed ? "installed" : "not installed";

    const hookChip = $("cfg-hook-chip");
    hookChip.textContent = st.hook.installed ? "installed" : "not installed";
    hookChip.className = st.hook.installed ? "chip teal" : "chip";
  } catch (err) {
    showToast(`Status error: ${(err as Error).message}`, "warn");
  }

  await loadConfigIntoForm();
  await refreshHistory();
}

function renderClassification(cls: CommitClassification): void {
  currentClassification = cls;

  const fallbackEl = $("commit-fallback-notice");
  if (cls.fallback_reason) {
    fallbackEl.textContent = cls.fallback_reason;
    fallbackEl.style.display = "block";
  } else {
    fallbackEl.style.display = "none";
  }

  const sourceChip = $("commit-source-chip");
  sourceChip.textContent = `${cls.source} · ${cls.provider_used}`;
  sourceChip.className = cls.source === "ai" ? "chip teal" : "chip";

  const pct = Math.round(cls.confidence * 100);
  $("commit-confidence-label").textContent = `Confidence: ${pct}%`;
  $("commit-ambiguity-label").textContent = cls.ambiguous ? "Ambiguous / multi-category" : "Focused";
  ($("commit-conf-fill") as HTMLElement).style.width = `${pct}%`;

  const candidatesEl = $("commit-candidates");
  candidatesEl.innerHTML = cls.candidates
    .map(
      (c) =>
        `<button type="button" class="chip clickable ${c.prefix === cls.prefix ? "active" : ""}" data-prefix="${c.prefix}">${c.prefix} (${Math.round(c.score * 100)}%)</button>`
    )
    .join("");

  candidatesEl.querySelectorAll<HTMLButtonElement>("[data-prefix]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const nextPrefix = btn.dataset.prefix as CommitPrefix;
      applyManualPrefixChange(nextPrefix);
    });
  });

  ($("commit-prefix-select") as HTMLSelectElement).value = cls.prefix;
  ($("commit-message-input") as HTMLInputElement).value = cls.message;

  const reasoningEl = $("commit-reasoning-list");
  reasoningEl.innerHTML = cls.reasoning.map((r) => `<li>${escapeHtml(r)}</li>`).join("");

  const filesEl = $("commit-files-list");
  if (!cls.files_analyzed.length) {
    filesEl.innerHTML = '<span style="color:var(--text-muted); font-size:11.5px;">No staged files.</span>';
  } else {
    filesEl.innerHTML = cls.files_analyzed
      .map(
        (f) =>
          `<div class="file-row"><span class="file-path">[${escapeHtml(f.status)}] ${escapeHtml(f.path)}</span><span class="file-stats">+${f.additions}/-${f.deletions}</span></div>`
      )
      .join("");
  }
}

function applyManualPrefixChange(newPrefix: CommitPrefix): void {
  const msgInput = $("commit-message-input") as HTMLInputElement;
  const select = $("commit-prefix-select") as HTMLSelectElement;
  select.value = newPrefix;

  const currentVal = msgInput.value.trim();
  const colonIdx = currentVal.indexOf(":");
  const desc = colonIdx >= 0 ? currentVal.slice(colonIdx + 1).trim() : currentClassification?.description || "update changes";
  msgInput.value = `${newPrefix}: ${desc}`;

  document.querySelectorAll<HTMLButtonElement>("#commit-candidates [data-prefix]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.prefix === newPrefix);
  });
}

async function runStagedCommitAnalysis(): Promise<void> {
  if (!currentRepoPath) {
    showToast("Enter and load a local repository path first.", "warn");
    return;
  }
  try {
    const cls = await client.classifyStaged(currentRepoPath);
    renderClassification(cls);
    showToast(`Classified as ${cls.prefix} (${Math.round(cls.confidence * 100)}%).`, "ok");
    await refreshHistory();
  } catch (err) {
    showToast(`Commit analysis failed: ${(err as Error).message}`, "warn");
  }
}

async function runWorkspaceAnalysis(): Promise<void> {
  if (!currentRepoPath) {
    showToast("Enter and load a local repository path first.", "warn");
    return;
  }
  const ps = ($("ps-textarea") as HTMLTextAreaElement).value.trim();
  try {
    const analysis = await client.analyzeRepo(currentRepoPath, ps);
    $("ov-category").textContent = `${analysis.category} (${Math.round(analysis.category_confidence * 100)}%)`;

    $("readme-analysis-card").style.display = "flex";
    $("rm-category-chip").textContent = analysis.category;
    $("rm-languages").textContent = Object.entries(analysis.languages)
      .map(([k, v]) => `${k} (${v})`)
      .join(", ") || "none";
    $("rm-frameworks").textContent = analysis.frameworks.join(", ") || "none detected";
    $("rm-layers").textContent = analysis.architecture_layers.join(" · ") || "standard";

    const listEl = $("rm-features-list");
    const items = [...analysis.features.slice(0, 6), ...analysis.endpoints.slice(0, 4), ...analysis.cli_commands.slice(0, 4)];
    listEl.innerHTML = items.length
      ? items.map((i) => `<li>${escapeHtml(i)}</li>`).join("")
      : "<li>No explicit symbols extracted yet.</li>";

    showToast(`Repository analyzed: ${analysis.category}`, "ok");
  } catch (err) {
    showToast(`Workspace analysis failed: ${(err as Error).message}`, "warn");
  }
}

async function runGenerateReadme(): Promise<void> {
  if (!currentRepoPath) {
    showToast("Enter and load a local repository path first.", "warn");
    return;
  }
  const ps = ($("ps-textarea") as HTMLTextAreaElement).value.trim();
  try {
    const res = await client.generateReadme(currentRepoPath, ps, true);
    currentReadme = res;
    $("readme-result-card").style.display = "flex";

    const validChip = $("rm-valid-chip");
    validChip.textContent = res.is_valid ? `${res.category} · valid` : `issues (${res.validation_issues.length})`;
    validChip.className = res.is_valid ? "chip teal" : "chip active";

    const preservedEl = $("rm-preserved-notice");
    if (res.preserved_elements.length) {
      preservedEl.textContent = `Preserved existing README elements: ${res.preserved_elements.join(", ")}`;
      preservedEl.style.display = "block";
    } else {
      preservedEl.style.display = "none";
    }

    const fbEl = $("rm-fallback-notice");
    if (res.fallback_reason) {
      fbEl.textContent = res.fallback_reason;
      fbEl.style.display = "block";
    } else {
      fbEl.style.display = "none";
    }

    $("rm-preview-pane").innerHTML = renderSafeMarkdown(res.markdown);
    $("rm-diff-pane").innerHTML = renderUnifiedDiffHtml(res.diff_unified);
    ($("rm-raw-pane") as HTMLTextAreaElement).value = res.markdown;

    showReadmeSubView("preview");
    showToast("README draft ready. Review and approve before writing.", "ok");
    await refreshHistory();
  } catch (err) {
    showToast(`README generation failed: ${(err as Error).message}`, "warn");
  }
}

function showReadmeSubView(mode: "preview" | "diff" | "raw"): void {
  $("rm-preview-pane").style.display = mode === "preview" ? "block" : "none";
  $("rm-diff-pane").style.display = mode === "diff" ? "block" : "none";
  $("rm-raw-pane").style.display = mode === "raw" ? "block" : "none";
  $("rm-view-preview-btn").classList.toggle("active", mode === "preview");
  $("rm-view-diff-btn").classList.toggle("active", mode === "diff");
  $("rm-view-raw-btn").classList.toggle("active", mode === "raw");
}

async function loadConfigIntoForm(): Promise<void> {
  if (!currentRepoPath) {
    return;
  }
  try {
    const cfg = await client.getConfig(currentRepoPath);
    currentConfig = cfg;
    ($("cfg-project-name") as HTMLInputElement).value = cfg.project_name ?? "";
    ($("cfg-provider") as HTMLSelectElement).value = cfg.ai.provider;
    ($("cfg-model") as HTMLInputElement).value = cfg.ai.model;
    ($("cfg-base-url") as HTMLInputElement).value = cfg.ai.base_url ?? "";
    ($("cfg-preserve-badges") as HTMLInputElement).checked = cfg.readme.preserve_badges;
    ($("cfg-preserve-sections") as HTMLInputElement).checked = cfg.readme.preserve_custom_sections;
    if (cfg.problem_statement && !($("ps-textarea") as HTMLTextAreaElement).value.trim()) {
      ($("ps-textarea") as HTMLTextAreaElement).value = cfg.problem_statement;
    }
  } catch {
    // Ignore when path is invalid
  }
}

async function refreshHistory(): Promise<void> {
  if (!currentRepoPath) {
    return;
  }
  try {
    const res = await client.getHistory(currentRepoPath, 25);
    const listEl = $("history-list");
    if (!res.entries.length) {
      listEl.innerHTML = '<div class="notice">No WHACKFLOW history recorded for this repository yet.</div>';
      return;
    }
    listEl.innerHTML = res.entries
      .map(
        (e) =>
          `<div class="history-item">
            <div class="history-meta"><span>${escapeHtml(e.kind)}</span><span>${escapeHtml(e.timestamp.slice(0, 19).replace("T", " "))}</span></div>
            <div style="font-family:var(--font-mono); font-size:11.5px;">${escapeHtml(e.summary)}</div>
          </div>`
      )
      .join("");
  } catch {
    // ignore
  }
}

async function loadGitHubTabContext(): Promise<void> {
  if (!chrome.storage?.local) {
    return;
  }
  const data = await chrome.storage.local.get(["whackflow_github_context"]);
  const ctx = data.whackflow_github_context as GitHubTabContext | undefined;
  const card = $("github-context-card");
  if (ctx?.owner && ctx?.repo) {
    card.style.display = "flex";
    $("gh-repo").textContent = `${ctx.owner}/${ctx.repo}`;
    $("gh-kind").textContent = ctx.kind;
  }
}

async function bootstrap(): Promise<void> {
  populatePrefixControls();

  // Navigation tabs
  document.querySelectorAll<HTMLButtonElement>(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.tab) {
        switchTab(btn.dataset.tab);
      }
    });
  });

  // Restore saved state
  if (chrome.storage?.local) {
    const saved = await chrome.storage.local.get(["whackflow_repo_path", "whackflow_engine_url"]);
    if (typeof saved.whackflow_engine_url === "string" && saved.whackflow_engine_url) {
      client.setBaseUrl(saved.whackflow_engine_url);
      ($("engine-url-input") as HTMLInputElement).value = saved.whackflow_engine_url;
    }
    if (typeof saved.whackflow_repo_path === "string" && saved.whackflow_repo_path) {
      currentRepoPath = saved.whackflow_repo_path;
      ($("repo-path-input") as HTMLInputElement).value = currentRepoPath;
    }
  }

  // Repo binding
  $("bind-repo-btn").addEventListener("click", async () => {
    const val = ($("repo-path-input") as HTMLInputElement).value.trim();
    if (!val) {
      showToast("Please enter a local repository path.", "warn");
      return;
    }
    currentRepoPath = val;
    if (chrome.storage?.local) {
      await chrome.storage.local.set({ whackflow_repo_path: currentRepoPath });
    }
    await checkEngineAndRefresh();
  });

  $("overview-refresh-btn").addEventListener("click", () => checkEngineAndRefresh());

  // Quick Actions
  $("qa-analyze-commit").addEventListener("click", async () => {
    switchTab("commit");
    await runStagedCommitAnalysis();
  });
  $("qa-analyze-readme").addEventListener("click", async () => {
    switchTab("readme");
    await runWorkspaceAnalysis();
  });
  $("qa-init-config").addEventListener("click", async () => {
    if (!currentRepoPath) {
      showToast("Load a repository path first.", "warn");
      return;
    }
    try {
      const res = await client.initConfig(currentRepoPath);
      showToast(`Initialized ${res.path}`, "ok");
      await loadConfigIntoForm();
    } catch (err) {
      showToast(`Init failed: ${(err as Error).message}`, "warn");
    }
  });

  // Commit Intelligence controls
  $("analyze-staged-btn").addEventListener("click", () => runStagedCommitAnalysis());
  $("regenerate-commit-btn").addEventListener("click", () => runStagedCommitAnalysis());

  $("toggle-raw-diff").addEventListener("change", (ev) => {
    const checked = (ev.target as HTMLInputElement).checked;
    $("raw-diff-wrap").style.display = checked ? "block" : "none";
  });

  $("analyze-raw-btn").addEventListener("click", async () => {
    const diff = ($("raw-diff-input") as HTMLTextAreaElement).value;
    if (!diff.trim()) {
      showToast("Paste a unified git diff first.", "warn");
      return;
    }
    try {
      const cls = await client.classifyRawDiff(diff);
      renderClassification(cls);
      showToast(`Classified pasted diff as ${cls.prefix}.`, "ok");
    } catch (err) {
      showToast(`Diff classification error: ${(err as Error).message}`, "warn");
    }
  });

  $("commit-prefix-select").addEventListener("change", (ev) => {
    applyManualPrefixChange((ev.target as HTMLSelectElement).value as CommitPrefix);
  });

  $("copy-commit-btn").addEventListener("click", async () => {
    const msg = ($("commit-message-input") as HTMLInputElement).value.trim();
    if (!msg) {
      return;
    }
    await navigator.clipboard.writeText(msg);
    showToast("Commit message copied to clipboard.", "ok");
  });

  $("approve-commit-btn").addEventListener("click", async () => {
    if (!currentRepoPath) {
      showToast("Load a local Git repository first.", "warn");
      return;
    }
    const msg = ($("commit-message-input") as HTMLInputElement).value.trim();
    if (!msg) {
      showToast("Commit message cannot be empty.", "warn");
      return;
    }
    try {
      const res = await client.executeCommit(currentRepoPath, msg);
      showToast(`Committed: ${res.message}`, "ok");
      await refreshRepoState();
    } catch (err) {
      showToast(`Commit failed: ${(err as Error).message}`, "warn");
    }
  });

  // README Intelligence controls
  $("ps-file-input").addEventListener("change", async (ev) => {
    const file = (ev.target as HTMLInputElement).files?.[0];
    if (!file) {
      return;
    }
    ($("ps-textarea") as HTMLTextAreaElement).value = await file.text();
    showToast(`Loaded problem statement from ${file.name}.`, "ok");
  });

  $("analyze-workspace-btn").addEventListener("click", () => runWorkspaceAnalysis());
  $("generate-readme-btn").addEventListener("click", () => runGenerateReadme());

  $("rm-view-preview-btn").addEventListener("click", () => showReadmeSubView("preview"));
  $("rm-view-diff-btn").addEventListener("click", () => showReadmeSubView("diff"));
  $("rm-view-raw-btn").addEventListener("click", () => showReadmeSubView("raw"));

  ($("rm-raw-pane") as HTMLTextAreaElement).addEventListener("input", (ev) => {
    const updated = (ev.target as HTMLTextAreaElement).value;
    $("rm-preview-pane").innerHTML = renderSafeMarkdown(updated);
  });

  $("approve-readme-btn").addEventListener("click", async () => {
    if (!currentRepoPath || !currentReadme) {
      return;
    }
    const md = ($("rm-raw-pane") as HTMLTextAreaElement).value;
    try {
      const res = await client.applyReadme(currentRepoPath, md);
      showToast(`Approved and saved ${res.path}`, "ok");
      await refreshHistory();
    } catch (err) {
      showToast(`Failed to write README: ${(err as Error).message}`, "warn");
    }
  });

  $("reject-readme-btn").addEventListener("click", () => {
    currentReadme = null;
    $("readme-result-card").style.display = "none";
    showToast("README changes rejected. Existing README.md untouched.", "info");
  });

  // Config controls
  $("save-engine-url-btn").addEventListener("click", async () => {
    const url = ($("engine-url-input") as HTMLInputElement).value.trim() || DEFAULT_ENGINE_URL;
    client.setBaseUrl(url);
    if (chrome.storage?.local) {
      await chrome.storage.local.set({ whackflow_engine_url: url });
    }
    await checkEngineAndRefresh();
  });

  $("cfg-reload-btn").addEventListener("click", () => loadConfigIntoForm());

  $("cfg-save-btn").addEventListener("click", async () => {
    if (!currentRepoPath) {
      showToast("Load a repository path first.", "warn");
      return;
    }
    const base = currentConfig ?? (await client.getConfig(currentRepoPath));
    base.project_name = ($("cfg-project-name") as HTMLInputElement).value.trim() || null;
    base.ai.provider = ($("cfg-provider") as HTMLSelectElement).value;
    base.ai.model = ($("cfg-model") as HTMLInputElement).value.trim() || "llama3.1";
    base.ai.base_url = ($("cfg-base-url") as HTMLInputElement).value.trim() || null;
    base.readme.preserve_badges = ($("cfg-preserve-badges") as HTMLInputElement).checked;
    base.readme.preserve_custom_sections = ($("cfg-preserve-sections") as HTMLInputElement).checked;
    try {
      const res = await client.updateConfig(currentRepoPath, base);
      currentConfig = res.config;
      showToast(`Saved ${res.path}`, "ok");
      await refreshRepoState();
    } catch (err) {
      showToast(`Save config failed: ${(err as Error).message}`, "warn");
    }
  });

  $("cfg-init-btn").addEventListener("click", () => $("qa-init-config").click());

  $("hook-install-btn").addEventListener("click", async () => {
    if (!currentRepoPath) {
      return;
    }
    try {
      const res = await client.installHook(currentRepoPath);
      showToast(`Hook installed at ${res.hook_path}`, "ok");
      await refreshRepoState();
    } catch (err) {
      showToast(`Hook install failed: ${(err as Error).message}`, "warn");
    }
  });

  $("hook-uninstall-btn").addEventListener("click", async () => {
    if (!currentRepoPath) {
      return;
    }
    try {
      await client.uninstallHook(currentRepoPath);
      showToast("WHACKFLOW Git hook removed.", "ok");
      await refreshRepoState();
    } catch (err) {
      showToast(`Hook uninstall failed: ${(err as Error).message}`, "warn");
    }
  });

  $("history-refresh-btn").addEventListener("click", () => refreshHistory());

  await loadGitHubTabContext();
  await checkEngineAndRefresh();
}

document.addEventListener("DOMContentLoaded", () => {
  void bootstrap();
});
