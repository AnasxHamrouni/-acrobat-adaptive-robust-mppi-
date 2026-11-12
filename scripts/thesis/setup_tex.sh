#!/usr/bin/env bash
# Install the LaTeX toolchain used by the thesis on macOS or Linux, without sudo and without touching PATH:
# TinyTeX (a small TeX Live) in ~/Library/TinyTeX (macOS) or ~/.TinyTeX (Linux), plus the packages the
# university template needs, plus the Cursor extensions for live preview and spell checking.
# Idempotent: an existing TinyTeX or any latexmk on PATH is kept (use --force to reinstall TinyTeX).
#
# Usage: scripts/thesis/setup_tex.sh [--force] [--no-extensions]
set -euo pipefail

force=0 extensions=1
for arg in "$@"; do
  case "$arg" in
    --force) force=1 ;;
    --no-extensions) extensions=0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

have_tex() { command -v latexmk >/dev/null 2>&1 || ls "$HOME"/Library/TinyTeX/bin/*/latexmk "$HOME"/.TinyTeX/bin/*/latexmk >/dev/null 2>&1; }

if [ "$force" -eq 0 ] && have_tex; then
  echo "TeX Live already available; skipping the TinyTeX download."
else
  [ "$force" -eq 1 ] && echo "warning: --force deletes the existing TinyTeX installation first."
  tmp="$(mktemp -d)"
  curl -fsSL --retry 5 https://yihui.org/tinytex/install-bin-unix.sh -o "$tmp/install-tinytex.sh"
  # The first argument is a directory for the downloaded archive; --no-path skips the sudo PATH step.
  sh "$tmp/install-tinytex.sh" "$tmp" --no-path
fi

# shellcheck source=_texenv.sh
source "$repo_root/scripts/thesis/_texenv.sh"

tlmgr update --self || true
# Names of TeX Live packages; "upgreek" lives in "was", and "lgrenc.def" in "greek-fontenc".
tlmgr install latexmk biber biblatex biblatex-ieee csquotes logreq pdfpages extsizes tempora vmargin \
  setspace paralist chngcntr was enumitem placeins blindtext zed-csp listings fancyhdr booktabs \
  multirow caption float amscls hyperref url babel-english babel-russian hyphen-english hyphen-russian \
  collection-langcyrillic greek-fontenc atbegshi picture colortbl floatrow pdflscape zref chktex etoolbox \
  xcolor microtype 2>&1 | tail -5 || true

# Anything the template still lacks is found from the compile log and installed.
python3 "$repo_root/scripts/thesis/tex_deps.py" || true

if [ "$extensions" -eq 1 ]; then
  cursor_bin="$(command -v cursor || echo /Applications/Cursor.app/Contents/Resources/app/bin/cursor)"
  if [ -x "$cursor_bin" ]; then
    for ext in james-yu.latex-workshop streetsidesoftware.code-spell-checker; do
      "$cursor_bin" --install-extension "$ext" || echo "could not install $ext; install it from the Extensions view"
    done
    echo "Reload the Cursor window (Developer: Reload Window) to activate the extensions."
  else
    echo "Cursor CLI not found; install the extensions james-yu.latex-workshop and streetsidesoftware.code-spell-checker manually."
  fi
fi

echo "Done. Test with: scripts/thesis/build.sh"
