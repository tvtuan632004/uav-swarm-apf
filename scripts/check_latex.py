"""Structural checks of a LaTeX paper without a LaTeX installation (T21).

Spec: docs/specs/T21-icuas-draft.md §5. Checks balanced environments and braces, that every
\\input, \\includegraphics, \\ref and \\cite resolves, counts the words of the abstract and the
body, and checks that every decimal number and every integer >= 10 in the text appears in a
source file or in the derived numbers of scripts/paper_margins.py.

Run: uv run python scripts/check_latex.py paper/icuas2027.tex
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_ABSTRACT = 180
MAX_BODY = 4500  # T22 (was 4300 in T21)
SOURCES = (  # spec §6: where every number of the draft must come from
    "paper/tables/*.tex",
    "paper/figures/*.tex",
    "docs/decisions.md",
    "docs/paper-notes.md",
    "configs/experiments/main-*.yaml",
    "configs/tuning/search*.yaml",
    "src/uavapf/scenarios/generate.py",
    "src/uavapf/control/apf.py",
    "src/uavapf/control/reset.py",
    "src/uavapf/control/reference.py",
    "src/uavapf/experiments/runner.py",
    "src/uavapf/baselines/hocbf.py",
)
DERIVED = {  # number in the draft -> quantity computed by scripts/paper_margins.py
    "7.30": "A_F, S1 N5 (m²/s³)",
    "1.69": "largest W(0), S1 N5, seeds 0-99 (m²/s²)",
    "509.1": "largest W-bar, S1 N5 (m²/s²)",
    "0.562": "pair separation bound, S1 N5 (m)",
    "0.054": "obstacle clearance bound, S1 N5 (m)",
    "0.042": "obstacle clearance bound at 1 m slot clearance (m)",
    "0.0275": "rho** - rho*, a_max 2 (m), rounded down",
    "0.0265": "rho** - rho*, a_max 3 (m), rounded down",
    "0.0253": "rho** - rho*, a_max 5 (m), rounded down",
    "0.4677": "crossover clearance rho_c at 1.5 m/s (m), T22",
}
FLOATS = ("table", "table*", "figure", "figure*")
MATH_ENVS = ("equation", "equation*", "align", "align*", "gather", "gather*", "multline")
MATH_ENVS += ("multline*", "displaymath", "eqnarray", "eqnarray*")
REF_CMDS = ("ref", "eqref", "cref", "Cref", "autoref", "pageref")

_ENV = re.compile(r"\\(begin|end)\s*\{([^}]*)\}")
_INPUT = re.compile(r"\\(?:input|include)\s*\{([^}]*)\}")
_GRAPHICS = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
_LABEL = re.compile(r"\\label\s*\{([^}]*)\}")
_REF = re.compile(r"\\(?:" + "|".join(REF_CMDS) + r")\s*\{([^}]*)\}")
_CITE = re.compile(r"\\cite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]\s*)*\{([^}]*)\}")
_BIBKEY = re.compile(r"@\s*\w+\s*\{\s*([^,\s]+)\s*,")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")
_WORD = re.compile(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*")


@dataclass
class Report:
    """Problems found and word counts (abstract, body)."""

    problems: list[str] = field(default_factory=list)
    abstract_words: int = 0
    body_words: int = 0

    @property
    def ok(self) -> bool:
        return not self.problems


def strip_comments(text: str) -> str:
    """Remove every unescaped % and the rest of its line; keep the line breaks."""
    out = []
    for line in text.split("\n"):
        cut = len(line)
        for m in re.finditer("%", line):
            backslashes = len(line[: m.start()]) - len(line[: m.start()].rstrip("\\"))
            if backslashes % 2 == 0:
                cut = m.start()
                break
        out.append(line[:cut])
    return "\n".join(out)


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def check_structure(text: str, name: str) -> list[str]:
    """Balanced \\begin/\\end in order and balanced braces in comment-free ``text``."""
    problems = []
    stack: list[tuple[str, int]] = []
    for m in _ENV.finditer(text):
        kind, env = m.group(1), m.group(2).strip()
        if kind == "begin":
            stack.append((env, m.start()))
        elif not stack:
            problems.append(f"{name}:{_line(text, m.start())}: \\end{{{env}}} without \\begin")
        elif stack[-1][0] != env:
            open_env, pos = stack.pop()
            problems.append(
                f"{name}:{_line(text, m.start())}: \\end{{{env}}} closes \\begin{{{open_env}}}"
                f" of line {_line(text, pos)}"
            )
        else:
            stack.pop()
    for env, pos in stack:
        problems.append(f"{name}:{_line(text, pos)}: \\begin{{{env}}} is never closed")
    plain = text.replace("\\\\", "  ").replace("\\{", "  ").replace("\\}", "  ")
    depth = 0
    for i, ch in enumerate(plain):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                problems.append(f"{name}:{_line(text, i)}: unmatched closing brace")
                depth = 0
    if depth:
        problems.append(f"{name}: {depth} unclosed brace(s)")
    return problems


def _split_keys(group: str) -> list[str]:
    return [k.strip() for k in group.split(",") if k.strip()]


def _remove_envs(text: str, envs: tuple[str, ...]) -> str:
    for env in envs:
        pattern = re.compile(
            r"\\begin\s*\{" + re.escape(env) + r"\}.*?\\end\s*\{" + re.escape(env) + r"\}",
            re.DOTALL,
        )
        text = pattern.sub(" ", text)
    return text


def _remove_math(text: str) -> str:
    text = _remove_envs(text, MATH_ENVS)
    text = re.sub(r"\\\[.*?\\\]", " ", text, flags=re.DOTALL)
    text = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.DOTALL)
    text = re.sub(r"\\\(.*?\\\)", " ", text, flags=re.DOTALL)
    return re.sub(r"(?<!\\)\$.*?(?<!\\)\$", " ", text, flags=re.DOTALL)


def _remove_reference_args(text: str) -> str:
    for pattern in (_CITE, _REF, _LABEL, _INPUT, _GRAPHICS):
        text = pattern.sub(" ", text)
    text = re.sub(r"\\bibliography(?:style)?\s*\{[^}]*\}", " ", text)
    return re.sub(r"\\(?:begin|end)\s*\{[^}]*\}", " ", text)


def count_words(text: str) -> int:
    """Words of comment-free LaTeX outside math; command names are not words."""
    text = _remove_reference_args(_remove_math(text))
    text = re.sub(r"\\[A-Za-z@]+\*?", " ", text)  # control words; their arguments stay
    text = re.sub(r"\\.", " ", text)  # control symbols such as \, or \&
    text = text.replace("~", " ")
    return len(_WORD.findall(text))


def document_parts(text: str) -> tuple[str, str]:
    """(abstract, body) of comment-free ``text``; floats removed from the body."""
    start = text.find("\\begin{document}")
    doc = text[start:] if start >= 0 else text
    end = len(doc)
    for marker in ("\\bibliographystyle", "\\bibliography", "\\end{document}"):
        pos = doc.find(marker)
        if pos >= 0:
            end = min(end, pos)
    doc = doc[:end]
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc, re.DOTALL)
    abstract = m.group(1) if m else ""
    body = doc[m.end() :] if m else doc
    return abstract, _remove_envs(body, FLOATS)


def number_tokens(text: str) -> list[tuple[str, int]]:
    """Decimal numbers and integers >= 10 of comment-free ``text``, without exponents."""
    text = _remove_reference_args(text)
    out = []
    for m in _NUMBER.finditer(text):
        before = text[max(0, m.start() - 3) : m.start()]
        if re.search(r"[\^_]\{?-?$", before):
            continue  # exponent or subscript
        token = m.group(0)
        if "." in token or int(token) >= 10:
            out.append((token, m.start()))
    return out


def load_sources(root: Path = ROOT, patterns: tuple[str, ...] = SOURCES) -> str:
    """Concatenated text of every source file of spec §6."""
    texts = []
    for pattern in patterns:
        paths = sorted(root.glob(pattern))
        if not paths:
            raise FileNotFoundError(f"no source file matches {pattern}")
        texts.extend(p.read_text(encoding="utf-8") for p in paths)
    return "\n".join(texts)


def _in_sources(token: str, sources: str) -> bool:
    """``token`` occurs as a whole number in ``sources``; an integer may also be written n.0."""
    if re.search(r"(?<![\d.])" + re.escape(token) + r"(?!\.?\d)", sources):
        return True
    if "." in token:
        return False
    return re.search(r"(?<![\d.])" + re.escape(token) + r"\.0+(?!\d)", sources) is not None


def check(
    path: Path,
    *,
    max_abstract: int = MAX_ABSTRACT,
    max_body: int = MAX_BODY,
    sources: str | None = None,
    derived: dict[str, str] | None = None,
) -> Report:
    """Run every check of spec §5 on the LaTeX file ``path``.

    ``sources`` is the text the numbers must come from (default: :func:`load_sources`); pass
    an empty string together with ``derived`` to restrict it in tests.
    """
    report = Report()
    folder = path.parent
    text = strip_comments(path.read_text(encoding="utf-8"))
    report.problems += check_structure(text, path.name)
    labels: Counter[str] = Counter(_LABEL.findall(text))
    texts = [text]
    for m in _INPUT.finditer(text):
        name = m.group(1).strip()
        target = folder / (name if Path(name).suffix else name + ".tex")
        if not target.is_file():
            report.problems.append(f"{path.name}:{_line(text, m.start())}: missing input {name}")
            continue
        sub = strip_comments(target.read_text(encoding="utf-8"))
        report.problems += check_structure(sub, str(target.relative_to(folder)))
        labels.update(_LABEL.findall(sub))
        texts.append(sub)
    for t in texts:
        for m in _GRAPHICS.finditer(t):
            if not (folder / m.group(1).strip()).is_file():
                report.problems.append(f"missing graphics file {m.group(1).strip()}")
    for label, n in labels.items():
        if n > 1:
            report.problems.append(f"label {label} defined {n} times")
    for t in texts:
        for m in _REF.finditer(t):
            for key in _split_keys(m.group(1)):
                if key not in labels:
                    report.problems.append(f"undefined reference {key}")
    bib = folder / "references.bib"
    keys = set(_BIBKEY.findall(bib.read_text(encoding="utf-8"))) if bib.is_file() else set()
    if not bib.is_file():
        report.problems.append("references.bib not found next to the paper")
    for m in _CITE.finditer(text):
        for key in _split_keys(m.group(1)):
            if key not in keys:
                report.problems.append(f"{path.name}:{_line(text, m.start())}: unknown cite {key}")
    abstract, body = document_parts(text)
    report.abstract_words = count_words(abstract)
    report.body_words = count_words(body)
    if report.abstract_words > max_abstract:
        report.problems.append(f"abstract has {report.abstract_words} words (max {max_abstract})")
    if report.body_words > max_body:
        report.problems.append(f"body has {report.body_words} words (max {max_body})")
    src = load_sources() if sources is None else sources
    allowed = DERIVED if derived is None else derived
    start = text.find("\\begin{document}")
    for token, pos in number_tokens(text[max(start, 0) :]):
        if token not in allowed and not _in_sources(token, src):
            line = _line(text, max(start, 0) + pos)
            report.problems.append(f"{path.name}:{line}: number {token} not found in the sources")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tex", type=Path)
    args = parser.parse_args(argv)
    report = check(args.tex)
    for problem in report.problems:
        print(problem)
    print(f"abstract: {report.abstract_words} words (max {MAX_ABSTRACT})")
    print(f"body: {report.body_words} words (max {MAX_BODY})")
    print("OK" if report.ok else f"{len(report.problems)} problem(s)")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
