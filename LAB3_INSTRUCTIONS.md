# Лабораторна 3 — AstroRAG

Не перегенеровуйте корпус ЛБ 2: оцінювальні ID та SHA-256 прив'язані саме до нього. Розпакуйте patch у корінь існуючого репозиторію.

## Запуск на Mac
```bash
cd ~/Documents/rag-project-shevchenko
source .venv/bin/activate
python --version
python -m pip install -r requirements-lab3.txt
python -m unittest discover -s tests -v
python -m src.embeddings.build_index
```

Перший запуск завантажує MiniLM з Hugging Face (~90 МБ ваг, залежності PyTorch більші). CPU — стандартний режим, не потребує Ollama/API-ключів. Модель може працювати кілька хвилин; прогрес виводиться кожні 128 чанків. Якщо бракує пам'яті, повторити з `--batch-size 8`. Не переривати без потреби. При помилці зберегти її текст; не видаляти корпус.

Кожен чанк перевіряється токенізатором; довгі тексти рекурсивно поділяються на частини за словами до ліміту моделі. Нормовані вектори частин усереднюються з вагами за кількістю токенів і повторно нормуються — один вектор на початковий чанк. Жодні слова не видаляються на цьому етапі (токенізатор може нормалізувати чи замінити невідомі токени). Усереднення може послабити локальний семантичний сигнал.

Будуються три окремі HNSW-індекси Chroma з однаковими векторами, cosine, ef_construction=100, max_neighbors=16 та ef_search=10/50/100. Окремі побудови можуть дещо різнитися структурою графа. Вибір: максимум Recall@5, потім Recall@10, потім менший ef_search. Медіана часу пошуку вимірюється без кодування запиту після одного прогріву. Зберігається активний шлях в data/chroma/active.json. Попередні запуски не стираються; data/chroma/ ігнорується Git.

20 оцінювальних запитів сформульовані ШІ за змістом 10 реальних документів із review_sample.jsonl ЛБ 2. Еталонний чанк і SHA-256 перевірено за алгоритмом ЛБ 2; перед запуском файл перевіряє їх на справжньому корпусі. Прочитайте rationale та перевірте відповідність. Один еталон на запит; невраховані альтернативні релевантні чанки можуть занижувати Recall. Одна вибірка використовується для підбору, не є незалежним тестом; показники стосуються лише цього невеликого набору.

## Пошук: 4 контрольні запити
```bash
python -m src.embeddings.search "What produces the radio emission of neutral hydrogen in a dark galaxy?"
python -m src.embeddings.search "Can the Moon stay above the horizon for two weeks at a pole?"
python -m src.embeddings.search "Why does the boundary of a civil time zone not follow longitude?"
python -m src.embeddings.search "How does human artificial lighting affect earthshine?"
```

Повертається top-5 ID, cosine similarity = 1 − cosine distance, назва, URL відповіді, уривок. Приклади вже обчислюються і записуються під час основного запуску. CLI додатково перевіряє збереження та відкриття індексу у новому процесі.

## Результати для звіту
```bash
cat reports/lab-3/index-statistics.json
cat reports/lab-3/report.md
zip -j ~/Downloads/astro-lab3-results.zip reports/lab-3/index-statistics.json reports/lab-3/recall-results.json reports/lab-3/search-examples.json reports/lab-3/report.md tests/eval-set.jsonl
```
Передайте архів і вивід тестів для підготовки DOCX-звіту. Не створювати тег lab-3 до перевірки результатів і додавання звіту. Векторний індекс відтворюється локально, не комітиться, проте корпус і код комітяться. Не забудьте PDF-звіт на DL.

Джерела:
- https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- https://docs.trychroma.com/docs/collections/configure
- https://www.sbert.net/
