<div align="center">

# AI Trace Cleaner

**Make AI-assisted text and documents read like a person wrote them.**

A Claude skill plus a zero-dependency Python tool that strips the fingerprints AI leaves behind:
invisible Unicode, ChatGPT citation junk, `utm_source=chatgpt.com` links, generator metadata
in Word/Excel/PowerPoint files, and the phrasing every reader now recognizes.

[![CI](https://github.com/M0r11111/ai-trace-cleaner/actions/workflows/ci.yml/badge.svg)](https://github.com/M0r11111/ai-trace-cleaner/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/M0r11111/ai-trace-cleaner?style=flat-square&color=D97757)](https://github.com/M0r11111/ai-trace-cleaner/releases/latest)
![Python](https://img.shields.io/badge/python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-0-success?style=flat-square)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

**English** · [Русский](README.ru.md)

</div>

---

## Before → after

<table>
<tr><th>What the model gave you</th><th>What you send</th></tr>
<tr><td>

```text
Certainly! Here's a polished version:

Dear Mr. Smith,

I hope this email finds you well.​ I wanted
to follow up on the Q3 report, which plays
a pivotal role in our planning process.
It's important to note that the data
highlights not only our growth, but also
the areas where we can unlock new potential.

Full analysis: https://example.com/q3
?utm_source=chatgpt.com【4†source】

Please don't hesitate to reach out.

Best regards,
[Your Name]
```

</td><td>

```text
Hi John,

Following up on the Q3 report: we need it
to finalize the budget by Friday. Revenue
grew 12%, but support costs grew faster,
and that's the part I'd like to discuss.

Full analysis: https://example.com/q3

Can we take 20 minutes on Thursday?

Anna
```

</td></tr>
</table>

The left side has a hidden zero-width space after "well.", a ChatGPT citation marker,
a tracking tag that tells the recipient where the link came from, a placeholder, and
a stack of stock phrases. The script catches the first three automatically; the skill tells
Claude how to rewrite the rest. Files: [`examples/`](examples).

## What it catches

| Removed automatically | Reported for you to decide | Rewritten by Claude (skill) |
|---|---|---|
| Zero-width, BOM, bidi and Unicode tag characters | Words mixing Cyrillic and Latin letters (`--fix-homoglyphs`) | Stock vocabulary: *delve, pivotal, tapestry*, «важно отметить» |
| Odd spaces (thin, hair, ideographic) | Author, company and description in file properties (`--strip-meta`) | Chatbot openers and closers, placeholders |
| ChatGPT artifacts: `oaicite`, `【4†source】`, `turn0search` | Generator signatures: PptxGenJS, python-docx, openpyxl, "Un-named" | Rule of three, "not just X, but Y", moral at the end |
| `utm_source=chatgpt.com / claude.ai / perplexity / copilot / gemini…` in text **and** in document hyperlinks | Em dash density, emoji, markdown, mixed quotes, uniform sentence length | Bold-everything, bullet-everything, emoji bullets |
| | About 50 stock phrase patterns in English and Russian | Fake sources and vague claims |

Genre-aware: an audit report's "Finding → Risk → Recommendation" structure or a GOST-formatted
thesis is the norm, not a trace, and the skill leaves it alone. See
[`references/genres.md`](ai-trace-cleaner/references/genres.md).

## Supported formats

| Format | What gets cleaned |
|---|---|
| **Word** `.docx .docm .dotx` | body, headers, footers, footnotes, comments, hyperlinks, properties |
| **Excel** `.xlsx .xlsm .xltx` | cell text, inline strings, comments, charts, hyperlinks, properties |
| **PowerPoint** `.pptx .pptm .potx` | slides, speaker notes, comments, charts, hyperlinks, properties |
| **OpenDocument** `.odt .ods .odp` | content, styles, metadata |
| **Any UTF-8 text** | `.txt .md .html .csv .json .srt`, source code, … |

Formatting is never touched: only text nodes are edited, and the zip structure is preserved.
Original files stay as they are unless you pass `--in-place`.

## Install

### As a Claude skill

**Claude.ai / Claude Desktop** — download `ai-trace-cleaner.skill` from
[Releases](https://github.com/M0r11111/ai-trace-cleaner/releases/latest) and upload it in
*Settings → Capabilities → Skills*.

**Claude Code**

```bash
git clone https://github.com/M0r11111/ai-trace-cleaner.git
cp -r ai-trace-cleaner/ai-trace-cleaner ~/.claude/skills/
```

Then just ask: *"clean the AI traces out of report.docx"* or *"make this email sound human"*.
The skill also kicks in when Claude itself prepares a document for you to send.

### As a command-line tool

```bash
pipx install git+https://github.com/M0r11111/ai-trace-cleaner.git
```

```bash
ai-trace-cleaner report.docx                      # → report_clean.docx
ai-trace-cleaner deck.pptx sheet.xlsx --strip-meta
ai-trace-cleaner docs/ --report-only              # whole folder, no writes
ai-trace-cleaner notes.md --in-place
ai-trace-cleaner src/ --check                     # exit 1 if traces found
pbpaste | ai-trace-cleaner --stdin                # or any pipe
ai-trace-cleaner report.docx --json               # machine-readable
```

Or without installing: `python ai-trace-cleaner/scripts/clean_text.py …`

### As a pre-commit hook

```yaml
repos:
  - repo: https://github.com/M0r11111/ai-trace-cleaner
    rev: v1.1.0
    hooks:
      - id: ai-trace-cleaner        # fixes files in place
      # - id: ai-trace-cleaner-check  # only reports
```

### As a GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: M0r11111/ai-trace-cleaner@v1.1.0
  with:
    path: docs README.md
```

Fails the build when invisible characters, ChatGPT artifacts or AI tracking tags
slip into your repository.

## Honest limits

- **Statistical watermarks** (SynthID and similar) live in word choice. Nobody can see them
  without the provider's key, and no tool can promise to remove them. If it matters,
  rewrite the key passages in your own words.
- Cleaning style does not replace a required AI-use disclosure at your school, client or publisher.
- Facts, numbers, names and terms are never changed, and nothing is invented to fill gaps.
- PDF and legacy `.doc/.xls/.ppt` are not edited. Save them as `.docx/.xlsx/.pptx` first.
- Script messages are in Russian; the stock-phrase lists cover English and Russian.

## Repository layout

```
ai-trace-cleaner/              ← the skill (copy this folder)
├── SKILL.md                   workflow
├── references/
│   ├── catalog.md             catalogue of AI writing traces
│   └── genres.md              rules per genre: email, report, slides, CV, code…
└── scripts/clean_text.py      the cleaner, standard library only
tests/                         unit tests, run on Linux, Windows, macOS
examples/                      before / after
action.yml                     GitHub Action
.pre-commit-hooks.yaml         pre-commit hooks
```

## Contributing

Found a new artifact a chatbot leaves behind? Open an issue with a sample (strip anything
private first) or send a PR with a regex and a test in `tests/test_clean_text.py`.

```bash
python -m unittest discover -s tests -v
```

## Credits

The trace catalogue builds on Wikipedia's
[Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
(WikiProject AI Cleanup).

## License

[MIT](LICENSE)
