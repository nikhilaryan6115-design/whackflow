"""Repository inspection, stack detection, and category classification."""

from __future__ import annotations

import ast
import json
import re
import tomllib
from collections import Counter
from pathlib import Path

from whackflow.classifier.diff_parser import EXT_TO_LANGUAGE
from whackflow.config import load_config
from whackflow.git_integration.git_ops import get_current_branch, get_recent_commits, is_git_repo
from whackflow.models import ProjectCategory, RepositoryAnalysis, WhackflowConfig
from whackflow.readme_generator.preserver import parse_existing_readme

FRAMEWORK_SIGNATURES: dict[str, tuple[str, ...]] = {
    "PyTorch": ("torch", "torchvision", "torchaudio"),
    "TensorFlow": ("tensorflow", "keras"),
    "scikit-learn": ("scikit-learn", "sklearn"),
    "Transformers": ("transformers", "huggingface-hub", "sentence-transformers"),
    "LangChain": ("langchain", "langgraph"),
    "FastAPI": ("fastapi", "uvicorn"),
    "Flask": ("flask",),
    "Django": ("django",),
    "Pydantic": ("pydantic",),
    "React": ("react", "react-dom"),
    "Next.js": ("next",),
    "Vue": ("vue", "nuxt"),
    "Svelte": ("svelte",),
    "Tailwind CSS": ("tailwindcss",),
    "Express": ("express",),
    "NestJS": ("@nestjs/core",),
    "VS Code Extension API": ("@types/vscode", "vscode"),
    "Click": ("click",),
    "Typer": ("typer",),
    "React Native": ("react-native", "expo"),
    "Flutter": ("flutter",),
    "MQTT / IoT": ("paho-mqtt", "mqtt", "pyserial", "gpiozero"),
    "Cryptography": ("cryptography", "pyjwt", "bcrypt", "jsonwebtoken", "helmet"),
    "Stripe / Payments": ("stripe", "plaid", "ccxt", "yfinance"),
    "FHIR / Healthcare": ("fhirclient", "pydicom", "nibabel", "biopython"),
    "SQLAlchemy / DB": ("sqlalchemy", "prisma", "mongoose", "psycopg2", "asyncpg"),
    "Pytest": ("pytest",),
    "Jest / Vitest": ("jest", "vitest"),
}

CATEGORY_KEYWORDS: dict[ProjectCategory, tuple[str, ...]] = {
    ProjectCategory.AI_ML: (
        "torch", "tensorflow", "sklearn", "scikit-learn", "transformers",
        "langchain", "llm", "embedding", "rag", "inference", "training",
        "neural", "dataset", "classifier", "ollama", "openai", "anthropic", "gemini",
    ),
    ProjectCategory.FINTECH: (
        "stripe", "plaid", "ledger", "invoice", "payment", "transaction",
        "fraud", "portfolio", "trading", "kyc", "fintech", "banking", "ccxt", "yfinance",
    ),
    ProjectCategory.HEALTHCARE: (
        "fhir", "dicom", "patient", "clinical", "triage", "diagnosis",
        "ehr", "hipaa", "medical", "healthcare", "vitals", "biopython", "pydicom",
    ),
    ProjectCategory.CYBERSECURITY: (
        "cve", "vulnerability", "scanner", "intrusion", "firewall", "malware",
        "encryption", "cryptography", "oauth", "rbac", "audit", "pentest", "siem", "jwt",
    ),
    ProjectCategory.IOT: (
        "mqtt", "paho-mqtt", "sensor", "telemetry", "firmware", "arduino",
        "esp32", "raspberry", "gpio", "edge", "serial", "ble", "zigbee",
    ),
    ProjectCategory.MOBILE_APP: (
        "react-native", "expo", "flutter", "swiftui", "kotlin", "android",
        "ios", "mobile", "capacitor", "ionic",
    ),
    ProjectCategory.DEV_TOOLS: (
        "@types/vscode", "vscode", "cli", "linter", "formatter", "ast",
        "compiler", "debugger", "sdk", "git", "pre-commit", "devtools", "click", "typer",
    ),
    ProjectCategory.APIS: (
        "fastapi", "flask", "express", "@nestjs/core", "openapi", "swagger",
        "graphql", "grpc", "rest", "endpoint", "router", "webhook",
    ),
    ProjectCategory.WEB_APP: (
        "react", "react-dom", "next", "vue", "svelte", "tailwindcss",
        "vite", "html", "frontend", "dashboard", "component",
    ),
}


class RepositoryAnalyzer:
    """Inspects a repository on disk without inventing unverified facts."""

    def analyze(
        self,
        repo_path: str | Path,
        problem_statement: str | None = None,
        config: WhackflowConfig | None = None,
    ) -> RepositoryAnalysis:
        root = Path(repo_path).resolve()
        cfg = config or load_config(root)
        ps_text = problem_statement if problem_statement is not None else cfg.problem_statement

        ignore_set = set(cfg.ignore_paths)
        all_files = self._walk_files(root, ignore_set)

        languages: Counter[str] = Counter()
        test_files: list[str] = []
        config_files: list[str] = []
        entry_points: list[str] = []
        top_dirs: Counter[str] = Counter()

        for file_path in all_files:
            rel = file_path.relative_to(root).as_posix()
            parts = rel.split("/")
            if len(parts) > 1:
                top_dirs[parts[0]] += 1

            ext = file_path.suffix.lower()
            lang = EXT_TO_LANGUAGE.get(ext)
            if lang and lang not in {"JSON", "YAML", "TOML", "Markdown", "text"}:
                languages[lang] += 1

            lower_name = file_path.name.lower()
            if (
                "/test" in f"/{rel.lower()}"
                or lower_name.startswith("test_")
                or ".test." in lower_name
                or ".spec." in lower_name
            ):
                test_files.append(rel)

            if lower_name in {
                "package.json", "pyproject.toml", "requirements.txt", "cargo.toml",
                "go.mod", "dockerfile", "docker-compose.yml", ".whackflow.yml",
                "tsconfig.json", "vite.config.ts", "next.config.js", "next.config.mjs",
            }:
                config_files.append(rel)

            if lower_name in {
                "main.py", "app.py", "server.py", "cli.py", "index.ts", "index.js",
                "extension.ts", "main.go", "main.rs", "app.tsx", "manage.py",
            }:
                entry_points.append(rel)

        dependencies, package_managers, pkg_metadata = self._extract_dependencies(root, all_files)
        frameworks = self._detect_frameworks(dependencies, all_files)
        features, endpoints, cli_commands = self._extract_code_capabilities(root, all_files, pkg_metadata)
        arch_layers = self._infer_architecture_layers(root, all_files, frameworks)

        dir_summary = [f"`{d}/` ({cnt} files)" for d, cnt in top_dirs.most_common(10)]

        # Existing README inspection
        readme_path = self._find_readme(root)
        readme_meta = (
            parse_existing_readme(readme_path.read_text(encoding="utf-8", errors="replace"))
            if readme_path
            else None
        )

        # Category scoring
        category, cat_conf, cat_signals = self._classify_category(
            dependencies=dependencies,
            frameworks=frameworks,
            all_files=all_files,
            root=root,
            problem_statement=ps_text,
            endpoints=endpoints,
            cli_commands=cli_commands,
        )

        git_branch = get_current_branch(root) if is_git_repo(root) else None
        recent_commits = get_recent_commits(root, limit=8) if is_git_repo(root) else []

        repo_name = cfg.project_name or pkg_metadata.get("name") or root.name

        return RepositoryAnalysis(
            repo_name=repo_name,
            root_path=str(root),
            category=category,
            category_confidence=cat_conf,
            category_signals=cat_signals,
            languages=dict(languages.most_common()),
            frameworks=frameworks,
            dependencies=sorted(set(dependencies))[:60],
            package_managers=sorted(set(package_managers)),
            entry_points=sorted(set(entry_points))[:15],
            features=features[:18],
            endpoints=endpoints[:20],
            cli_commands=cli_commands[:20],
            architecture_layers=arch_layers,
            directory_summary=dir_summary,
            test_files=sorted(test_files)[:20],
            config_files=sorted(config_files)[:20],
            existing_readme_present=readme_path is not None,
            existing_readme_path=str(readme_path) if readme_path else None,
            existing_badges=readme_meta.badges if readme_meta else [],
            existing_links=readme_meta.links if readme_meta else [],
            existing_images=readme_meta.images if readme_meta else [],
            existing_sections=[s.heading for s in readme_meta.sections] if readme_meta else [],
            git_branch=git_branch,
            recent_commits=recent_commits,
        )

    def _walk_files(self, root: Path, ignore_set: set[str], max_files: int = 800) -> list[Path]:
        collected: list[Path] = []
        stack = [root]
        while stack and len(collected) < max_files:
            current = stack.pop()
            try:
                entries = sorted(current.iterdir(), key=lambda p: p.name)
            except OSError:
                continue
            for entry in entries:
                if entry.name in ignore_set or (entry.name.startswith(".") and entry.name not in {".whackflow.yml", ".github"}):
                    continue
                if entry.is_dir():
                    stack.append(entry)
                elif entry.is_file():
                    collected.append(entry)
                    if len(collected) >= max_files:
                        break
        return collected

    def _find_readme(self, root: Path) -> Path | None:
        for name in ("README.md", "readme.md", "Readme.md"):
            candidate = root / name
            if candidate.is_file():
                return candidate
        return None

    def _extract_dependencies(
        self, root: Path, all_files: list[Path]
    ) -> tuple[list[str], list[str], dict[str, str]]:
        deps: list[str] = []
        managers: list[str] = []
        metadata: dict[str, str] = {}

        for f in all_files:
            name = f.name.lower()
            if name == "package.json":
                managers.append("npm")
                try:
                    data = json.loads(f.read_text(encoding="utf-8", errors="replace"))
                    if not metadata.get("name") and isinstance(data.get("name"), str):
                        metadata["name"] = data["name"]
                    for sec in ("dependencies", "devDependencies", "peerDependencies"):
                        block = data.get(sec)
                        if isinstance(block, dict):
                            deps.extend(str(k) for k in block.keys())
                    contributes = data.get("contributes")
                    if isinstance(contributes, dict):
                        for cmd in contributes.get("commands") or []:
                            if isinstance(cmd, dict) and cmd.get("command"):
                                metadata.setdefault("vscode_commands", "")
                                metadata["vscode_commands"] += f"{cmd.get('command')}|{cmd.get('title', '')}\n"
                except Exception:
                    pass

            elif name == "pyproject.toml":
                managers.append("pip / pyproject")
                try:
                    data = tomllib.loads(f.read_text(encoding="utf-8", errors="replace"))
                    proj = data.get("project") or {}
                    if not metadata.get("name") and isinstance(proj.get("name"), str):
                        metadata["name"] = proj["name"]
                    for raw_dep in proj.get("dependencies") or []:
                        pkg = re.split(r"[<>=!~;\s\[]", str(raw_dep).strip())[0]
                        if pkg:
                            deps.append(pkg)
                    scripts = proj.get("scripts") or {}
                    if isinstance(scripts, dict):
                        for script_name in scripts.keys():
                            metadata.setdefault("cli_scripts", "")
                            metadata["cli_scripts"] += f"{script_name}\n"
                except Exception:
                    pass

            elif name == "requirements.txt":
                managers.append("pip")
                try:
                    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                        clean = line.strip()
                        if not clean or clean.startswith("#") or clean.startswith("-"):
                            continue
                        pkg = re.split(r"[<>=!~;\s\[]", clean)[0]
                        if pkg:
                            deps.append(pkg)
                except Exception:
                    pass

            elif name == "go.mod":
                managers.append("go modules")
            elif name == "cargo.toml":
                managers.append("cargo")

        return deps, managers, metadata

    def _detect_frameworks(self, dependencies: list[str], all_files: list[Path]) -> list[str]:
        dep_lower = {d.lower() for d in dependencies}
        detected: list[str] = []

        # Also inspect import statements in small sample of source files
        import_tokens: set[str] = set()
        for f in all_files[:120]:
            if f.suffix.lower() in {".py", ".ts", ".tsx", ".js", ".jsx"}:
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")[:4000].lower()
                    for m in re.findall(r"(?:from|import)\s+([a-zA-Z0-9_\-@/]+)", text):
                        import_tokens.add(m.split(".")[0])
                except OSError:
                    continue

        combined = dep_lower | import_tokens
        for fw, markers in FRAMEWORK_SIGNATURES.items():
            if any(m in combined for m in markers):
                detected.append(fw)
        return detected

    def _extract_code_capabilities(
        self,
        root: Path,
        all_files: list[Path],
        pkg_metadata: dict[str, str],
    ) -> tuple[list[str], list[str], list[str]]:
        features: list[str] = []
        endpoints: list[str] = []
        cli_commands: list[str] = []

        if pkg_metadata.get("vscode_commands"):
            for line in pkg_metadata["vscode_commands"].splitlines():
                if "|" in line:
                    cmd_id, title = line.split("|", 1)
                    cli_commands.append(f"`{cmd_id}` — {title}" if title else f"`{cmd_id}`")

        if pkg_metadata.get("cli_scripts"):
            for s in pkg_metadata["cli_scripts"].splitlines():
                if s.strip():
                    cli_commands.append(f"`{s.strip()}` (console entry point)")

        for f in all_files[:140]:
            rel = f.relative_to(root).as_posix()
            if "/test" in f"/{rel.lower()}" or f.name.lower().startswith("test_"):
                continue

            if f.suffix.lower() == ".py":
                try:
                    src = f.read_text(encoding="utf-8", errors="replace")[:15000]
                    tree = ast.parse(src)
                    mod_doc = ast.get_docstring(tree)
                    if mod_doc:
                        first_line = mod_doc.strip().splitlines()[0].strip()
                        if first_line and len(first_line) > 8:
                            features.append(f"`{rel}`: {first_line}")

                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            for dec in node.decorator_list:
                                dec_src = ast.unparse(dec) if hasattr(ast, "unparse") else ""
                                m = re.search(
                                    r"(?:app|router|bp)\.(get|post|put|delete|patch|route)\([\"']([^\"']+)[\"']",
                                    dec_src,
                                )
                                if m:
                                    endpoints.append(f"{m.group(1).upper()} {m.group(2)} (`{rel}`)")
                                if ".command(" in dec_src:
                                    cli_commands.append(f"`{node.name}` (`{rel}`)")
                except Exception:
                    continue

            elif f.suffix.lower() in {".ts", ".tsx", ".js", ".jsx"}:
                try:
                    src = f.read_text(encoding="utf-8", errors="replace")[:12000]
                    for m in re.finditer(
                        r"(?:app|router)\.(get|post|put|delete|patch)\([\"']([^\"']+)[\"']",
                        src,
                    ):
                        endpoints.append(f"{m.group(1).upper()} {m.group(2)} (`{rel}`)")
                    for m in re.finditer(
                        r"export\s+(?:async\s+)?(?:function|class)\s+([A-Z][A-Za-z0-9_]*|[a-z][A-Za-z0-9_]{3,})",
                        src,
                    ):
                        sym = m.group(1)
                        if len(features) < 18:
                            item = f"`{sym}` exported from `{rel}`"
                            if item not in features:
                                features.append(item)
                except OSError:
                    continue

        return features, endpoints, cli_commands

    def _infer_architecture_layers(
        self, root: Path, all_files: list[Path], frameworks: list[str]
    ) -> list[str]:
        layers: list[str] = []
        rel_paths = [f.relative_to(root).as_posix().lower() for f in all_files]

        checks = [
            ("Frontend / UI Layer", ("components/", "pages/", "views/", "src/ui", "webview", ".tsx", ".jsx")),
            ("API / Service Layer", ("routes/", "api/", "server.py", "controllers/", "endpoints/")),
            ("AI / ML Pipeline", ("models/", "train", "inference", "rag", "classifier", "embeddings")),
            ("Core Domain / Engine", ("engine/", "core/", "services/", "domain/", "providers/")),
            ("Git & CLI Integration", ("cli.py", "git_integration/", "hooks", "commands/")),
            ("CI/CD & Automation", (".github/workflows/", "action.yml", "dockerfile")),
            ("Test & Verification Suite", ("tests/", "__tests__/", "test_")),
        ]
        for label, tokens in checks:
            if any(any(tok in p for tok in tokens) for p in rel_paths):
                layers.append(label)

        if not layers and frameworks:
            layers.append(f"Application built with {', '.join(frameworks[:4])}")
        return layers

    def _classify_category(
        self,
        dependencies: list[str],
        frameworks: list[str],
        all_files: list[Path],
        root: Path,
        problem_statement: str | None,
        endpoints: list[str],
        cli_commands: list[str],
    ) -> tuple[ProjectCategory, float, list[str]]:
        scores: dict[ProjectCategory, float] = {c: 0.0 for c in ProjectCategory}
        signals: dict[ProjectCategory, list[str]] = {c: [] for c in ProjectCategory}

        text_corpus = " ".join(
            [
                " ".join(dependencies),
                " ".join(frameworks),
                " ".join(f.relative_to(root).as_posix() for f in all_files[:200]),
                problem_statement or "",
            ]
        ).lower()

        # Sample top source/package descriptions for domain cues
        for f in all_files[:40]:
            if f.name.lower() in {"package.json", "pyproject.toml", "readme.md"} or f.suffix.lower() in {".py", ".ts"}:
                try:
                    text_corpus += " " + f.read_text(encoding="utf-8", errors="replace")[:2000].lower()
                except OSError:
                    pass

        for cat, keywords in CATEGORY_KEYWORDS.items():
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", text_corpus) or kw in text_corpus:
                    weight = 2.0 if kw in {d.lower() for d in dependencies} else 1.1
                    scores[cat] += weight
                    sig = f"Matched `{kw}`"
                    if sig not in signals[cat]:
                        signals[cat].append(sig)

        if cli_commands:
            scores[ProjectCategory.DEV_TOOLS] += 1.5
            signals[ProjectCategory.DEV_TOOLS].append(f"Exposes {len(cli_commands)} CLI/IDE command(s)")
        if endpoints and scores[ProjectCategory.WEB_APP] < 2.0:
            scores[ProjectCategory.APIS] += 1.8
            signals[ProjectCategory.APIS].append(f"Defines {len(endpoints)} HTTP endpoint(s)")

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_cat, top_score = ranked[0]
        if top_score <= 0.0:
            return ProjectCategory.OTHER, 0.4, ["No strong domain markers detected; categorized as Other."]

        total = sum(s for _, s in ranked if s > 0)
        conf = round(min(0.97, max(0.45, top_score / max(total, 1e-6) + 0.25)), 2)
        return top_cat, conf, signals[top_cat][:6]
