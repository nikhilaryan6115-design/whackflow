import type { GitHubTabContext } from "../services/types.js";

chrome.runtime.onInstalled.addListener(async () => {
  if (chrome.sidePanel?.setPanelBehavior) {
    try {
      await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
    } catch {
      // Fallback to popup.html action if unsupported
    }
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "WHACKFLOW_GITHUB_CONTEXT") {
    const ctx = message.payload as GitHubTabContext;
    chrome.storage.local.set({ whackflow_github_context: ctx });
    sendResponse({ ok: true });
    return true;
  }
  return false;
});
