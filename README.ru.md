<div align="center">

# AI Trace Cleaner

**Чтобы текст и документы, сделанные с ИИ, выглядели как сделанные человеком.**

Скилл для Claude и инструмент на Python без зависимостей. Убирает то, что ИИ оставляет после себя:
невидимые символы, мусор от ссылок ChatGPT, `utm_source=chatgpt.com`, подписи генераторов
в свойствах Word/Excel/PowerPoint и обороты, которые все уже узнают с первого абзаца.

[![CI](https://github.com/M0r11111/ai-trace-cleaner/actions/workflows/ci.yml/badge.svg)](https://github.com/M0r11111/ai-trace-cleaner/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/M0r11111/ai-trace-cleaner?style=flat-square&color=D97757)](https://github.com/M0r11111/ai-trace-cleaner/releases/latest)
![Python](https://img.shields.io/badge/python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/зависимостей-0-success?style=flat-square)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

[English](README.md) · **Русский**

</div>

---

## До → после

<table>
<tr><th>Что выдала модель</th><th>Что уходит адресату</th></tr>
<tr><td>

```text
Конечно! Вот улучшенная версия письма:

Уважаемый Иван Петрович!

Надеюсь, у вас всё хорошо. Важно
отметить, что отчёт за третий квартал
играет ключевую роль в планировании.
Это не просто цифры, а основа для
стратегических решений.

Подробнее: https://example.kz/q3
?utm_source=chatgpt.com

Если возникнут вопросы — не стесняйтесь
обращаться!

С уважением,
[Ваше имя]
```

</td><td>

```text
Иван Петрович, добрый день.

Нужен ваш отчёт за третий квартал до
пятницы: по нему закрываем бюджет.
Выручка выросла на 12%, но расходы на
поддержку — быстрее, это хочу обсудить.

Подробнее: https://example.kz/q3

Удобно созвониться в четверг на 20 минут?

Анна
```

</td></tr>
</table>

## Что ловит

| Убирает сам | Сообщает, решаете вы | Переписывает Claude (скилл) |
|---|---|---|
| Невидимые символы: zero-width, BOM, bidi, теговые | Слова из смеси кириллицы и латиницы (`--fix-homoglyphs`) | Штампы: «важно отметить», «играет ключевую роль», *delve* |
| Нестандартные пробелы | Автор, компания, описание в свойствах файла (`--strip-meta`) | «Конечно!», «Надеюсь, это поможет», `[Ваше имя]` |
| Артефакты ChatGPT: `oaicite`, `【4†source】`, `turn0search` | Подписи генераторов: PptxGenJS, python-docx, openpyxl, «Un-named» | Правило трёх, «это не просто X, а Y», мораль в конце |
| `utm_source=chatgpt.com / claude.ai / perplexity / copilot…` в тексте **и** в гиперссылках документа | Частота тире, эмодзи, markdown, смешанные кавычки, одинаковая длина предложений | Жирный через фразу, списки вместо абзацев |
| | Около 50 шаблонов фраз на русском и английском | Выдуманные источники и вода |

Учитывает жанр: структура «Наблюдение → Риск → Рекомендация» в аудиторском отчёте или
оформление курсовой по ГОСТ — это норма, а не след ИИ, и скилл их не трогает.
Правила по жанрам: [`references/genres.md`](ai-trace-cleaner/references/genres.md).

## Форматы

| Формат | Что чистится |
|---|---|
| **Word** `.docx .docm .dotx` | текст, колонтитулы, сноски, комментарии, гиперссылки, свойства |
| **Excel** `.xlsx .xlsm .xltx` | текст ячеек, комментарии, диаграммы, гиперссылки, свойства |
| **PowerPoint** `.pptx .pptm .potx` | слайды, заметки докладчика, комментарии, диаграммы, гиперссылки, свойства |
| **OpenDocument** `.odt .ods .odp` | содержимое, стили, метаданные |
| **Любой текст в UTF-8** | `.txt .md .html .csv .json .srt`, код… |

Оформление не меняется: правится только текст внутри файла. Исходник остаётся как был,
если не указать `--in-place`.

## Установка

### Как скилл Claude

**Claude.ai / Claude Desktop** — скачайте `ai-trace-cleaner.skill` из
[Releases](https://github.com/M0r11111/ai-trace-cleaner/releases/latest) и загрузите в
*Settings → Capabilities → Skills*.

**Claude Code**

```bash
git clone https://github.com/M0r11111/ai-trace-cleaner.git
cp -r ai-trace-cleaner/ai-trace-cleaner ~/.claude/skills/
```

Дальше просто попросите: *«убери следы ИИ из отчёта.docx»* или *«сделай письмо человеческим»*.
Скилл срабатывает и тогда, когда Claude сам готовит для вас документ.

### Как консольная утилита

```bash
pipx install git+https://github.com/M0r11111/ai-trace-cleaner.git
```

```bash
ai-trace-cleaner отчёт.docx                       # → отчёт_clean.docx
ai-trace-cleaner слайды.pptx таблица.xlsx --strip-meta
ai-trace-cleaner документы/ --report-only         # вся папка, без записи
ai-trace-cleaner заметка.md --in-place
ai-trace-cleaner src/ --check                     # код 1, если есть следы
ai-trace-cleaner отчёт.docx --json
```

Без установки: `python ai-trace-cleaner/scripts/clean_text.py …`

### pre-commit и GitHub Action

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/M0r11111/ai-trace-cleaner
    rev: v1.1.0
    hooks:
      - id: ai-trace-cleaner
```

```yaml
# .github/workflows/…
- uses: M0r11111/ai-trace-cleaner@v1.1.0
  with:
    path: docs README.md
```

## Честные границы

- **Статистические водяные знаки** (SynthID и подобные) зашиты в выбор слов. Без ключа
  провайдера их никто не видит, и ни один инструмент не обещает их убрать честно.
  Если это важно — перескажите ключевые места своими словами.
- Если вуз, заказчик или издание требуют указать использование ИИ, чистка это не отменяет.
- Факты, цифры, имена и термины не меняются, ничего не выдумывается.
- PDF и старые `.doc/.xls/.ppt` не правятся: сохраните их в `.docx/.xlsx/.pptx`.

## Как помочь

Нашли новый мусор, который оставляет чат-бот? Откройте issue с примером (без личных данных)
или пришлите PR с регуляркой и тестом в `tests/test_clean_text.py`.

## Лицензия

[MIT](LICENSE)
