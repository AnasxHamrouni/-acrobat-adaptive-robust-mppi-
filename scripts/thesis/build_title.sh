#!/usr/bin/env bash
# Build the title pages from scripts/thesis/title/ (data in titledata.tex):
#   thesis/title.pdf             thesis title page (Russian and English)
#   thesis-annotation/title.pdf  annotation title page (Russian)
# Usage: scripts/thesis/build_title.sh [thesis|annotation|all]   (default: all)
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# shellcheck source=_texenv.sh
source "$repo_root/scripts/thesis/_texenv.sh"

src="$repo_root/scripts/thesis/title"
out="$src/build"
mkdir -p "$out"
which="${1:-all}"
status=0

build() { # name, destination
  ( cd "$src" && pdflatex -interaction=nonstopmode -halt-on-error -file-line-error \
      -output-directory="$out" "$1.tex" >"$out/$1.out" 2>&1 ) || {
    echo "error: $1.tex failed; see $out/$1.log" >&2; tail -15 "$out/$1.out" >&2; status=1; return; }
  cp "$out/$1.pdf" "$2" && echo "wrote ${2#"$repo_root"/}"
}

case "$which" in all | thesis) build title_thesis "$repo_root/thesis/title.pdf" ;; esac
case "$which" in all | annotation) build title_annotation "$repo_root/thesis-annotation/title.pdf" ;; esac
exit "$status"
