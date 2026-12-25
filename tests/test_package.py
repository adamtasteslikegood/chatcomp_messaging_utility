"""SPEC-02 M1 acceptance criteria: AC-1 (install and run), AC-2 (no import side effects),
AC-3 (no eval), AC-4 (public names resolve)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import chatcomp
from chatcomp import MessageHistoryManager

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "chatcomp"


def _run(*args, cwd=None):
    return subprocess.run(args, capture_output=True, text=True, cwd=cwd, timeout=60, check=False)


def test_ac1_version_matches_for_module_and_console_script():
    module = _run(sys.executable, "-m", "chatcomp", "--version")
    script = _run(str(Path(sys.executable).with_name("chatcomp")), "--version")
    assert module.returncode == 0, module.stderr
    assert script.returncode == 0, script.stderr
    assert module.stdout == script.stdout == f"chatcomp {chatcomp.__version__}\n"


def test_ac2_import_has_no_side_effects(tmp_path):
    code = (
        "import logging, os, sys\n"
        "import chatcomp, chatcomp.history, chatcomp.manager, chatcomp.client, chatcomp.repl\n"
        "assert logging.getLogger('chatcomp').handlers == [], 'handlers attached'\n"
        "assert 'fastapi' not in sys.modules, 'fastapi imported'\n"
        "assert 'openai' not in sys.modules, 'openai imported'\n"
        "assert 'dotenv' not in sys.modules, 'dotenv imported'\n"
        "assert os.listdir('.') == [], os.listdir('.')\n"
    )
    result = _run(sys.executable, "-c", code, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


def test_ac3_no_eval_or_exec_in_source():
    pattern = re.compile(r"\b(eval|exec)\s*\(")
    offenders = [p.name for p in SRC.glob("*.py") if pattern.search(p.read_text(encoding="utf-8"))]
    assert offenders == []


def test_ac4_every_manager_call_site_resolves():
    call = re.compile(r"\bmanager\.([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    names = set()
    for path in [*SRC.glob("*.py"), ROOT / "openai-ccc-messaging-loop.py"]:
        names.update(call.findall(path.read_text(encoding="utf-8")))
    assert names, "expected at least one manager call site"
    missing = sorted(n for n in names if not hasattr(MessageHistoryManager, n))
    assert missing == []


def test_ac4_no_underscore_wrapped_methods_remain():
    wrapped = re.compile(r"def (_[a-z][a-z0-9_]*_)\(")
    hits = {p.name: wrapped.findall(p.read_text(encoding="utf-8")) for p in SRC.glob("*.py")}
    assert {k: v for k, v in hits.items() if v} == {}


def test_manager_is_composition_not_inheritance():
    assert chatcomp.MessageHistory not in MessageHistoryManager.__mro__
