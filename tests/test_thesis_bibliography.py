"""Tests for the thesis bibliography tools: bibparse, sync_bib, check_refs."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "thesis"))
import bibparse  # noqa: E402
import check_refs  # noqa: E402
import sync_bib  # noqa: E402

BIB = r"""
@article{good2024,
  title = {{{MPPI}}: A {nested {braced}} title},
  author = "Doe, Jane and Roe, Richard",
  year = 2024,
  journal = {Journal},
  volume = {1}, pages = {1--9},
  doi = {10.1000/xyz},
  file = {/Users/me/Zotero/storage/ABC/paper.pdf},
  keywords = {pdf:author-ms},
  note = {PDF attached is author manuscript}
}
@misc{pre2025,
  title = {A preprint}, author = {Doe, Jane}, year = 2025,
  doi = {10.48550/arXiv.2501.01234}
}
"""


def test_parser_reads_nested_braces_and_quotes() -> None:
    entries = bibparse.parse_bib(BIB)
    assert [e.key for e in entries] == ["good2024", "pre2025"]
    assert entries[0].fields["title"] == "{{MPPI}}: A {nested {braced}} title"
    assert entries[0].fields["author"] == "Doe, Jane and Roe, Richard"
    assert entries[0].fields["year"] == "2024"


def test_sync_drops_local_fields_and_adds_eprint() -> None:
    cleaned = {e.key: sync_bib.clean(e) for e in bibparse.parse_bib(BIB)}
    assert not {"file", "keywords", "note"} & set(cleaned["good2024"].fields)
    assert cleaned["pre2025"].fields["eprint"] == "2501.01234"
    assert cleaned["pre2025"].fields["eprinttype"] == "arXiv"
    with_url = bibparse.parse_bib("@misc{k, title={T}, doi={10.1000/a}, url={https://doi.org/10.1000/a}}")[0]
    assert "url" not in sync_bib.clean(with_url).fields
    no_doi = bibparse.parse_bib("@misc{k, title={T}, url={https://example.org}}")[0]
    assert sync_bib.clean(no_doi).fields["url"] == "https://example.org"


def test_overrides_merge_field_by_field_and_add_new_entries() -> None:
    base = [sync_bib.clean(e) for e in bibparse.parse_bib(BIB)]
    over = bibparse.parse_bib("@article{good2024, pages = {10--19}}\n@article{new1999, title={N}, author={A}, year={1999}, journal={J}}")
    merged = {e.key: e for e in sync_bib.merge(base, over)}
    assert merged["good2024"].fields["pages"] == "10--19" and merged["good2024"].fields["volume"] == "1"
    assert "new1999" in merged


def test_overleaf_compare_reports_added_changed_and_local_only(tmp_path: Path) -> None:
    import import_overleaf

    local, remote = tmp_path / "local", tmp_path / "remote"
    for root in (local, remote):
        (root / "chapters").mkdir(parents=True)
    (local / "chapters/chapter1.tex").write_text("old\n", encoding="utf-8")
    (remote / "chapters/chapter1.tex").write_text("new\n", encoding="utf-8")
    (remote / "chapters/chapter2.tex").write_text("added\n", encoding="utf-8")
    (local / "chapters/chapter3.tex").write_text("local\n", encoding="utf-8")
    (remote / "thesis.aux").write_text("noise\n", encoding="utf-8")  # build output is ignored
    result = import_overleaf.compare(local, remote)
    assert result == {"added": ["chapters/chapter2.tex"], "changed": ["chapters/chapter1.tex"],
                      "local_only": ["chapters/chapter3.tex"]}


def test_log_summary_reports_the_problems_that_matter(tmp_path: Path, capsys) -> None:
    import log_summary

    log = tmp_path / "thesis.log"
    log.write_text(
        "LaTeX Warning: Citation `typo2024' on page 7 undefined on input line 12.\n"
        "LaTeX Warning: Reference `fig:missing' on page 8 undefined on input line 20.\n"
        "Package thesis Warning: Chapter 1 starts on physical page 6, but \\ChapterOneStartPage is 7.\n"
        "Overfull \\hbox (31.2pt too wide) in paragraph at lines 40--41\n"
        "Overfull \\hbox (0.8pt too wide) in paragraph at lines 50--51\n",
        encoding="utf-8",
    )
    blg = tmp_path / "thesis.blg"
    blg.write_text("WARN - The file 'build/thesis.bcf' does not contain any citations!\n", encoding="utf-8")
    log_summary.main([str(log), str(blg)])
    out = capsys.readouterr().out
    assert "TEX-CITE" in out and "typo2024" in out
    assert "TEX-REF" in out and "TEX-PAGE" in out
    assert "31.2pt" in out and "0.8pt" not in out  # tiny overfull boxes are invisible
    assert "BIBER" not in out


def make_project(tmp_path: Path, tex: str, bib: str) -> Path:
    (tmp_path / "chapters").mkdir()
    (tmp_path / "chapters" / "chapter1.tex").write_text(tex, encoding="utf-8")
    (tmp_path / "thesis.tex").write_text("\\documentclass{article}\n", encoding="utf-8")
    (tmp_path / "ref.bib").write_text(bib, encoding="utf-8")
    return tmp_path


def rules(findings) -> set[str]:
    return {f.rule for f in findings}


def test_undefined_citation_key_is_an_error(tmp_path: Path) -> None:
    project = make_project(tmp_path, "Text~\\cite{good2024,typo2024}. % \\cite{commented}\n", BIB)
    findings = check_refs.check(project)
    errors = [f for f in findings if f.severity == "error"]
    assert [f.rule for f in errors] == ["REF-UNDEFINED-KEY"]
    assert "typo2024" in errors[0].message and errors[0].line == 1


def test_unused_and_incomplete_entries(tmp_path: Path) -> None:
    bib = BIB + "\n@article{partial, title = {T}, year = {2020}}\n@article{good2024, title={dup}, author={A}, year={1}, journal={J}}\n"
    project = make_project(tmp_path, "Text~\\cite{partial}.\n", bib)
    found = rules(check_refs.check(project))
    assert {"BIB-UNUSED", "BIB-MISSING-FIELD", "BIB-DUPLICATE-KEY"} <= found


def test_preprint_note_only_for_cited_entries(tmp_path: Path) -> None:
    cited = check_refs.check(make_project(tmp_path, "Text~\\cite{pre2025}.\n", BIB))
    assert "BIB-PREPRINT" in rules(cited)


def test_template_dummy_entries_are_flagged(tmp_path: Path) -> None:
    bib = "@article{A, author={A. A. Aardvark}, title={Article title}, journal={J}, year={1900}}\n"
    assert "BIB-PLACEHOLDER" in rules(check_refs.check(make_project(tmp_path, "Text~\\cite{A}.\n", bib)))
