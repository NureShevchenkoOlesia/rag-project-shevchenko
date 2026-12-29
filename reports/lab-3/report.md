# AstroRAG — ЛБ 3. Векторні представлення даних

Автоматично сформований журнал фактичного запуску. Остаточний звіт оформлюється окремо.

- Модель: sentence-transformers/all-MiniLM-L6-v2, 384 вимірів.
- Чанки / вектори: 2299 / 2299.
- Ліміт моделі: 256 токенів; розбиті чанки: 1652; сегменти: 4374.
- Час кодування: 51.26 с.
- Розмір вибраної БД: 50294564 байтів.
- Сховище: Chroma, HNSW, cosine; окремі індекси з однаковими векторами і налаштуваннями побудови.
- Кожен довгий чанк поділяється за словами, а наддовгі слова — за символами, до ліміту токенізатора; вектори усереднюються з вагами за кількістю токенів і нормалізуються.

## Підбір ef_search

| ef_search | Recall@5 | Recall@10 | Медіана запиту, мс | Розмір БД, байт |
|---:|---:|---:|---:|---:|
| 10 | 0.950 | 0.950 | 0.269 | 50282276 |
| 50 | 1.000 | 1.000 | 0.423 | 50294564 |
| 100 | 1.000 | 1.000 | 0.595 | 50372388 |

Вибрано ef_search=50.

Набір із 20 англомовних запитів підготовлено за десятьма документами вибірки ЛБ 2; один еталонний чанк на запит. Інші релевантні чанки можуть бути не позначені. Це набір підбору параметрів, а не незалежний тест.

## Приклади пошуку (top-5)

**What produces the radio emission of neutral hydrogen in a dark galaxy?**

- astronomy-q51322-c0001: 0.5585 — What accounts for a Lyman-break for all wavelengths shorter than 91.2nm if the Lyman limit is the highest energy photon that neutral hydrogen absorbs?
- astronomy-q55841-c0000: 0.5493 — How are we observing the newly discovered "dark galaxy" J0613+52, if it has no stars and is so far away from other galaxies?
- astronomy-q51322-c0000: 0.5491 — What accounts for a Lyman-break for all wavelengths shorter than 91.2nm if the Lyman limit is the highest energy photon that neutral hydrogen absorbs?
- astronomy-q54682-c0001: 0.5434 — Is it possible to detect lyman alpha blobs (LABs) with the lyman-break method?
- astronomy-q51322-c0003: 0.5430 — What accounts for a Lyman-break for all wavelengths shorter than 91.2nm if the Lyman limit is the highest energy photon that neutral hydrogen absorbs?

**Can the Moon stay above the horizon for two weeks at a pole?**

- astronomy-q57586-c0000: 0.6196 — What is the longest time the Moon can stay in the sky?
- astronomy-q57586-c0002: 0.6131 — What is the longest time the Moon can stay in the sky?
- astronomy-q57586-c0001: 0.5922 — What is the longest time the Moon can stay in the sky?
- astronomy-q59919-c0000: 0.5440 — Does the terrain around the South Pole interrupt the circle the Sun makes on the equinox?
- astronomy-q55704-c0004: 0.5437 — Geometric effect on sun's position in the sky at the equator

**Why does the boundary of a civil time zone not follow longitude?**

- astronomy-q59305-c0000: 0.5875 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude?
- astronomy-q59305-c0001: 0.5187 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude?
- astronomy-q59305-c0005: 0.4726 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude?
- astronomy-q59593-c0000: 0.4668 — Why on the March 20, 2025 equinox does the sun rise due east at the equator but increasingly northerly as an observer travels north?
- astronomy-q55703-c0009: 0.4567 — Elevation difference of analemmas' taken at different hours and the reason for the tendency of analemmas' being slanted with deviation from the noon

**How does human artificial lighting affect earthshine?**

- astronomy-q57638-c0003: 0.6333 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers?
- astronomy-q57638-c0002: 0.5561 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers?
- astronomy-q57638-c0000: 0.5284 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers?
- astronomy-q57638-c0001: 0.4962 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers?
- astronomy-q51886-c0002: 0.4461 — Is the solar system barycenter affecting the Earth weather?
