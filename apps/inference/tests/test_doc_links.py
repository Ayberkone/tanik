"""Every relative link in README.md and docs/*.md must point at a file that exists.

No network: absolute URLs (http, https, mailto, ...) and pure in-page anchors
(`#section`) are skipped. Only the path part of a relative link is checked;
a `#fragment` or `?query` suffix is dropped before resolving. Links inside
fenced code blocks and inline code spans are ignored, since those are
examples, not navigation.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]

DOC_FILES = sorted([REPO_ROOT / "README.md", *(REPO_ROOT / "docs").glob("*.md")])

# [text](target) and ![alt](target); target stops at whitespace or ')'.
INLINE_LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
# [label]: target  (reference-style definitions)
REF_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$", re.MULTILINE)
FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
CODE_SPAN = re.compile(r"`[^`\n]*`")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def _strip_code(text: str) -> str:
    return CODE_SPAN.sub("", FENCE.sub("", text))


def relative_links(text: str) -> list[str]:
    """Return the path part of every relative link in a markdown text."""
    body = _strip_code(text)
    out = []
    for target in INLINE_LINK.findall(body) + REF_DEF.findall(body):
        if SCHEME.match(target) or target.startswith(("#", "//")):
            continue
        path = re.split(r"[#?]", target, maxsplit=1)[0]
        if path:
            out.append(unquote(path))
    return out


def test_doc_files_found() -> None:
    assert (REPO_ROOT / "README.md") in DOC_FILES
    assert len(DOC_FILES) > 5


def test_parser_handles_link_forms() -> None:
    text = (
        "[a](docs/x.md) [b](./y.md#sec) ![img](img/p.png \"title\") "
        "[c](https://example.com) [d](#local) [e](mailto:a@b.c) "
        "`[f](code-span.md)`\n\n```\n[g](fenced.md)\n```\n"
        "[ref]: ../z.md\n[h](<with%20space.md>)\n"
    )
    assert relative_links(text) == [
        "docs/x.md",
        "./y.md",
        "img/p.png",
        "with space.md",
        "../z.md",
    ]


def broken_links(doc: Path, root: Path = REPO_ROOT) -> list[str]:
    """Relative links in `doc` whose target does not exist (`/x` = repo root)."""
    broken = []
    for link in relative_links(doc.read_text(encoding="utf-8")):
        base = root if link.startswith("/") else doc.parent
        if not (base / link.lstrip("/")).exists():
            broken.append(link)
    return broken


def test_broken_link_is_reported(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "ok.md").write_text("x")
    doc = tmp_path / "README.md"
    doc.write_text("[ok](docs/ok.md#a) [root](/docs/ok.md) [gone](docs/missing.md)")
    assert broken_links(doc, root=tmp_path) == ["docs/missing.md"]


@pytest.mark.parametrize("doc", DOC_FILES, ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_relative_links_resolve(doc: Path) -> None:
    broken = broken_links(doc)
    assert not broken, f"{doc.relative_to(REPO_ROOT)} has broken relative links: {broken}"
