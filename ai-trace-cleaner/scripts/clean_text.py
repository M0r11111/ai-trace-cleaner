#!/usr/bin/env python3
"""Ищет и убирает технические следы ИИ в текстах и документах.

Убирает: невидимые символы (zero-width, BOM, bidi, теговые), нестандартные
пробелы, артефакты чат-ботов (oaicite, 【…†…】, turn0search), utm-метки
ИИ-сервисов в ссылках (в тексте и в гиперссылках документов).
Сообщает: смесь кириллицы и латиницы в словах, метаданные файла,
программу-создателя, шаблонные фразы, частоту тире, ровный ритм предложений.

Форматы: .docx .xlsx .pptx (и macro/template-варианты), .odt .ods .odp,
любой текстовый файл (.txt .md .html .csv .json .srt, код и т. д.), stdin.

Примеры:
  python clean_text.py отчёт.docx
  python clean_text.py презентация.pptx таблица.xlsx --strip-meta
  python clean_text.py папка/ --report-only
  python clean_text.py README.md --in-place
  python clean_text.py src/ --check            # для CI: код 1, если есть следы
  echo "текст" | python clean_text.py --stdin

Без --in-place результат пишется рядом: <имя>_clean.<расш>. Исходник не меняется.
Зависимостей нет, нужен только Python 3.9+.
"""
import argparse
import html
import json
import os
import re
import statistics
import sys
import zipfile
from collections import Counter

__version__ = "1.1.0"

# ---------------------------------------------------------------- символы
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
INVISIBLE.update({c: "устаревший служебный символ" for c in range(0x206A, 0x2070)})
TAG_RANGE = range(0xE0000, 0xE0080)   # «теговые» символы: невидимый скрытый текст
VS_RANGE = range(0xFE00, 0xFE10)      # вариационные селекторы

ODD_SPACES = {c: "узкий/типографский пробел" for c in range(0x2000, 0x200B)}
ODD_SPACES.update({0x202F: "узкий неразрывный пробел", 0x205F: "математический пробел",
                   0x3000: "идеографический пробел"})
# U+00A0 (неразрывный) — норма русской типографики: не трогаем, только считаем.


def _is_bad(cp):
    return cp in INVISIBLE or cp in ODD_SPACES or cp in TAG_RANGE or cp in VS_RANGE


ARTIFACTS = [  # мусор интерфейсов чат-ботов, удалять безопасно
    (r":?contentReference\[oaicite:\d+\]\{index=\d+\}", "oaicite-ссылка ChatGPT"),
    (r"\[oaicite:\d+\]", "oaicite-ссылка ChatGPT"),
    (r"\[?oai_citation[^\]\s]*\]?(\([^)]*\))?", "oai_citation"),
    (r"【[^】]{0,40}†[^】]{0,40}】", "ссылка вида 【…†…】"),
    (r"?cite?turn\d+\w+\d+?", "citeturn-артефакт"),
    (r"\bturn\d+(search|news|view|fetch|image)\d+\b", "turnNsearchN-артефакт"),
    (r"||", "служебный символ разметки ссылок"),
]
ARTIFACTS = [(re.compile(p), n) for p, n in ARTIFACTS]

AI_UTM = re.compile(
    r"(?P<lead>&amp;|[?&])utm_source=(?:chatgpt\.com|openai(?:\.com)?|chatgpt|claude(?:\.ai)?|"
    r"perplexity(?:\.ai)?|copilot(?:\.microsoft\.com)?|gemini(?:\.google\.com)?|bard|anthropic|"
    r"deepseek(?:\.com)?|grok|you\.com|phind)[^&#\s)\]\"'<]*(?P<tail>&amp;|&)?", re.I)

PHRASES = [  # только отчёт: переписывает человек или модель
    # EN
    r"as an ai( language model)?", r"as of my (last )?(knowledge )?(update|cutoff)",
    r"i hope this (helps|email finds you( well)?)", r"don'?t hesitate to (reach out|contact)",
    r"feel free to", r"certainly!", r"great question", r"\bdelve[sd]?\b", r"\btapestry\b",
    r"(stands|serves) as a testament", r"plays? an? (vital|pivotal|crucial|key|significant) role",
    r"rich cultural heritage", r"enduring legacy", r"in the heart of", r"\bnestled\b",
    r"it'?s (important|worth|crucial) (to note|noting|to remember)", r"ever-(evolving|changing)",
    r"navigat(e|ing) the (complex|ever)", r"in today'?s (fast-paced|digital|modern) world",
    r"\bunlock(ing)? the (power|potential)", r"\bgame[- ]changer\b", r"\bseamless(ly)?\b",
    r"\bin conclusion\b", r"\bin summary\b", r"\bembark(ing)? on\b", r"\bharness(ing)? the power\b",
    r"\bnot (just|only|merely) [^.]{1,40}, but\b", r"\blet'?s dive in\b",
    # RU
    r"как языковая модель", r"надеюсь, (это|информация) (поможет|было полезно|была полезна)",
    r"отличный вопрос", r"важно (отметить|подчеркнуть|понимать)", r"стоит (отметить|подчеркнуть)",
    r"игра(ет|ют) (ключевую|важную|важнейшую|значительную) роль",
    r"является неотъемлемой частью", r"в современном мире", r"в эпоху (цифровизации|цифровых)",
    r"давайте (разберёмся|разберемся|рассмотрим|погрузимся)", r"в заключение",
    r"подводя итог", r"открывает новые (горизонты|возможности)", r"богат\w+ наследи\w+",
    r"широкий спектр", r"комплексный подход", r"на сегодняшний день",
    r"это не просто [^.]{1,40}, (а|это)", r"если (у вас|возникнут|остались) [^.]{0,30}вопрос",
    r"не стесняйтесь (обращаться|писать)",
    # плейсхолдеры
    r"\[(ваше|вашего|вставьте|имя|дата|название|your name|insert|company|date|name)[^\]]*\]",
]
PHRASE_RE = re.compile("|".join(f"(?:{p})" for p in PHRASES), re.I)
TRANSITIONS = re.compile(
    r"^(additionally|furthermore|moreover|however|overall|ultimately|importantly|"
    r"кроме того|более того|помимо этого|таким образом|в целом|однако|важно)\b[,\s]", re.I)

WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]+")
CYR = re.compile(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]")
LAT = re.compile(r"[A-Za-z]")
LAT2CYR = str.maketrans("AaBCcEeHKMOoPpTXxy", "АаВСсЕеНКМОоРрТХху")
CYR2LAT = str.maketrans("АаВСсЕеНКМОоРрТХху", "AaBCcEeHKMOoPpTXxy")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


# ---------------------------------------------------------------- отчёт
class Report:
    """fixed — что исправлено; found — что найдено, но оставлено; info — справка."""

    def __init__(self):
        self.fixed, self.found, self.info = Counter(), Counter(), Counter()

    def update(self, other):
        self.fixed.update(other.fixed); self.found.update(other.found); self.info.update(other.info)

    @property
    def dirty(self):
        return bool(self.fixed or self.found)


# ---------------------------------------------------------------- чистка строки
def clean(text, fix_homoglyphs=False, rep=None):
    rep = rep if rep is not None else Report()
    out, prev = [], ""
    for ch in text:
        cp = ord(ch)
        if cp in INVISIBLE:
            rep.fixed[f"невидимый символ: {INVISIBLE[cp]} (U+{cp:04X})"] += 1; continue
        if cp in TAG_RANGE:
            rep.fixed["скрытые теговые символы (U+E00xx)"] += 1; continue
        if cp in VS_RANGE and not EMOJI.match(prev or " "):
            rep.fixed["вариационный селектор не после эмодзи"] += 1; continue
        if cp in ODD_SPACES:
            rep.fixed[f"нестандартный пробел: {ODD_SPACES[cp]}"] += 1
            out.append(" "); prev = " "; continue
        if cp == 0x00A0:
            rep.info["неразрывный пробел (оставлен, норма для русского)"] += 1
        out.append(ch); prev = ch
    text = "".join(out)

    for pat, name in ARTIFACTS:
        text, n = pat.subn("", text)
        if n:
            rep.fixed[f"артефакт чат-бота: {name}"] += n
            text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", text)
            text = re.sub(r" +(?=[.,;:!?])", "", text)

    text = strip_utm(text, rep)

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
        bucket = rep.fixed if fix_homoglyphs else rep.found
        for w in mixed:
            bucket[f"смесь кириллицы и латиницы в слове «{w}»"
                   + (" (исправлено)" if fix_homoglyphs else " (--fix-homoglyphs исправит)")] += 1
    return text, rep


def strip_utm(text, rep):
    # «?utm=…&b=1» → «?b=1»; «?utm=…» → «»; «&utm=…» → «»
    text, n = AI_UTM.subn(lambda m: m.group("lead") if m.group("tail") else "", text)
    if n:
        rep.fixed["utm-метка ИИ-сервиса в ссылке"] += n
    return text


# ---------------------------------------------------------------- стиль
def style_report(text):
    rep = []
    words = max(1, len(re.findall(r"\w+", text)))
    dashes = text.count("—")
    if dashes:
        per = dashes * 1000 / words
        rep.append(f"длинных тире: {dashes} (≈{per:.0f} на 1000 слов"
                   + ("; многовато, проверьте)" if per > 10 else ")"))
    curly, straight = len(re.findall("[“”]", text)), text.count('"')
    if curly and straight:
        rep.append(f"смешаны кавычки: “фигурные” {curly} и \"прямые\" {straight}")
    bold = len(re.findall(r"\*\*[^*\n]+\*\*", text))
    if bold:
        rep.append(f"markdown-жирный **…**: {bold}")
    labels = len(re.findall(r"^\s*[-*•]\s+\*\*[^*]+:\*\*", text, re.M))
    if labels >= 3:
        rep.append(f"пункты вида «**Название:** описание» подряд: {labels}")
    heads = len(re.findall(r"^#{1,6} ", text, re.M))
    if heads:
        rep.append(f"markdown-заголовки #: {heads}")
    em = len(EMOJI.findall(text))
    if em:
        rep.append(f"эмодзи: {em}")
    sents = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)) if len(s.split()) >= 3]
    if len(sents) >= 8:
        lens = [len(s.split()) for s in sents]
        cv = statistics.pstdev(lens) / max(1, statistics.mean(lens))
        if cv < 0.35:
            rep.append(f"предложения почти одной длины (разброс {cv:.2f}; у людей обычно > 0.45): "
                       "чередуйте короткие и длинные")
    trans = sum(1 for p in re.split(r"\n\s*\n|(?<=[.!?])\s+", text) if TRANSITIONS.match(p.strip()))
    if trans >= 3:
        rep.append(f"абзацы/предложения начинаются с «кроме того / furthermore / таким образом»: {trans}")
    hits = Counter(m.group(0).lower() for m in PHRASE_RE.finditer(text))
    if hits:
        rep.append("шаблонные фразы ИИ: " + ", ".join(f"«{k}»×{v}" for k, v in hits.most_common(25)))
    return rep


# ---------------------------------------------------------------- офисные файлы
OOXML = {".docx", ".docm", ".dotx", ".dotm", ".xlsx", ".xlsm", ".xltx", ".xltm",
         ".pptx", ".pptm", ".potx", ".potm", ".ppsx"}
ODF = {".odt", ".ods", ".odp", ".ott", ".ots", ".otp"}
SKIP_PARTS = re.compile(r"(theme\d*|fontTable|webSettings|settings|presProps|viewProps|"
                        r"tableStyles|calcChain|printerSettings\w*)\.xml$", re.I)
CONTENT_PART = re.compile(r"^((word|xl|ppt)/.+\.xml|content\.xml|styles\.xml)$")
PARA_END = re.compile(r"</(w:p|a:p|text:p|text:h|si|c|w:tc)>|<(w:br|a:br|text:line-break)\s*/>")
ENTITY_BAD = re.compile(r"&#(x[0-9A-Fa-f]+|\d+);")
TEXT_NODE = re.compile(r">([^<]+)<")
OFFICE_APPS = re.compile(r"Microsoft|LibreOffice|OpenOffice|WPS|Kingsoft|Pages|Keynote|Numbers|"
                         r"Google|MyOffice|МойОфис|Р7|R7|OnlyOffice|ONLYOFFICE|Collabora|Calligra", re.I)
# подписи библиотек и сервисов, которыми ИИ-агенты собирают файлы
GENERATOR_MARK = re.compile(
    r"PptxGenJS|python-docx|python-pptx|openpyxl|XlsxWriter|docx4j|Aspose|SheetJS|exceljs|"
    r"officegen|html-docx|pandoc|Un-named|ChatGPT|OpenAI|Claude|Anthropic|Gemini|Copilot|"
    r"Perplexity|DeepSeek|Generated by", re.I)
PERSONAL_META = {  # тег -> очищать ли при --strip-meta
    "dc:creator": True, "cp:lastModifiedBy": True, "dc:description": True, "cp:keywords": True,
    "dc:subject": False, "dc:title": False, "Company": True, "Manager": True,
    "meta:initial-creator": True, "meta:keyword": True,
}


def _decode_bad_entities(xml):
    def _d(m):
        v = m.group(1)
        cp = int(v[1:], 16) if v[0] in "xX" else int(v)
        return chr(cp) if _is_bad(cp) else m.group(0)
    return ENTITY_BAD.sub(_d, xml)


def _plain(xml):
    return html.unescape(re.sub(r"<[^>]+>", "", PARA_END.sub("\n", xml)))


def process_office(src, dst, fix_homoglyphs, strip_meta):
    rep, texts = Report(), []
    zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) if dst else None
    with zipfile.ZipFile(src) as zin:
        for item in zin.infolist():
            data = zin.read(item.filename)
            name = item.filename
            if CONTENT_PART.match(name) and not SKIP_PARTS.search(name):
                xml = _decode_bad_entities(data.decode("utf-8"))
                xml = TEXT_NODE.sub(lambda m: ">" + clean(m.group(1), fix_homoglyphs, rep)[0] + "<", xml)
                if not name.startswith("xl/worksheets/") or "<is>" in xml:
                    texts.append(_plain(xml))
                data = xml.encode("utf-8")
            elif name.endswith(".rels"):  # адреса гиперссылок
                data = strip_utm(data.decode("utf-8"), rep).encode("utf-8")
            elif name in ("docProps/core.xml", "docProps/app.xml", "meta.xml"):
                xml = data.decode("utf-8")
                for tag, personal in PERSONAL_META.items():
                    m = re.search(rf"<{tag}(\s[^>]*)?>([^<]+)</{tag}>", xml)
                    if m:
                        gen_mark = bool(GENERATOR_MARK.search(m.group(2)))
                        will = strip_meta and (personal or gen_mark)
                        label = (f"след генератора в метаданных {tag}: «{m.group(2)}»" if gen_mark
                                 else f"метаданные {tag}: «{m.group(2)}»")
                        bucket = rep.fixed if will else (rep.found if gen_mark else rep.info)
                        bucket[label + (" (очищено)" if will else
                                        " (--strip-meta очистит)" if gen_mark else "")] += 1
                        if will:
                            xml = xml.replace(m.group(0), f"<{tag}{m.group(1) or ''}></{tag}>")
                gen = re.search(r"<(Application|meta:generator)>([^<]+)</", xml)
                if gen and (GENERATOR_MARK.search(gen.group(2)) or not OFFICE_APPS.search(gen.group(2))):
                    rep.found[f"файл создан не офисным редактором: «{gen.group(2)}»"] += 1
                data = xml.encode("utf-8")
            elif name == "docProps/custom.xml":
                props = re.findall(r'name="([^"]+)"', data.decode("utf-8", "replace"))
                if props:
                    rep.info["пользовательские свойства файла: " + ", ".join(props[:10])] += 1
            if zout:
                zout.writestr(item, data)
    if zout:
        zout.close()
    return rep, "\n".join(texts)


# ---------------------------------------------------------------- файлы
TEXT_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".idea"}
BINARY_EXT = {".pdf", ".doc", ".xls", ".ppt", ".rtf", ".png", ".jpg", ".jpeg", ".gif", ".zip",
              ".exe", ".dll", ".skill", ".pyc"}


def out_path(path):
    base, ext = os.path.splitext(path)
    return f"{base}_clean{ext}"


def process_file(path, a):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".pdf", ".doc", ".xls", ".ppt", ".rtf"):
        return None, None, f"формат {ext} не поддерживается: сохраните как .docx/.xlsx/.pptx"
    write = not (a.report_only or a.check)
    if ext in OOXML or ext in ODF:
        tmp = (path + ".tmp~") if a.in_place else out_path(path)
        rep, full = process_office(path, tmp if write else None, a.fix_homoglyphs, a.strip_meta)
        if write:
            if a.in_place:
                if rep.fixed:
                    os.replace(tmp, path)
                else:
                    os.remove(tmp)
                return rep, full, path if rep.fixed else None
            return rep, full, tmp
        return rep, full, None
    try:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
    except UnicodeDecodeError:
        return None, None, "не текст в UTF-8, пропущен"
    res, rep = clean(text, a.fix_homoglyphs)
    if write and (res != text or not a.in_place):
        dst = path if a.in_place else out_path(path)
        with open(dst, "w", encoding="utf-8", newline="") as f:
            f.write(res)
        return rep, res, dst
    return rep, res, None


def iter_paths(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in TEXT_SKIP_DIRS]
                for f in sorted(files):
                    ext = os.path.splitext(f)[1].lower()
                    if ext in BINARY_EXT or "_clean." in f or f.endswith(".tmp~"):
                        continue
                    yield os.path.join(root, f)
        else:
            yield p


def print_report(label, rep, style, dst, err, dry=False):
    print(f"\n### {label}")
    if err:
        print(f"- {err}"); return
    if rep.fixed:
        print("Можно убрать автоматически:" if dry else "Исправлено:")
        print("\n".join(f"- {k}: {v}" for k, v in rep.fixed.items()))
    if rep.found:
        print("Найдено (нужно решить вручную):")
        print("\n".join(f"- {k}" + (f": {v}" if v > 1 else "") for k, v in rep.found.items()))
    if rep.info:
        print("Для сведения:")
        print("\n".join(f"- {k}" + (f": {v}" if v > 1 else "") for k, v in rep.info.items()))
    if not (rep.fixed or rep.found):
        print("Технических следов нет.")
    if style:
        print("Стиль (правится вручную):")
        print("\n".join(f"- {s}" for s in style))
    if dst:
        print(f"Сохранено: {dst}")


def main(argv=None):
    for s in (sys.stdin, sys.stdout, sys.stderr):  # консоль Windows по умолчанию не UTF-8
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Убирает технические следы ИИ из текстов и документов.")
    ap.add_argument("paths", nargs="*", help="файлы или папки")
    ap.add_argument("--stdin", action="store_true", help="читать текст из stdin, чистый — в stdout")
    ap.add_argument("--fix-homoglyphs", action="store_true", help="исправить слова из смеси алфавитов")
    ap.add_argument("--strip-meta", action="store_true", help="очистить автора/компанию/описание в файле")
    ap.add_argument("--report-only", action="store_true", help="только отчёт, файлы не писать")
    ap.add_argument("--in-place", action="store_true", help="перезаписать исходные файлы")
    ap.add_argument("--check", action="store_true", help="только проверка; код выхода 1, если есть следы")
    ap.add_argument("--json", action="store_true", help="отчёт в JSON")
    ap.add_argument("--no-style", action="store_true", help="без стилистического отчёта")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)

    results = []
    if a.stdin or not a.paths:
        text = sys.stdin.read()
        res, rep = clean(text, a.fix_homoglyphs)
        style = [] if a.no_style else style_report(res)
        if a.json:
            print(json.dumps({"fixed": rep.fixed, "found": rep.found, "info": rep.info,
                              "style": style, "text": res}, ensure_ascii=False, indent=2))
        else:
            print_report("stdin", rep, style, None, None, dry=a.check)
            sys.stdout.write("\n=== Очищенный текст ===\n" + res)
        return 1 if (a.check and rep.dirty) else 0

    dirty = False
    for path in iter_paths(a.paths):
        rep, full, dst = process_file(path, a)
        if rep is None:
            err = dst
            results.append({"file": path, "error": err})
            if not a.json:
                print_report(path, Report(), [], None, err)
            continue
        if a.check and not rep.dirty and not a.json:
            continue  # в режиме проверки молчим о чистых файлах
        dirty |= rep.dirty if a.check else bool(a.in_place and rep.fixed)
        style = [] if (a.no_style or a.check) else style_report(full)
        results.append({"file": path, "fixed": rep.fixed, "found": rep.found, "info": rep.info,
                        "style": style, "saved": dst})
        if not a.json:
            print_report(path, rep, style, dst, None, dry=a.report_only or a.check)
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    elif a.check and not dirty:
        print("Технических следов ИИ не найдено.")
    return 1 if dirty else 0


if __name__ == "__main__":
    sys.exit(main())
