# AstroRAG — ЛБ 4. Алгоритми пошуку

Цей патч доповнює наявні ЛБ 1–3 новими файлами. Не перегенеровуйте корпус і не змінюйте Lab 3 hotfix. Потрібні той самий корпус, active.json та індекс із ЛБ 3.

## 1. Встановлення та тести (Mac)

```bash
cd ~/Documents/rag-project-shevchenko
source .venv/bin/activate
unzip -o ~/Downloads/astrorag-lab4-patch.zip -d .
python -m pip install -r requirements-lab4.txt
python -m unittest discover -s tests -v
ollama list
```

У списку Ollama має бути qwen2.5:3b, вже встановлена для практичної. Якщо сервер недоступний, відкрийте застосунок Ollama або запустіть `ollama serve` в окремому терміналі. Якщо модель відсутня — `ollama pull qwen2.5:3b`. Для індексу використовується саме виправлена версія коду ЛБ 3 (METHOD ...-v2); якщо виявлено невідповідність, не видаляйте корпус або індекс, збережіть текст помилки.

## 2. Шість повних запусків

```bash
python -m src.evaluation.lab4
```

Скрипт один раз завантажує MiniLM, відкриває обраний локальний індекс Chroma (ef_search=50 за фактичними результатами ЛБ 3) і формує розріджений індекс BM25 в пам'яті. Виконує п'ять астрономічних запитів та один позатематичний. Для кожного: 20 кандидатів від щільного та розрідженого пошуку, злиття RRF (k=60), top-5 для генерації Ollama. Отримані дані поступово пишуться у reports/lab-4/demo-results.json та report.md. summary.json зберігається після повного проходу. Модель може працювати кілька десятків секунд на запит (інколи довше); дайте скрипту завершитися.

Можливі статуси:
- answered — валідний формат і непорожній список цитат, але зміст потребує ручної перевірки;
- insufficient_context — валідна відмова або автоматична відмова за відсутності джерел;
- invalid_output — дві спроби не пройшли контракт, безпечне повідомлення замість відповіді;
- generation_error — помилка доступу до сервера/моделі; не прирівнюється до коректної відмови.

Не змінюйте чи видаляйте невдалий результат задля гарної статистики. Якщо весь запуск зупинився через помилку середовища, надішліть її текст. Низька точність моделі або некоректна відмова є змістовним результатом експерименту.

## 3. Окрема демонстрація CLI

```bash
python -m src.rag "How does human artificial lighting affect earthshine?" --output reports/lab-4/cli-example.json
```

Результат JSON: запит, метод, знайдені джерела, статус, відповідь, номери та відповідні реальні chunk_id/URL, результат контракту, журнал спроб. Якщо потрібен лише пошук, без запуску LLM:

```bash
python -m src.rag "What causes the 21 cm line?" --mode dense --retrieval-only
python -m src.rag "What causes the 21 cm line?" --mode bm25 --retrieval-only
python -m src.rag "What causes the 21 cm line?" --mode hybrid --retrieval-only
```

## 4. Результати для DOCX-звіту

```bash
cat reports/lab-4/summary.json
open -a TextEdit reports/lab-4/report.md
zip -j ~/Downloads/astro-lab4-results.zip reports/lab-4/demo-results.json reports/lab-4/summary.json reports/lab-4/report.md reports/lab-4/cli-example.json
```

Передайте архів та вивід тестів. Перегляньте вручну відповіді та фактичний контекст у demo-results.json, особливо D06; збіг ідентифікаторів не перевіряє фактичну правильність. Остаточний DOCX-звіт готується за реальними результатами. У GitHub потрібен код, reports/lab-4/report.md, тег lab-4; PDF-звіт завантажити на DL. Тег створюйте після перевірки та додавання звіту.

## Реалізація та джерела
- `src/retrieval/hybrid.py`: BM25 реалізовано без стороннього пакета, стандартна формула Okapi з додатною IDF. Unicode NFKC+casefold, поділ за несловесними символами, без стемінгу; повтори термів запиту не підвищують вагу. Розріджений метод не додає чанків із нульовим збігом.
- `src/generation/grounded.py`: структурований JSON; посилання [n] у тексті звіряються зі списком citations; числовий ID перетворюється на реальний ID і URL у коді. Одна повторна спроба на порушення формату; помилка транспорту відокремлена. Не перевіряє семантичну підтримку тверджень, не гарантує захист від ін'єкції.
- `src/rag.py`: CLI та імпортована функція answer_question для ЛБ 5.
- `src/evaluation/lab4.py`: шість прикладів, дані і Markdown-звіт.
- `tests/test_rag.py`: 20 тестів детермінованого коду із симульованим LLM, не оцінюють знання реальної моделі.
- Методичні вказівки, ЛБ 4, с. 22–25.
- https://dl.acm.org/doi/10.1145/1571941.1572114
- https://github.com/ollama/ollama-python
- https://ollama.com/
