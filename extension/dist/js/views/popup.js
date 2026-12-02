import { EngineClient } from "../services/engineClient.js";
const client = new EngineClient();
async function initPopup() {
    const dot = document.getElementById("pop-dot");
    const pill = document.getElementById("pop-pill");
    const repoEl = document.getElementById("pop-repo");
    const branchEl = document.getElementById("pop-branch");
    const stagedEl = document.getElementById("pop-staged");
    if (chrome.storage?.local) {
        const saved = await chrome.storage.local.get(["whackflow_repo_path", "whackflow_engine_url"]);
        if (typeof saved.whackflow_engine_url === "string" && saved.whackflow_engine_url) {
            client.setBaseUrl(saved.whackflow_engine_url);
        }
        const repoPath = typeof saved.whackflow_repo_path === "string" ? saved.whackflow_repo_path : "";
        if (repoEl) {
            repoEl.textContent = repoPath || "(not set)";
        }
        try {
            const h = await client.health();
            dot?.classList.add("online");
            if (pill) {
                pill.className = "status-pill online";
                pill.textContent = `v${h.version}`;
            }
            if (repoPath) {
                const st = await client.getStatus(repoPath);
                if (branchEl)
                    branchEl.textContent = st.branch ?? "-";
                if (stagedEl)
                    stagedEl.textContent = `${st.staged_count} file(s)`;
            }
        }
        catch {
            if (pill) {
                pill.className = "status-pill offline";
                pill.textContent = "offline";
            }
        }
    }
    document.getElementById("open-sidepanel-btn")?.addEventListener("click", async () => {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (tab?.windowId && chrome.sidePanel?.open) {
            await chrome.sidePanel.open({ windowId: tab.windowId });
            window.close();
        }
    });
}
document.addEventListener("DOMContentLoaded", () => {
    void initPopup();
});
