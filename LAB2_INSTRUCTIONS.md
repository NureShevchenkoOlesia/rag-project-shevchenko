# Лабораторна № 2 — AstroRAG
Розпакувати архів у корінь репозиторію rag-project-shevchenko, не створюючи вкладеного проєкту. Код використовує лише стандартну бібліотеку Python 3.11+.

    source .venv/bin/activate
    python -m unittest discover -s tests -v
    python -m src.ingestion.pipeline

Створюються data/raw/pairs.jsonl і кеш API (ігноруються Git), data/processed/documents.jsonl, chunks.jsonl, LICENSE.md; reports/lab-2/statistics.json, data-card.md, review_sample.txt та review_sample.jsonl.

API запити проводяться послідовно з кешуванням, повагою до backoff і повторними спробами для тимчасових мережевих помилок. При перериванні повторіть ту саму команду: кешовані сторінки не завантажуватимуться повторно. Якщо API повертає помилку, збережіть її текст. Якщо очищених пар менше 500, пайплайн зупиниться. Не додавайте синтетичні дані.

Звірити розмір та результати:

    wc -l data/processed/documents.jsonl data/processed/chunks.jsonl
    cat reports/lab-2/statistics.json
    open -a TextEdit reports/lab-2/review_sample.txt

Ручна перевірка: прочитайте 10 відібраних документів і перевірте відсутність HTML, читабельність, наявність питання та відповіді, відповідність тематиці, можливі втрати формул/зображень. Зафіксуйте реальні спостереження у звіті. Передайте статистику і вибірку для підготовки звіту.

    zip -j ~/Downloads/astro-lab2-results.zip reports/lab-2/statistics.json reports/lab-2/data-card.md reports/lab-2/review_sample.txt reports/lab-2/review_sample.jsonl

Не створюйте тег lab-2 до завершення фактичного завантаження, ручної перевірки і звіту. Модульні тести та інтеграційний smoke test виконано на синтетичних даних; живі API виклики не перевірені у середовищі підготовки.
