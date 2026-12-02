import type {
  CommitClassification,
  HistoryEntry,
  ReadmeGenerationResult,
  RepoStatus,
  RepositoryAnalysis,
  WhackflowConfig,
} from "./types.js";

export class EngineClient {
  constructor(private baseUrl: string = "http://127.0.0.1:8765") {}

  setBaseUrl(url: string): void {
    this.baseUrl = url.replace(/\/+$/, "");
  }

  getBaseUrl(): string {
    return this.baseUrl;
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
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
        const errBody = (await resp.json()) as { detail?: string };
        if (errBody.detail) {
          detail = errBody.detail;
        }
      } catch {
        // ignore JSON parse failure
      }
      throw new Error(detail);
    }
    return (await resp.json()) as T;
  }

  async health(): Promise<{ status: string; version: string }> {
    return this.request("/health");
  }

  async getStatus(repoPath: string): Promise<RepoStatus> {
    return this.request(`/status?repo_path=${encodeURIComponent(repoPath)}`);
  }

  async classifyStaged(repoPath: string): Promise<CommitClassification> {
    return this.request("/classify", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath }),
    });
  }

  async classifyRawDiff(rawDiff: string): Promise<CommitClassification> {
    return this.request("/classify", {
      method: "POST",
      body: JSON.stringify({ raw_diff: rawDiff }),
    });
  }

  async executeCommit(repoPath: string, message: string): Promise<{ committed: boolean; message: string; output: string }> {
    return this.request("/commit", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath, message }),
    });
  }

  async analyzeRepo(repoPath: string, problemStatement?: string): Promise<RepositoryAnalysis> {
    return this.request("/analyze-repo", {
      method: "POST",
      body: JSON.stringify({
        repo_path: repoPath,
        problem_statement: problemStatement || null,
      }),
    });
  }

  async generateReadme(
    repoPath: string,
    problemStatement?: string,
    preserveExisting: boolean = true
  ): Promise<ReadmeGenerationResult> {
    return this.request("/generate-readme", {
      method: "POST",
      body: JSON.stringify({
        repo_path: repoPath,
        problem_statement: problemStatement || null,
        preserve_existing: preserveExisting,
      }),
    });
  }

  async applyReadme(repoPath: string, markdown: string): Promise<{ applied: boolean; path: string }> {
    return this.request("/apply-readme", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath, markdown }),
    });
  }

  async getConfig(repoPath: string): Promise<WhackflowConfig> {
    return this.request(`/config?repo_path=${encodeURIComponent(repoPath)}`);
  }

  async updateConfig(repoPath: string, config: WhackflowConfig): Promise<{ saved: boolean; path: string; config: WhackflowConfig }> {
    return this.request("/config", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath, config }),
    });
  }

  async initConfig(repoPath: string, problemStatement?: string): Promise<{ initialized: boolean; path: string; config: WhackflowConfig }> {
    return this.request("/init-config", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath, problem_statement: problemStatement || null }),
    });
  }

  async getHistory(repoPath: string, limit: number = 30): Promise<{ entries: HistoryEntry[] }> {
    return this.request(`/history?repo_path=${encodeURIComponent(repoPath)}&limit=${limit}`);
  }

  async installHook(repoPath: string): Promise<{ installed: boolean; hook_path: string }> {
    return this.request("/hooks/install", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath }),
    });
  }

  async uninstallHook(repoPath: string): Promise<{ removed: boolean; hook_path: string }> {
    return this.request("/hooks/uninstall", {
      method: "POST",
      body: JSON.stringify({ repo_path: repoPath }),
    });
  }
}
