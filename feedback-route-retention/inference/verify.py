"""Check bounded tactic continuations against an unchanged fixture declaration."""

import re
import subprocess
import textwrap

MAX_CHARS = 4096
MAX_LINES = 48
NO_AXIOMS = "'target' does not depend on any axioms"
TACTICS = {
    "apply", "assumption", "cases", "constructor", "contradiction", "exact",
    "exfalso", "intro", "intros", "left", "obtain", "rcases", "refine",
    "rename_i", "rfl", "right", "trans", "trivial",
}
NO_ARGUMENTS = {
    "assumption", "constructor", "contradiction", "exfalso", "left", "rfl", "right",
    "trivial",
}
RESERVED = {
    "axiom", "by", "def", "declare", "deriving", "elab", "example", "import",
    "initialize", "macro", "mutual", "namespace", "opaque", "open", "run_tac",
    "section", "set_option", "sorry", "sorryAx", "syntax", "theorem", "unsafe",
}
IDENT = r"(?:[^\W\d]|_)[\w']*(?:\.(?:[^\W\d]|_)[\w']*|\.[0-9]+)*"
TOKEN = re.compile(rf"{IDENT}|[0-9]+|\?_\b|:=|=>|->|[()\[\]{{}},.:=+*/<>⟨⟩→←↔∀∃∧∨¬≤≥≠|@-]")
FENCE = re.compile(r"```(?:lean4?)? *\n(.*?)\n```", re.DOTALL)


def normalize_completion(raw):
    if len(raw) > MAX_CHARS:
        raise ValueError("completion exceeds character limit")
    raw = raw.replace("\r\n", "\n")
    if any(ord(char) < 32 and char != "\n" for char in raw):
        raise ValueError("completion contains control characters")
    script = textwrap.dedent(raw).strip("\n ")
    fenced = FENCE.fullmatch(script)
    if fenced:
        script = textwrap.dedent(fenced[1]).strip("\n ")
    if script.startswith("by\n"):
        script = textwrap.dedent(script[3:]).strip("\n ")
    elif script.startswith("by "):
        script = textwrap.dedent(" " * 3 + script[3:]).strip("\n ")
    lines = script.split("\n")
    if not script or len(lines) > MAX_LINES:
        raise ValueError("empty completion or too many lines")
    if any(mark in script for mark in ("--", "/-", "-/")):
        raise ValueError("comments are outside the tactic grammar")
    for number, line in enumerate(lines, 1):
        line = line.strip(" ")
        if not line:
            continue
        if line.startswith("· "):
            line = line[2:].lstrip(" ")
        command, _, arguments = line.partition(" ")
        if command not in TACTICS or (arguments.strip() and command in NO_ARGUMENTS):
            raise ValueError(f"line {number}: unsupported tactic syntax")
        pos = 0
        while pos < len(arguments):
            if arguments[pos] == " ":
                pos += 1
                continue
            match = TOKEN.match(arguments, pos)
            if not match or (
                set(match[0].split(".")) & RESERVED
                or match[0].startswith(("Lean.", "IO.", "System."))
            ):
                raise ValueError(f"line {number}: unsupported term syntax")
            pos = match.end()
    return script


def verify_attempt(variant, scaffold, raw, lean_bin, *, timeout=5.0):
    """Return a Lean verdict, possibly including a grammar or verifier error."""
    result = {
        "checked_theorem": variant["theorem"],
        "normalized_completion": None,
        "lean_status": "rejected",
        "verified": False,
        "lean_stdout": "",
        "lean_stderr": "",
        "verifier_detail": "",
    }
    try:
        script = normalize_completion(raw)
    except ValueError as exc:
        result["verifier_detail"] = str(exc)
        return result
    result["normalized_completion"] = script
    body = f"{scaffold}\n{script}" if scaffold else script
    source = (
        "import Lean\n"
        "set_option warningAsError true\n"
        "set_option linter.unusedVariables false\n"
        "set_option maxHeartbeats 100000\n"
        f"{variant['theorem']} := by\n{textwrap.indent(body, '  ')}\n"
        "#print axioms target\n"
    )
    try:
        completed = subprocess.run(
            [str(lean_bin), "--stdin", "-j", "1"], input=source,
            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        result.update(lean_status="timeout", verifier_detail="Lean wall timeout")
        result["lean_stdout"] = (exc.stdout or b"").decode("utf-8", errors="replace")
        result["lean_stderr"] = (exc.stderr or b"").decode("utf-8", errors="replace")
        return result
    except OSError as exc:
        result.update(lean_status="error", verifier_detail=str(exc))
        return result
    result.update(lean_stdout=completed.stdout, lean_stderr=completed.stderr)
    if completed.returncode < 0:
        result.update(lean_status="error", verifier_detail=f"Lean signal {-completed.returncode}")
    elif completed.returncode:
        result.update(lean_status="fail", verifier_detail=f"Lean exit {completed.returncode}")
    elif completed.stdout.strip() != NO_AXIOMS or completed.stderr.strip():
        result.update(lean_status="fail", verifier_detail="expected axiom-free proof audit")
    else:
        result.update(lean_status="pass", verified=True)
    return result
