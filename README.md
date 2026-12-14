<div align="center">

# AI Trace Cleaner

**Скилл для Claude, который убирает из текста следы ИИ**

Шаблонные фразы, чат-ботовые привычки, ИИ-оформление, невидимые символы и мусор от интерфейсов —
чтобы письмо, отчёт, пост или код читались так, будто их написал человек.

![Claude Skill](https://img.shields.io/badge/Claude-Skill-D97757?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat-square&logo=python&logoColor=white)
![Languages](https://img.shields.io/badge/текст-RU%20%7C%20EN%20%7C%20KZ-4c9a2a?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)

</div>

---

## Что делает

Скилл работает в два прохода.

**1. Технический (скрипт `clean_text.py`, без зависимостей)**

| Убирает сам | Только сообщает |
|---|---|
| Невидимые символы: zero-width, BOM, bidi, теговые U+E00xx | Слова со смесью кириллицы и латиницы (`--fix-homoglyphs` исправит) |
| Нестандартные пробелы (тонкие, узкие, идеографические) | Метаданные `.docx`: автор, описание, программа-создатель (`--strip-meta` очистит) |
| Артефакты ChatGPT: `oaicite`, `【…†…】`, `turn0search` | Частоту длинных тире, markdown, эмодзи, смешанные кавычки |
| `utm_source=chatgpt.com`, `claude.ai`, `perplexity` и др. в ссылках | Шаблонные фразы на русском и английском |

Работает с `.txt`, `.md`, `.docx` и стандартным вводом. Исходный файл не меняется — результат пишется в `<имя>_clean.<расш>`.

**2. Стилистический (делает Claude по каталогу признаков в [`SKILL.md`](ai-trace-cleaner/SKILL.md))**

- **A. Лексика-штампы** — *delve, tapestry, pivotal*, «важно отметить», «играет ключевую роль»
- **B. Конструкции** — правило трёх, «это не просто X, а Y», мораль в конце абзаца
- **C. Оформление** — жирный через фразу, списки вместо абзацев, эмодзи в деловом тексте
- **D. Поведение чат-бота** — «Конечно!», «Надеюсь, это поможет», плейсхолдеры `[Ваше имя]`
- **F. Содержание** — выдуманные источники, вода вместо фактов
- **G. Код и коммиты** — комментарии-пересказы, `✨ feat: Enhance robust…`

Основа — гайд Википедии *Signs of AI writing* (WikiProject AI Cleanup).

## Установка

**Claude.ai / Claude Desktop** — скачайте `ai-trace-cleaner.skill` из [Releases](../../releases/latest) и загрузите в *Settings → Capabilities → Skills*.

**Claude Code** — скопируйте папку в каталог скиллов:

```bash
git clone https://github.com/M0r11111/ai-trace-cleaner.git
cp -r ai-trace-cleaner/ai-trace-cleaner ~/.claude/skills/
```

## Использование

Просто попросите Claude:

> Убери следы ИИ из этого письма
>
> Почисти отчёт `report.docx`, чтобы звучал по-человечески

Или запустите скрипт отдельно:

```bash
python ai-trace-cleaner/scripts/clean_text.py письмо.docx --fix-homoglyphs --strip-meta
python ai-trace-cleaner/scripts/clean_text.py заметка.md --report-only
echo "текст" | python ai-trace-cleaner/scripts/clean_text.py --stdin
```

<details>
<summary>Пример вывода</summary>

```
=== Технические следы ===
- невидимый символ: zero-width space (U+200B): 1
- utm-метка ИИ-сервиса в ссылке: 1
=== Стиль (только отчёт, правится вручную) ===
- шаблонные фразы ИИ: «важно отметить»×1
=== Очищенный текст ===
Конечно! Важно отметить, что тест работает. Ссылка https://x.com/a
```

</details>

## Честные границы

- **Статистические водяные знаки** (SynthID и подобные) зашиты в выбор слов. Их не видно без ключа провайдера, и скилл не обещает их убрать. Надёжнее всего переформулировать ключевые места своими словами.
- Если вуз, заказчик или издание требуют указывать использование ИИ, чистка стиля это требование не отменяет.
- Факты, цифры, имена и термины не меняются. Ничего не выдумывается взамен убранного.

## Структура

```
ai-trace-cleaner/
├── SKILL.md              # инструкции и каталог признаков
└── scripts/
    └── clean_text.py     # технический проход, только стандартная библиотека
```

## Лицензия

[MIT](LICENSE)
