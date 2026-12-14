#!/usr/bin/env python3
"""Ищет и убирает технические следы ИИ в тексте: невидимые символы,
нестандартные пробелы, смешение алфавитов в словах, артефакты чат-ботов
(oaicite, 【†】, turn0search), utm-метки ИИ-сервисов в ссылках,
шаблонные фразы чат-бота, метаданные .docx.

Использование:
  python clean_text.py файл.txt|.md|.docx [--fix-homoglyphs] [--strip-meta] [--report-only]
  python clean_text.py --stdin  < текст

Результат пишется рядом: <имя>_clean.<расш>. Исходник не меняется.
Отчёт печатается на русском.
"""
import argparse, re, sys, zipfile, shutil, os
from collections import Counter

# --- невидимые и управляющие символы (удаляются всегда) ---
INVISIBLE = {
    0x200B: "zero-width space", 0x200C: "zero-width non-joiner",
    0x200D: "zero-width joiner", 0x2060: "word joiner", 0xFEFF: "BOM / zero-width no-break",
    0x180E: "mongolian vowel separator", 0x00AD: "мягкий перенос",
    0x2061: "invisible function", 0x2062: "invisible times",
    0x2063: "invisible separator", 0x2064: "invisible plus",
    0x202A: "bidi LRE", 0x202B: "bidi RLE", 0x202C: "bidi PDF",
    0x202D: "bidi LRO", 0x202E: "bidi RLO", 0x2066: "bidi LRI",
    0x2067: "bidi RLI", 0x2068: "bidi FSI", 0x2069: "bidi PDI",
    0x200E: "LRM", 0x200F: "RLM",
}
INVISIBLE.update({c: "deprecated format char" for c in range(0x206A, 0x2070)})
TAG_RANGE = range(0xE0000, 0xE0080)          # «теговые» символы (скрытый текст)
VS_RANGE = range(0xFE00, 0xFE10)             # вариационные селекторы

# --- нестандартные пробелы (заменяются обычным) ---
ODD_SPACES = {c: "узкий/типографский пробел" for c in range(0x2000, 0x200B)}
ODD_SPACES.update({0x202F: "узкий неразрывный пробел", 0x205F: "мат. пробел",
                   0x3000: "идеографический пробел"})
# U+00A0 (неразрывный) — нормален в русской типографике, только считаем.

ARTIFACTS = [  # безопасно удалять: мусор интерфейсов чат-ботов
    (r":?contentReference\[oaicite:\d+\]\{index=\d+\}", "oaicite-ссылка ChatGPT"),
    (r"\[oaicite:\d+\]", "oaicite-ссылка ChatGPT"),
    (r"\[?oai_citation[^\]\s]*\]?(\([^)]*\))?", "oai_citation"),
    (r"【[^】]{0,40}†[^】]{0,40}】", "ссылка вида 【…†…】"),
    (r"?cite?turn\d+\w+\d+?", "citeturn-артефакт"),
    (r"\bturn\d+(search|news|view|fetch)\d+\b", "turnNsearchN-артефакт"),
    (r"||", "служебный символ разметки ссылок"),
]

AI_UTM = re.compile(
    r"([?&])utm_source=(chatgpt\.com|openai|chatgpt|claude(\.ai)?|perplexity(\.ai)?|"
    r"copilot|gemini|bard|anthropic)[^&#\s)\]\"']*&?", re.I)

PHRASES = [  # только отчёт: решает человек/модель при переписывании
    r"as an ai( language model)?", r"as of my (last )?(knowledge )?(update|cutoff)",
    r"i hope this (helps|email finds you)", r"don'?t hesitate to (reach out|contact)",
    r"feel free to", r"certainly!", r"great question", r"\bdelve\b", r"tapestry",
    r"stands as a testament", r"plays a (vital|pivotal|crucial|key) role",
    r"rich cultural heritage", r"enduring legacy", r"in the heart of", r"nestled",
    r"it'?s (important|worth) (to note|noting)", r"ever-evolving", r"navigat(e|ing) the",
    r"как языковая модель", r"надеюсь, это (поможет|было полезно)", r"отличный вопрос",
    r"важно отметить", r"стоит (отметить|подчеркнуть)", r"играет (ключевую|важную|важнейшую) роль",
    r"является неотъемлемой частью", r"в современном мире", r"давайте разберёмся",
    r"в заключение", r"подводя итог", r"открывает новые горизонты", r"богат\w+ наследи\w+",
    r"\[(ваше|вставьте|имя|дата|your name|insert|company)[^\]]*\]",
]
PHRASE_RE = re.compile("|".join(f"(?:{p})" for p in PHRASES), re.I)
WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]+")
CYR = re.compile(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]")
LAT = re.compile(r"[A-Za-z]")
LAT2CYR = str.maketrans("AaBCcEeHKMOoPpTXxy", "АаВСсЕеНКМОоРрТХху")
CYR2LAT = str.maketrans("АаВСсЕеНКМОоРрТХху", "AaBCcEeHKMOoPpTXxy")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def clean(text, fix_homoglyphs=False):
    rep = Counter()
    out = []
    prev = ""
    for ch in text:
        cp = ord(ch)
        if cp in INVISIBLE:
            rep[f"невидимый символ: {INVISIBLE[cp]} (U+{cp:04X})"] += 1; continue
        if cp in TAG_RANGE:
            rep["скрытые теговые символы (U+E00xx)"] += 1; continue
        if cp in VS_RANGE and not EMOJI.match(prev or " "):
            rep["вариационный селектор не после эмодзи"] += 1; continue
        if cp in ODD_SPACES:
            rep[f"нестандартный пробел: {ODD_SPACES[cp]}"] += 1; out.append(" "); prev = " "; continue
        if cp == 0x00A0:
            rep["неразрывный пробел (оставлен, норма для русского)"] += 1
        out.append(ch); prev = ch
    text = "".join(out)

    for pat, name in ARTIFACTS:
        text, n = re.subn(pat, "", text)
        if n:
            rep[f"артефакт чат-бота: {name}"] += n
            text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", text)
            text = re.sub(r" +(?=[.,;:!?])", "", text)

    def _utm(m):
        return m.group(1) if m.group(0).endswith("&") else ""
    text, n = AI_UTM.subn(_utm, text)
    if n: rep["utm-метка ИИ-сервиса в ссылке"] += n
    text = re.sub(r"\?(?=[)\]\s\"']|$)", "", text, flags=re.M) if n else text

    mixed = []
    def _fix(m):
        w = m.group(0)
        if CYR.search(w) and LAT.search(w):
            mixed.append(w)
            if fix_homoglyphs:
                cyr, lat = len(CYR.findall(w)), len(LAT.findall(w))
                return w.translate(LAT2CYR) if cyr >= lat else w.translate(CYR2LAT)
        return w
    text = WORD_RE.sub(_fix, text)
    if mixed:
        rep[f"слова со смесью кириллицы и латиницы{' (исправлено)' if fix_homoglyphs else ''}: "
            + ", ".join(sorted(set(mixed))[:15])] += len(mixed)
    return text, rep


def style_report(text):
    rep = []
    words = max(1, len(re.findall(r"\w+", text)))
    dashes = text.count("—")
    if dashes:
        rep.append(f"длинных тире: {dashes} (≈{dashes*1000/words:.0f} на 1000 слов; "
                   f">10 на 1000 — повод проверить)")
    curly = len(re.findall("[“”‘’]", text)); straight = text.count('"')
    if curly and straight:
        rep.append(f"смешаны кавычки: “фигурные” {curly} и \"прямые\" {straight}")
    bold = len(re.findall(r"\*\*[^*]+\*\*", text))
    if bold: rep.append(f"markdown-жирный **…**: {bold}")
    heads = len(re.findall(r"^#{1,6} ", text, re.M))
    if heads: rep.append(f"markdown-заголовки #: {heads}")
    em = len(EMOJI.findall(text))
    if em: rep.append(f"эмодзи: {em}")
    hits = Counter(m.group(0).lower() for m in PHRASE_RE.finditer(text))
    if hits:
        rep.append("шаблонные фразы ИИ: " + ", ".join(f"«{k}»×{v}" for k, v in hits.most_common(20)))
    return rep


DOCX_PARTS = re.compile(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$")


def process_docx(src, dst, fix_homoglyphs, strip_meta):
    total = Counter(); alltext = []
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if DOCX_PARTS.match(item.filename):
                xml = data.decode("utf-8")
                xml = re.sub(r"&#x([0-9A-Fa-f]+);", lambda m: chr(int(m.group(1), 16)), xml)
                def _txt(m):
                    t, r = clean(m.group(2), fix_homoglyphs); total.update(r); alltext.append(t)
                    return m.group(1) + t + m.group(3)
                xml = re.sub(r"(<w:t(?:\s[^>]*)?>)([^<]*)(</w:t>)", _txt, xml)
                data = xml.encode("utf-8")
            elif item.filename == "docProps/core.xml":
                xml = data.decode("utf-8")
                for tag in ("dc:creator", "cp:lastModifiedBy", "dc:description", "cp:keywords"):
                    m = re.search(rf"<{tag}>([^<]*)</{tag}>", xml)
                    if m and m.group(1):
                        total[f"метаданные {tag}: «{m.group(1)}»{' (очищено)' if strip_meta else ''}"] += 1
                        if strip_meta: xml = xml.replace(m.group(0), f"<{tag}></{tag}>")
                data = xml.encode("utf-8")
            elif item.filename == "docProps/app.xml":
                m = re.search(r"<Application>([^<]*)</Application>", data.decode("utf-8"))
                if m and not re.search(r"Microsoft|LibreOffice|WPS|Pages", m.group(1)):
                    total[f"программа-создатель файла: «{m.group(1)}» (не офисный редактор)"] += 1
            zout.writestr(item, data)
    return total, " ".join(alltext)


def main():
    for s in (sys.stdin, sys.stdout, sys.stderr):  # Windows-консоль по умолчанию не UTF-8
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--fix-homoglyphs", action="store_true")
    ap.add_argument("--strip-meta", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()

    if a.stdin or not a.path:
        text = sys.stdin.read(); res, rep = clean(text, a.fix_homoglyphs); dst = None; full = res
    elif a.path.lower().endswith(".docx"):
        base, ext = os.path.splitext(a.path); dst = f"{base}_clean{ext}"
        rep, full = process_docx(a.path, dst, a.fix_homoglyphs, a.strip_meta)
        if a.report_only: os.remove(dst); dst = None
    else:
        text = open(a.path, encoding="utf-8", errors="replace").read()
        res, rep = clean(text, a.fix_homoglyphs); full = res
        base, ext = os.path.splitext(a.path); dst = f"{base}_clean{ext}"
        if a.report_only: dst = None
        else: open(dst, "w", encoding="utf-8").write(res)

    print("=== Технические следы ===")
    print("\n".join(f"- {k}: {v}" for k, v in rep.items()) if rep else "- не найдено")
    print("=== Стиль (только отчёт, правится вручную) ===")
    sr = style_report(full)
    print("\n".join(f"- {s}" for s in sr) if sr else "- явных шаблонов не найдено")
    if dst: print(f"=== Сохранено: {dst}")
    elif a.stdin or not a.path: sys.stdout.write("=== Очищенный текст ===\n" + res)


if __name__ == "__main__":
    main()
