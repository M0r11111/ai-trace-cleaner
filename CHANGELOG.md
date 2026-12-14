# Changelog

## 1.1.0 — 2026-12-14
- Excel (.xlsx), PowerPoint (.pptx), OpenDocument (.odt/.ods/.odp) and template/macro variants.
- Hyperlink addresses in documents are cleaned of AI utm tags.
- Detects generator signatures in file properties (PptxGenJS, python-docx, openpyxl, "Un-named"…); `--strip-meta` removes them.
- Folders, several files at once, `--in-place`, `--check` (exit code for CI), `--json`.
- Style report: uniform sentence length, repeated transition openers, more stock phrases.
- Fix: question marks no longer disappear from text that contains an AI utm link.
- Fix: UTF-8 input/output on Windows consoles.
- Skill split into workflow + `references/catalog.md` + `references/genres.md`; new "prevention" mode for documents Claude writes itself.
- pip/pipx install, pre-commit hooks, GitHub Action, tests on Linux/Windows/macOS.

## 1.0.0 — 2026-12-14
- First release: .docx, text files, stdin.
