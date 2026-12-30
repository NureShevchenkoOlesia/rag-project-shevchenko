# ЛБ 4 — виправлення генерації (claims-v2)

Перший запуск 30.12.2026: 6/6 валідних контрактів, 0/5 відповідей на тематичні запити, 1/1 коректна відмова на позатематичний. D02 та D03 створили відповідь, але не вставили маркери цитат у текст; початковий валідатор відхилив вихід. Під час другої спроби модель відмовилася. У кожному з D01–D05 перший чанк RRF містив відомості для відповіді. Змінюємо лише генерацію: не корпус, не dense/BM25/RRF, не модель, не налаштування декодування.

Зберегти результати першого запуску **перед** повтором:
```bash
mkdir -p reports/lab-4/baseline
cp reports/lab-4/demo-results.json reports/lab-4/summary.json reports/lab-4/report.md reports/lab-4/baseline/
unzip -o ~/Downloads/astrorag-lab4-hotfix.zip -d .
python -m unittest discover -s tests -v
python -m src.evaluation.lab4
python -m src.rag "How does human artificial lighting affect earthshine?" --output reports/lab-4/cli-example.json
cat reports/lab-4/summary.json
zip -j ~/Downloads/astro-lab4-results.zip reports/lab-4/demo-results.json reports/lab-4/summary.json reports/lab-4/report.md reports/lab-4/cli-example.json
```

Виправлено також відсутній import json у лабораторному runner. Новий контракт: JSON {"claims":[{"text":"...","sources":[1]}]} (до 3 тверджень, кожне має один чи більше наявних номерів джерел). Відповідь і список цитованих chunk_id/URL створює Python, інлайн-маркери вставляються після твердження. Порожній claims означає відмову; невалідна структура/номери — одна повторна спроба, потім повідомлення про невпевненість. API результуючих статусів, answer, citations, contract_valid, attempts залишено сумісним із попередньою версією. Модель отримує інструкцію відповідати, якщо є достатнє підтвердження хоча б одного твердження. Не перевіряється семантична істинність відповідей. В експерименті змінено промпт і структуру контракту одночасно; вплив кожної зміни окремо не ізольовано. 22 нові/оновлені тести пройшли у локальному середовищі з імітацією моделі; реальну генерацію потрібно повторити на Mac.
