export class EngineClient {
    baseUrl;
    constructor(baseUrl = "http://127.0.0.1:8765") {
        this.baseUrl = baseUrl;
    }
    setBaseUrl(url) {
        this.baseUrl = url.replace(/\/+$/, "");
    }
    getBaseUrl() {
        return this.baseUrl;
    }
    async request(path, init) {
        const resp = await fetch(`${this.baseUrl}${path}`, {
            ...init,
            headers: {
                "Content-Type": "application/json",
                ...(init?.headers ?? {}),
            },
        });
        if (!resp.ok) {
            let detail = `HTTP ${resp.status}`;
            try {
                const errBody = (await resp.json());
                if (errBody.detail) {
                    detail = errBody.detail;
                }
            }
            catch {
                // ignore JSON parse failure
            }
            throw new Error(detail);
        }
        return (await resp.json());
    }
    async health() {
        return this.request("/health");
    }
    async getStatus(repoPath) {
        return this.request(`/status?repo_path=${encodeURIComponent(repoPath)}`);
    }
    async classifyStaged(repoPath) {
        return this.request("/classify", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath }),
        });
    }
    async classifyRawDiff(rawDiff) {
        return this.request("/classify", {
            method: "POST",
            body: JSON.stringify({ raw_diff: rawDiff }),
        });
    }
    async executeCommit(repoPath, message) {
        return this.request("/commit", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath, message }),
        });
    }
    async analyzeRepo(repoPath, problemStatement) {
        return this.request("/analyze-repo", {
            method: "POST",
            body: JSON.stringify({
                repo_path: repoPath,
                problem_statement: problemStatement || null,
            }),
        });
    }
    async generateReadme(repoPath, problemStatement, preserveExisting = true) {
        return this.request("/generate-readme", {
            method: "POST",
            body: JSON.stringify({
                repo_path: repoPath,
                problem_statement: problemStatement || null,
                preserve_existing: preserveExisting,
            }),
        });
    }
    async applyReadme(repoPath, markdown) {
        return this.request("/apply-readme", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath, markdown }),
        });
    }
    async getConfig(repoPath) {
        return this.request(`/config?repo_path=${encodeURIComponent(repoPath)}`);
    }
    async updateConfig(repoPath, config) {
        return this.request("/config", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath, config }),
        });
    }
    async initConfig(repoPath, problemStatement) {
        return this.request("/init-config", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath, problem_statement: problemStatement || null }),
        });
    }
    async getHistory(repoPath, limit = 30) {
        return this.request(`/history?repo_path=${encodeURIComponent(repoPath)}&limit=${limit}`);
    }
    async installHook(repoPath) {
        return this.request("/hooks/install", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath }),
        });
    }
    async uninstallHook(repoPath) {
        return this.request("/hooks/uninstall", {
            method: "POST",
            body: JSON.stringify({ repo_path: repoPath }),
        });
    }
}
