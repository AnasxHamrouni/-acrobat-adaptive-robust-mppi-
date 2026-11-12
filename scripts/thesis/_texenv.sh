# Sourced by build.sh and build_title.sh: put TeX Live on PATH and make font generation work anywhere.
# (Not executable on its own.)

# Locate TeX Live: PATH first, then TinyTeX, MacTeX, a plain TeX Live install.
if ! command -v latexmk >/dev/null 2>&1; then
  for d in "$HOME"/Library/TinyTeX/bin/* /Library/TeX/texbin /usr/local/texlive/*/bin/*; do
    if [ -x "$d/latexmk" ]; then PATH="$d:$PATH"; break; fi
  done
fi
if ! command -v latexmk >/dev/null 2>&1; then
  echo "error: latexmk not found. Install TinyTeX or MacTeX (see .claude/skills/thesis-latex-workflow/SKILL.md)." >&2
  exit 127
fi

# The T2A (Cyrillic) fonts of the university template need metric files that TeX generates on demand.
# If the default cache is not writable (sandbox, CI, read-only home), use a temporary directory.
fontdir="$(kpsewhich -var-value=VARTEXFONTS 2>/dev/null || true)"
if [ -n "$fontdir" ] && ! { mkdir -p "$fontdir" 2>/dev/null && [ -w "$fontdir" ]; }; then
  export VARTEXFONTS="${TMPDIR:-/tmp}/thesis-texfonts"
  mkdir -p "$VARTEXFONTS"
fi
