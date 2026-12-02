export type CommitPrefix =
  | "whack"
  | "unbreak"
  | "polish"
  | "brainwave"
  | "experiment"
  | "blueprint"
  | "scribble"
  | "tune"
  | "checkpoint";

export interface PrefixMeta {
  prefix: CommitPrefix;
  label: string;
}

export const COMMIT_PREFIXES: PrefixMeta[] = [
  { prefix: "whack", label: "New features" },
  { prefix: "unbreak", label: "Bug fixes" },
  { prefix: "polish", label: "UI/UX improvements" },
  { prefix: "brainwave", label: "AI/ML implementations" },
  { prefix: "experiment", label: "Experiments and prototypes" },
  { prefix: "blueprint", label: "Architecture and refactoring" },
  { prefix: "scribble", label: "Documentation" },
  { prefix: "tune", label: "Performance improvements" },
  { prefix: "checkpoint", label: "Testing and validation" },
];

export interface ChangedFile {
  path: string;
  status: string;
  additions: number;
  deletions: number;
  language: string;
  summary: string;
}

export interface CategoryCandidate {
  prefix: CommitPrefix;
  score: number;
  reasons: string[];
}

export interface CommitClassification {
  prefix: CommitPrefix;
  description: string;
  message: string;
  confidence: number;
  reasoning: string[];
  candidates: CategoryCandidate[];
  ambiguous: boolean;
  files_analyzed: ChangedFile[];
  total_additions: number;
  total_deletions: number;
  source: "ai" | "rule_based";
  provider_used: string;
  fallback_reason: string | null;
}

export interface RepositoryAnalysis {
  repo_name: string;
  root_path: string;
  category: string;
  category_confidence: number;
  category_signals: string[];
  languages: Record<string, number>;
  frameworks: string[];
  dependencies: string[];
  package_managers: string[];
  entry_points: string[];
  features: string[];
  endpoints: string[];
  cli_commands: string[];
  architecture_layers: string[];
  directory_summary: string[];
  existing_readme_present: boolean;
  existing_badges: string[];
  existing_links: string[];
  existing_images: string[];
  existing_sections: string[];
  git_branch: string | null;
  recent_commits: string[];
}

export interface ReadmeGenerationResult {
  markdown: string;
  previous_markdown: string;
  diff_unified: string;
  category: string;
  preserved_elements: string[];
  validation_issues: string[];
  is_valid: boolean;
  has_changes: boolean;
  source: "ai" | "rule_based";
  provider_used: string;
  fallback_reason: string | null;
}

export interface RepoStatus {
  repo_path: string;
  is_git_repo: boolean;
  branch: string | null;
  staged_count: number;
  has_staged_changes: boolean;
  hook: {
    installed: boolean;
    hook_path?: string;
    has_existing_hook?: boolean;
  };
  provider: string;
  model: string;
}

export interface WhackflowConfig {
  project_name?: string | null;
  problem_statement?: string | null;
  ai: {
    provider: string;
    model: string;
    base_url?: string | null;
    api_key_env?: string | null;
    timeout_seconds: number;
    temperature: number;
  };
  commit: {
    auto_analyze_on_stage: boolean;
    require_approval: boolean;
    ambiguity_threshold: number;
    max_description_length: number;
  };
  readme: {
    output_path: string;
    preserve_badges: boolean;
    preserve_links: boolean;
    preserve_images: boolean;
    preserve_custom_sections: boolean;
    include_architecture: boolean;
    target_branch_prefix: string;
  };
  ignore_paths: string[];
}

export interface HistoryEntry {
  id: string;
  timestamp: string;
  kind: string;
  summary: string;
  detail: Record<string, unknown>;
}

export interface GitHubTabContext {
  owner: string;
  repo: string;
  kind: string;
  url: string;
}
