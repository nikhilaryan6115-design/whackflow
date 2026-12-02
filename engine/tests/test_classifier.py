"""Tests for staged diff parsing, all 9 commit prefixes, ambiguity, AI fallback, and real git commits."""

from __future__ import annotations

import subprocess
from pathlib import Path

from whackflow.classifier.service import CommitClassifierService
from whackflow.git_integration.git_ops import commit_with_message, get_recent_commits
from whackflow.models import CommitPrefix, ProviderConfig, ProviderType, WhackflowConfig
from whackflow.providers.base import LLMProvider, LLMProviderError


def _init_git_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@whackflow.dev"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "WHACKFLOW Dev"], cwd=tmp_path, check=True)
    return tmp_path


def test_all_nine_commit_prefixes_rule_based() -> None:
    svc = CommitClassifierService()

    samples: list[tuple[CommitPrefix, str]] = [
        (
            CommitPrefix.WHACK,
            """diff --git a/src/auth/google_oauth.py b/src/auth/google_oauth.py
new file mode 100644
--- /dev/null
+++ b/src/auth/google_oauth.py
@@ -0,0 +1,6 @@
+def add_google_authentication(client_id: str) -> dict:
+    return {"oauth": "google", "client_id": client_id}
""",
        ),
        (
            CommitPrefix.UNBREAK,
            """diff --git a/src/auth/session.py b/src/auth/session.py
--- a/src/auth/session.py
+++ b/src/auth/session.py
@@ -10,2 +10,5 @@ def parse_token(token):
-    return token.strip()
+    if token is None:
+        return ""
+    # fix null crash bug on expired session
+    return token.strip()
""",
        ),
        (
            CommitPrefix.POLISH,
            """diff --git a/src/styles/sidebar.css b/src/styles/sidebar.css
--- a/src/styles/sidebar.css
+++ b/src/styles/sidebar.css
@@ -1,3 +1,6 @@
+.panel-card {
+  padding: 12px;
+  border: 1px solid #2d313b;
+  transition: background 0.15s ease;
+}
""",
        ),
        (
            CommitPrefix.BRAINWAVE,
            """diff --git a/src/ml/classifier_model.py b/src/ml/classifier_model.py
new file mode 100644
--- /dev/null
+++ b/src/ml/classifier_model.py
@@ -0,0 +1,7 @@
+import torch
+from transformers import AutoTokenizer
+
+def build_embedding_prompt(text: str):
+    tokenizer = AutoTokenizer.from_pretrained("mini")
+    return tokenizer(text)
""",
        ),
        (
            CommitPrefix.EXPERIMENT,
            """diff --git a/experiments/rag_prototype.py b/experiments/rag_prototype.py
new file mode 100644
--- /dev/null
+++ b/experiments/rag_prototype.py
@@ -0,0 +1,4 @@
+# Exploratory prototype / PoC ablation benchmark
+def run_ablation_poc():
+    return {"baseline": 0.72}
""",
        ),
        (
            CommitPrefix.BLUEPRINT,
            """diff --git a/src/providers/interface.py b/src/providers/interface.py
--- a/src/providers/interface.py
+++ b/src/providers/interface.py
@@ -1,20 +1,18 @@
-def legacy_call_one(): pass
-def legacy_call_two(): pass
-def legacy_call_three(): pass
+from abc import ABC, abstractmethod
+
+class BaseProviderAdapter(ABC):
+    @abstractmethod
+    def refactor_interface(self):
+        pass
""",
        ),
        (
            CommitPrefix.SCRIBBLE,
            """diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1,2 +1,5 @@
 # Project
+
+## Architecture Notes
+Updated developer guide and onboarding documentation.
""",
        ),
        (
            CommitPrefix.TUNE,
            """diff --git a/src/cache/query_index.py b/src/cache/query_index.py
--- a/src/cache/query_index.py
+++ b/src/cache/query_index.py
@@ -1,3 +1,6 @@
+from functools import lru_cache
+
+@lru_cache(maxsize=512)
+async def batch_indexed_lookup(keys: tuple[str, ...]):
+    return list(keys)
""",
        ),
        (
            CommitPrefix.CHECKPOINT,
            """diff --git a/tests/test_auth.py b/tests/test_auth.py
new file mode 100644
--- /dev/null
+++ b/tests/test_auth.py
@@ -0,0 +1,5 @@
+import pytest
+
+def test_token_validation():
+    assert True
""",
        ),
    ]

    for expected, diff_text in samples:
        res = svc.classify_raw_diff(
            diff_text,
            config=WhackflowConfig(ai=ProviderConfig(provider=ProviderType.RULE_BASED)),
        )
        assert res.prefix == expected, f"Expected {expected}, got {res.prefix} ({res.reasoning})"
        assert res.message.startswith(f"{expected.value}: ")
        assert 0.0 < res.confidence <= 1.0


def test_ambiguous_multi_category_detection() -> None:
    svc = CommitClassifierService()
    mixed_diff = """diff --git a/src/ml/embedder.py b/src/ml/embedder.py
new file mode 100644
--- /dev/null
+++ b/src/ml/embedder.py
@@ -0,0 +1,6 @@
+import torch
+def compute_embeddings(prompt: str):
+    return prompt
diff --git a/tests/test_embedder.py b/tests/test_embedder.py
new file mode 100644
--- /dev/null
+++ b/tests/test_embedder.py
@@ -0,0 +1,4 @@
+import pytest
+def test_compute_embeddings():
+    assert True
"""
    res = svc.classify_raw_diff(
        mixed_diff,
        config=WhackflowConfig(ai=ProviderConfig(provider=ProviderType.RULE_BASED)),
    )
    prefixes = {c.prefix for c in res.candidates}
    assert res.ambiguous is True
    assert CommitPrefix.BRAINWAVE in prefixes
    assert CommitPrefix.CHECKPOINT in prefixes


def test_ai_provider_failure_fallback(monkeypatch) -> None:
    class FailingProvider(LLMProvider):
        name = "ollama"

        def is_available(self) -> bool:
            return True

        def complete_text(self, system_prompt: str, user_prompt: str) -> str:
            raise LLMProviderError("Connection refused on 127.0.0.1:11434")

    monkeypatch.setattr("whackflow.classifier.service.build_provider", lambda cfg: FailingProvider())

    svc = CommitClassifierService()
    diff_text = """diff --git a/tests/test_smoke.py b/tests/test_smoke.py
new file mode 100644
--- /dev/null
+++ b/tests/test_smoke.py
@@ -0,0 +1,3 @@
+def test_smoke():
+    assert 1 == 1
"""
    res = svc.classify_raw_diff(diff_text, config=WhackflowConfig())
    assert res.source == "rule_based"
    assert res.prefix == CommitPrefix.CHECKPOINT
    assert res.fallback_reason is not None
    assert "Connection refused" in res.fallback_reason


def test_real_git_repo_staged_diff_and_commit(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    feature = repo / "oauth_login.py"
    feature.write_text("def add_google_authentication():\n    return True\n", encoding="utf-8")
    subprocess.run(["git", "add", "oauth_login.py"], cwd=repo, check=True)

    svc = CommitClassifierService()
    res = svc.classify_repo(
        str(repo),
        config=WhackflowConfig(ai=ProviderConfig(provider=ProviderType.RULE_BASED)),
    )
    assert res.prefix == CommitPrefix.WHACK
    assert len(res.files_analyzed) == 1
    assert res.files_analyzed[0].path == "oauth_login.py"

    commit_with_message(repo, res.message)
    commits = get_recent_commits(repo, limit=1)
    assert commits == [res.message]
