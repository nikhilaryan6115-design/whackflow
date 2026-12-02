"use strict";
(() => {
    const parts = window.location.pathname.split("/").filter(Boolean);
    if (parts.length < 2) {
        return;
    }
    const owner = parts[0];
    const repo = parts[1];
    const reserved = new Set(["settings", "marketplace", "explore", "topics", "notifications", "issues", "pulls"]);
    if (reserved.has(owner)) {
        return;
    }
    let kind = "Repository Root";
    if (parts[2] === "pull" && parts[3]) {
        kind = `Pull Request #${parts[3]}`;
    }
    else if (parts[2] === "commit" && parts[3]) {
        kind = `Commit ${parts[3].slice(0, 7)}`;
    }
    else if (parts[2] === "tree" && parts[3]) {
        kind = `Branch ${parts[3]}`;
    }
    chrome.runtime.sendMessage({
        type: "WHACKFLOW_GITHUB_CONTEXT",
        payload: {
            owner,
            repo,
            kind,
            url: window.location.href,
        },
    });
})();
