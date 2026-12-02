"""Deterministic rule-based commit classifier and description generator."""

from __future__ import annotations

import re
from pathlib import Path

from whackflow.classifier.diff_parser import ParsedDiff
from whackflow.models import CategoryCandidate, CommitClassification, CommitPrefix


def _slug_words(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", stem)
    stem = re.sub(r"[_\-\.]+", " ", stem).strip().lower()
    stem = re.sub(r"\s+", " ", stem)
    return stem


def _symbol_phrase(symbol: str) -> str:
    if symbol.startswith("/"):
        clean = symbol.strip("/").replace("/", " ").replace("-", " ").replace("_", " ")
        return f"{clean} endpoint" if clean else "api endpoint"
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", symbol)
    text = text.replace("_", " ").strip().lower()
    return re.sub(r"\s+", " ", text)


class RuleBasedCommitClassifier:
    """Multi-signal deterministic commit classifier across all 9 WHACKFLOW prefixes."""

    def classify(
        self,
        parsed: ParsedDiff,
        ambiguity_threshold: float = 0.16,
        max_desc_len: int = 72,
    ) -> CommitClassification:
        if not parsed.files:
            return CommitClassification(
                prefix=CommitPrefix.WHACK,
                description="update workspace files",
                message="whack: update workspace files",
                confidence=0.25,
                reasoning=["No diff hunks detected; defaulted to 'whack'."],
                candidates=[
                    CategoryCandidate(
                        prefix=CommitPrefix.WHACK,
                        score=0.25,
                        reasons=["Fallback when diff is empty."],
                    )
                ],
                ambiguous=False,
                files_analyzed=[],
                total_additions=0,
                total_deletions=0,
                source="rule_based",
                provider_used="rule_based",
            )

        scores: dict[CommitPrefix, float] = {p: 0.0 for p in CommitPrefix}
        reasons: dict[CommitPrefix, list[str]] = {p: [] for p in CommitPrefix}

        def add_signal(prefix: CommitPrefix, weight: float, reason: str) -> None:
            scores[prefix] += weight
            if reason not in reasons[prefix]:
                reasons[prefix].append(reason)

        added_blob = "\n".join(parsed.added_lines).lower()
        removed_blob = "\n".join(parsed.removed_lines).lower()
        full_blob = added_blob + "\n" + removed_blob

        test_files = 0
        doc_files = 0
        ui_files = 0
        new_files = 0
        ml_files = 0
        exp_files = 0
        arch_files = 0

        for f in parsed.files:
            p = f.path.lower()
            name = Path(p).name

            if f.status == "A":
                new_files += 1

            is_test_file = (
                "/test" in f"/{p}"
                or "/tests/" in f"/{p}"
                or "__tests__" in p
                or name.startswith("test_")
                or ".test." in name
                or ".spec." in name
                or "conftest.py" in name
                or "pytest" in name
            )
            is_doc_file = (
                p.endswith((".md", ".mdx", ".rst", ".txt"))
                or "/docs/" in f"/{p}"
                or name.startswith("readme")
                or name.startswith("changelog")
            )

            # Testing & validation (checkpoint)
            if is_test_file:
                test_files += 1
                add_signal(CommitPrefix.CHECKPOINT, 3.2, f"Modified test/validation file `{f.path}`.")

            # Documentation (scribble)
            if is_doc_file:
                doc_files += 1
                add_signal(CommitPrefix.SCRIBBLE, 3.2, f"Modified documentation file `{f.path}`.")

            if is_test_file or is_doc_file:
                continue

            # Experiments & prototypes (experiment)
            if (
                any(k in p for k in ("experiment", "prototype", "poc", "spike", "scratch", "sandbox", "ablation"))
                or p.endswith(".ipynb")
            ):
                exp_files += 1
                add_signal(CommitPrefix.EXPERIMENT, 3.4, f"Detected exploratory/prototype path `{f.path}`.")

            # UI/UX (polish)
            if (
                p.endswith((".css", ".scss", ".sass", ".less", ".svg"))
                or any(k in p for k in ("/components/", "/styles/", "/theme", "/ui/", "/views/", "webview"))
            ):
                ui_files += 1
                add_signal(CommitPrefix.POLISH, 2.3, f"Touched UI/styling module `{f.path}`.")

            # AI/ML (brainwave)
            if any(
                k in p
                for k in (
                    "model", "train", "infer", "embed", "prompt", "llm", "rag",
                    "agent", "classifier", "neural", "torch", "ml/", "ai/",
                )
            ):
                ml_files += 1
                add_signal(CommitPrefix.BRAINWAVE, 2.7, f"Touched AI/ML module `{f.path}`.")

            # Architecture / Refactoring / Config (blueprint)
            if (
                f.status == "R"
                or any(
                    k in p
                    for k in (
                        "architecture", "interface", "protocol", "schema", "migration",
                        "factory", "adapter", "provider", "tsconfig", "pyproject", "package.json",
                    )
                )
            ):
                arch_files += 1
                add_signal(CommitPrefix.BLUEPRINT, 2.1, f"Structural/interface change in `{f.path}`.")

            # Performance (tune) path cues
            if any(k in p for k in ("cache", "perf", "pool", "worker", "queue", "index")):
                add_signal(CommitPrefix.TUNE, 1.8, f"Modified performance/caching module `{f.path}`.")

        # Content-level signals
        # 1. Bug fixes (unbreak)
        bug_hits = re.findall(
            r"\b(fix|fixed|bug|hotfix|crash|null|none|undefined|nan|fallback|guard|recover|retry|exception|traceback|regression|prevent|sanitize|escape|clamp)\b",
            added_blob,
        )
        if bug_hits:
            uniq = sorted(set(bug_hits))[:4]
            weight = min(4.2, 1.5 + 0.65 * len(uniq))
            add_signal(
                CommitPrefix.UNBREAK,
                weight,
                f"Added defensive/fix logic ({', '.join(uniq)}).",
            )
        if re.search(r"(if\s+not\s+\w+|is\s+none|===\s*null|\?\?|\btry\s*:|\bexcept\b|\bcatch\s*\()", added_blob):
            add_signal(CommitPrefix.UNBREAK, 1.4, "Added null/exception guard checks in diff.")

        # 2. Performance (tune)
        perf_hits = re.findall(
            r"\b(cache|lru_cache|memoize|batch|async|await|pool|index|parallel|concurrent|debounce|throttle|vectorize|latency|throughput|optimize|faster|stream)\b",
            added_blob,
        )
        if perf_hits:
            uniq = sorted(set(perf_hits))[:4]
            add_signal(
                CommitPrefix.TUNE,
                min(4.4, 1.8 + 0.7 * len(uniq)),
                f"Introduced performance/concurrency constructs ({', '.join(uniq)}).",
            )

        # 3. AI/ML (brainwave)
        ml_hits = re.findall(
            r"\b(torch|tensorflow|keras|sklearn|transformers|openai|anthropic|gemini|ollama|embedding|embeddings|cosine|tokenizer|prompt|system_prompt|fine_tune|epoch|loss|accuracy|rag|vector_store|langchain|predict)\b",
            added_blob,
        )
        if ml_hits:
            uniq = sorted(set(ml_hits))[:4]
            add_signal(
                CommitPrefix.BRAINWAVE,
                min(4.8, 1.9 + 0.75 * len(uniq)),
                f"Detected AI/ML implementation tokens ({', '.join(uniq)}).",
            )

        # 4. Testing (checkpoint)
        test_hits = re.findall(
            r"\b(assert|expect|pytest|unittest|describe|it\(|mock|patch|fixture|verify|validate)\b",
            added_blob,
        )
        if test_hits and test_files == 0:
            uniq = sorted(set(test_hits))[:4]
            add_signal(
                CommitPrefix.CHECKPOINT,
                min(3.0, 1.0 + 0.5 * len(uniq)),
                f"Added assertion/validation logic ({', '.join(uniq)}).",
            )

        # 5. UI/UX (polish)
        ui_hits = re.findall(
            r"\b(padding|margin|color|background|border|flex|grid|hover|focus|aria-|tooltip|animation|transition|theme|layout|button|modal|badge)\b",
            added_blob,
        )
        if ui_hits:
            uniq = sorted(set(ui_hits))[:4]
            add_signal(
                CommitPrefix.POLISH,
                min(3.8, 1.2 + 0.55 * len(uniq)),
                f"Detected UI/UX styling and interaction tokens ({', '.join(uniq)}).",
            )

        # 6. Experiments (experiment)
        exp_hits = re.findall(
            r"\b(prototype|experimental|experiment|ablation|benchmark|poc|wip|trial|heuristic_v2|baseline)\b",
            added_blob,
        )
        if exp_hits:
            uniq = sorted(set(exp_hits))[:3]
            add_signal(
                CommitPrefix.EXPERIMENT,
                min(3.8, 1.6 + 0.7 * len(uniq)),
                f"Detected prototype/experiment indicators ({', '.join(uniq)}).",
            )

        # 7. Architecture / Refactor (blueprint)
        if parsed.total_deletions > 15 and parsed.total_additions > 15 and abs(parsed.total_additions - parsed.total_deletions) < max(parsed.total_additions, parsed.total_deletions) * 0.6:
            add_signal(
                CommitPrefix.BLUEPRINT,
                1.8,
                f"Balanced additions (+{parsed.total_additions}) and deletions (-{parsed.total_deletions}) suggest structural refactoring.",
            )
        arch_hits = re.findall(
            r"\b(abc|abstractmethod|interface|protocol|refactor|decouple|abstract|adapter|factory|baseclass|migrate|dependency)\b",
            added_blob,
        )
        if arch_hits:
            uniq = sorted(set(arch_hits))[:4]
            add_signal(
                CommitPrefix.BLUEPRINT,
                min(4.0, 1.4 + 0.65 * len(uniq)),
                f"Detected architectural abstraction keywords ({', '.join(uniq)}).",
            )

        # 8. Docs inside code (scribble)
        doc_lines = sum(
            1
            for line in parsed.added_lines
            if line.strip().startswith(("#", "//", "/*", "*", '"""', "'''"))
        )
        if doc_lines >= max(4, int(len(parsed.added_lines) * 0.65)) and doc_files == 0:
            add_signal(CommitPrefix.SCRIBBLE, 2.4, "Diff consists predominantly of docstrings or inline documentation.")

        # 9. New features (whack)
        if new_files > 0 and test_files < len(parsed.files) and doc_files < len(parsed.files):
            add_signal(CommitPrefix.WHACK, 2.2 + min(1.4, 0.4 * new_files), f"Added {new_files} new source file(s).")
        if parsed.symbols_added and test_files == 0 and doc_files == 0:
            add_signal(
                CommitPrefix.WHACK,
                1.1 + min(0.9, 0.25 * len(parsed.symbols_added)),
                f"Introduced new symbol(s): {', '.join(parsed.symbols_added[:4])}.",
            )
        feat_hits = re.findall(
            r"\b(endpoint|route|command|oauth|auth|login|signup|webhook|upload|notify|register)\b",
            full_blob,
        )
        if feat_hits:
            uniq = sorted(set(feat_hits))[:4]
            add_signal(CommitPrefix.WHACK, min(3.4, 1.3 + 0.55 * len(uniq)), f"Feature keywords detected ({', '.join(uniq)}).")

        # Fallback baseline so total score > 0
        total_score = sum(scores.values())
        if total_score <= 0.0:
            add_signal(CommitPrefix.WHACK, 1.5, "General implementation changes across workspace files.")
            total_score = sum(scores.values())

        # Normalize into sorted candidates
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        non_zero = [(p, s) for p, s in ranked if s > 0.0]
        top_prefix, top_raw = non_zero[0]

        candidates: list[CategoryCandidate] = []
        for prefix, raw_score in non_zero[:4]:
            norm = round(min(0.98, raw_score / max(total_score, 1e-6)), 3)
            candidates.append(
                CategoryCandidate(
                    prefix=prefix,
                    score=norm,
                    reasons=reasons[prefix][:3],
                )
            )

        confidence = candidates[0].score
        # Boost confidence when dominant signal is uncontested
        if len(candidates) == 1:
            confidence = min(0.96, max(0.74, confidence))
        elif candidates[0].score - candidates[1].score > 0.35:
            confidence = min(0.95, candidates[0].score + 0.12)

        ambiguous = False
        if len(candidates) >= 2:
            gap = candidates[0].score - candidates[1].score
            if gap <= ambiguity_threshold or (candidates[1].score >= 0.24 and len(parsed.files) > 1):
                ambiguous = True

        description = self._build_description(top_prefix, parsed, max_desc_len)
        primary_reasons = list(candidates[0].reasons)
        if ambiguous and len(candidates) >= 2:
            primary_reasons.append(
                f"Mixed signals detected: also matches `{candidates[1].prefix.value}` ({int(candidates[1].score * 100)}%)."
            )

        return CommitClassification(
            prefix=top_prefix,
            description=description,
            message=f"{top_prefix.value}: {description}",
            confidence=round(confidence, 2),
            reasoning=primary_reasons,
            candidates=candidates,
            ambiguous=ambiguous,
            files_analyzed=parsed.files,
            total_additions=parsed.total_additions,
            total_deletions=parsed.total_deletions,
            source="rule_based",
            provider_used="rule_based",
        )

    def _build_description(
        self,
        prefix: CommitPrefix,
        parsed: ParsedDiff,
        max_len: int,
    ) -> str:
        """Synthesize a concise imperative description grounded in changed files and symbols."""
        files = parsed.files
        non_test_non_doc = [
            f for f in files
            if not f.path.lower().endswith((".md", ".txt", ".rst"))
            and "test" not in f.path.lower()
        ]
        primary_file = (non_test_non_doc[0] if non_test_non_doc else files[0]).path
        file_topic = _slug_words(primary_file)

        verb_map: dict[CommitPrefix, str] = {
            CommitPrefix.WHACK: "add",
            CommitPrefix.UNBREAK: "fix",
            CommitPrefix.POLISH: "refine",
            CommitPrefix.BRAINWAVE: "implement",
            CommitPrefix.EXPERIMENT: "prototype",
            CommitPrefix.BLUEPRINT: "refactor",
            CommitPrefix.SCRIBBLE: "document",
            CommitPrefix.TUNE: "optimize",
            CommitPrefix.CHECKPOINT: "add tests for",
        }
        verb = verb_map[prefix]

        if prefix == CommitPrefix.SCRIBBLE:
            if "readme" in primary_file.lower():
                desc = "update project readme documentation"
            else:
                desc = f"document {file_topic}"
        elif prefix == CommitPrefix.CHECKPOINT:
            target = file_topic.replace("test ", "").replace(" spec", "").strip()
            desc = f"add tests for {target or 'core module'}"
        elif parsed.symbols_added:
            sym = _symbol_phrase(parsed.symbols_added[0])
            leading_verbs = ("add ", "fix ", "test ", "optimize ", "refactor ", "implement ", "document ", "prototype ")
            if sym.startswith(leading_verbs):
                desc = sym
            elif prefix == CommitPrefix.UNBREAK:
                desc = f"fix {sym} handling in {file_topic}"
            elif prefix == CommitPrefix.TUNE:
                desc = f"optimize {sym} in {file_topic}"
            else:
                desc = f"{verb} {sym}"
        else:
            if len(files) == 1:
                action = "add" if files[0].status == "A" else verb
                desc = f"{action} {file_topic}"
            else:
                parent = Path(primary_file).parent.name
                scope = _slug_words(parent) if parent and parent != "." else file_topic
                desc = f"{verb} {scope} across {len(files)} files"

        desc = re.sub(r"\s+", " ", desc).strip().rstrip(".")
        if len(desc) > max_len:
            desc = desc[: max_len - 3].rstrip() + "..."
        return desc or "update repository changes"
