#!/usr/bin/env bash
# Build a thesis LaTeX project with latexmk: pdfLaTeX + biber, the same pipeline as Overleaf.
#
#   scripts/thesis/build.sh                          build thesis/thesis.tex
#   scripts/thesis/build.sh thesis-annotation        build the annotation project
#   scripts/thesis/build.sh --watch                  rebuild on every change (latexmk -pvc)
#   scripts/thesis/build.sh --clean                  delete build output
#   scripts/thesis/build.sh ROOT.tex [OUTDIR]        form used by the LaTeX Workshop recipe
#
# Output: <project>/build/<name>.pdf (git-ignored, never exported to Overleaf).
set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

# shellcheck source=_texenv.sh
source "$repo_root/scripts/thesis/_texenv.sh"

root="" outdir="" watch=0 clean=0
while [ $# -gt 0 ]; do
  case "$1" in
    --watch) watch=1 ;;
    --clean) clean=1 ;;
    --outdir) outdir="$2"; shift ;;
    thesis) root="$repo_root/thesis/thesis.tex" ;;
    thesis-annotation | annotation) root="$repo_root/thesis-annotation/thesis.tex" ;;
    *.tex) root="$1" ;;
    *)
      if [ -n "$root" ] && [ -z "$outdir" ]; then outdir="$1"
      else echo "error: unknown argument: $1" >&2; exit 2; fi
      ;;
  esac
  shift
done

root="${root:-$repo_root/thesis/thesis.tex}"
rootdir="$(cd "$(dirname "$root")" && pwd)"
rootfile="$(basename "$root")"
jobname="${rootfile%.tex}"
outdir="${outdir:-build}"
case "$outdir" in /*) ;; *) outdir="$rootdir/$outdir" ;; esac

cd "$rootdir" || exit 1

if [ "$clean" -eq 1 ]; then
  latexmk -C -outdir="$outdir" "$rootfile" >/dev/null 2>&1
  rm -rf "$outdir"
  echo "cleaned $outdir"
  exit 0
fi

# \include writes <outdir>/chapters/*.aux, so the project's subdirectories must exist in the output dir.
mkdir -p "$outdir"
while IFS= read -r sub; do mkdir -p "$outdir/$sub"; done < <(
  find . -mindepth 1 -type d -not -path './build*' -not -path './.*' | sed 's|^\./||'
)

args=(-pdf -synctex=1 -interaction=nonstopmode -file-line-error -outdir="$outdir")
[ "$watch" -eq 1 ] && args+=(-pvc -view=none)

latexmk "${args[@]}" "$rootfile"
status=$?

# Replace the pdfpages-included title with thesis/title.pdf verbatim. pdfpages
# reboxes the Google-Doc form into the LaTeX page geometry and shifts the layout.
if [ "$status" -eq 0 ] && [ -f "$rootdir/title.pdf" ] && [ -f "$outdir/$jobname.pdf" ]; then
  if command -v python3 >/dev/null 2>&1; then
    python3 "$repo_root/scripts/thesis/splice_title.py" "$rootdir/title.pdf" "$outdir/$jobname.pdf" || status=$?
  fi
fi

if command -v python3 >/dev/null 2>&1; then
  python3 "$repo_root/scripts/thesis/log_summary.py" "$outdir/$jobname.log" "$outdir/$jobname.blg"
fi
if [ "$status" -ne 0 ]; then
  echo "build failed (latexmk exit $status). Missing package? Run: python3 scripts/thesis/tex_deps.py" >&2
fi
exit "$status"
