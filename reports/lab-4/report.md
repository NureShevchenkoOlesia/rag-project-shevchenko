# AstroRAG — ЛБ 4. Алгоритми пошуку

Автоматичний журнал реальних запусків; не є незалежним оцінюванням правильності відповідей.

- Контракт генерації: claims-v2.
- Модель: `qwen2.5:3b`, температура 0.0; Ollama (локально).
- Корпус: 2299 чанків, SHA-256: `b0f0c393825cf421c9c02b6efc00e3c115da0eb2722b219def28470d51180b63`.
- HNSW ef_search: 50; top-K=5; глибина кандидатів 20 на метод.
- BM25: k1=1.5, b=0.75, додатна Robertson IDF, Unicode-токенізація без стемінгу.
- RRF: сума 1/(60+rank), ранги починаються з 1; відсутній чанк дає нуль.
- Генерація: до 5 чанків, JSON-контракт claims-v2: твердження та номери джерел, детерміноване оформлення цитат, одна повторна спроба.
- Перевірка цитат встановлює належність джерел, а не достовірність усіх тверджень.

## Фактичні підсумки

Завершено прикладів: 6/6.
Валідний контракт: 6/6.

| ID | Статус | Контракт | Виклики | Dense, мс | BM25, мс | RRF, мс | Генерація, с |
|---|---|---|---:|---:|---:|---:|---:|
| D01 | answered | True | 1 | 218.98 | 3.15 | 0.04 | 6.49 |
| D02 | answered | True | 1 | 37.63 | 3.94 | 0.04 | 5.70 |
| D03 | answered | True | 1 | 28.87 | 6.79 | 0.04 | 6.60 |
| D04 | answered | True | 1 | 37.96 | 3.46 | 0.04 | 5.91 |
| D05 | answered | True | 1 | 21.47 | 2.09 | 0.03 | 5.86 |
| D06 | answered | True | 1 | 35.45 | 3.47 | 0.04 | 6.48 |

Час dense включає кодування запиту та пошук, BM25 — пошук за готовим індексом, RRF — лише злиття.

## D01: What produces the 21 cm radio emission line of neutral hydrogen?

Категорія: exact terminology.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q51322-c0000 (0.52422) | astronomy-q55841-c0005 (32.52594) | astronomy-q55841-c0004 (0.03226) |
| 2 | astronomy-q55841-c0004 (0.51624) | astronomy-q55841-c0004 (29.07055) | astronomy-q51322-c0000 (0.03202) |
| 3 | astronomy-q60121-c0001 (0.51598) | astronomy-q49906-c0000 (20.46387) | astronomy-q55841-c0005 (0.03202) |
| 4 | astronomy-q55841-c0005 (0.50491) | astronomy-q51322-c0000 (18.79574) | astronomy-q48634-c0000 (0.02964) |
| 5 | astronomy-q58651-c0000 (0.48053) | astronomy-q54682-c0000 (16.08069) | astronomy-q49906-c0000 (0.02903) |

**Фінальна відповідь**

The 21 cm radio emission line of neutral hydrogen is produced by hyperfine transitions in atoms where the proton and electron spins are aligned and then anti-aligned. [1] [3]

**Цитати**

- [1] astronomy-q55841-c0004 — How are we observing the newly discovered "dark galaxy" J0613+52, if it has no stars and is so far away from other galaxies? — https://astronomy.stackexchange.com/questions/55841/how-are-we-observing-the-newly-discovered-dark-galaxy-j061352-if-it-has-no-s/55842#55842
- [3] astronomy-q55841-c0005 — How are we observing the newly discovered "dark galaxy" J0613+52, if it has no stars and is so far away from other galaxies? — https://astronomy.stackexchange.com/questions/55841/how-are-we-observing-the-newly-discovered-dark-galaxy-j061352-if-it-has-no-s/55842#55842

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q55841-c0004: following sentence: Many astrophysicists attribute this discrepancy to their inability to model complex, messy phenomena like shock waves and magnetic fields — so-called gastrophysics — that prevail when atoms get close together. I have gon…
- [2] astronomy-q51322-c0000: What accounts for a Lyman-break for all wavelengths shorter than 91.2nm if the Lyman limit is the highest energy photon that neutral hydrogen absorbs? From this description of Lyman-break galaxies, I don't understand how: ...radiation at hi…
- [3] astronomy-q55841-c0005: hydrogen gas with temperature $>1 $K. It turns out that actually there is usually three times as much hydrogen in the excited state, simply because there are actually three combinations of quantum numbers that can describe the aligned state…
- [4] astronomy-q48634-c0000: What happened to the reemitted photons during recombination? To my understanding, the Cosmic Microwave Background Radiation (CMBR) is light released during the recombination epoch where the formation of neutral hydrogen atoms allowed for a …
- [5] astronomy-q49906-c0000: What causes the sharp if irregular boundary line in the "Cosmic Cliffs" JWST Carina image? In this recently released JWST image: enter image description here we can see a relatively sharp, if irregular, boundary line between a region appear…

## D02: Can the Moon stay above the horizon for two weeks at a pole?

Категорія: semantic question.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q57586-c0000 (0.61956) | astronomy-q57586-c0000 (29.08142) | astronomy-q57586-c0000 (0.03279) |
| 2 | astronomy-q57586-c0002 (0.61308) | astronomy-q57586-c0001 (20.57967) | astronomy-q57586-c0001 (0.03200) |
| 3 | astronomy-q57586-c0001 (0.59218) | astronomy-q59919-c0000 (17.91873) | astronomy-q59919-c0000 (0.03150) |
| 4 | astronomy-q59919-c0000 (0.54395) | astronomy-q55804-c0001 (14.81132) | astronomy-q59919-c0001 (0.02920) |
| 5 | astronomy-q55704-c0004 (0.54366) | astronomy-q49190-c0000 (14.51437) | astronomy-q54352-c0001 (0.02857) |

**Фінальна відповідь**

The Moon can stay above the horizon for over 14 days at the South Pole. [1] [2]

**Цитати**

- [1] astronomy-q57586-c0000 — What is the longest time the Moon can stay in the sky? — https://astronomy.stackexchange.com/questions/57586/what-is-the-longest-time-the-moon-can-stay-in-the-sky/57591#57591
- [2] astronomy-q57586-c0001 — What is the longest time the Moon can stay in the sky? — https://astronomy.stackexchange.com/questions/57586/what-is-the-longest-time-the-moon-can-stay-in-the-sky/57591#57591

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q57586-c0000: What is the longest time the Moon can stay in the sky? It is known that in northern latitudes the Moon, like the sun, can remain in the sky for a long time, a week or more. What is the longest time the Moon can stay in the sky? In the polar…
- [2] astronomy-q57586-c0001: is generally not equal to the time that it's below the horizon. The difference is greatest when a lunistice (maximum or minimum declination) occurs near lunar perigee. Here's a plot spanning from 2021-Jan-02 to 2038-Jun-29 showing the time …
- [3] astronomy-q59919-c0000: Does the terrain around the South Pole interrupt the circle the Sun makes on the equinox? A recent answer stated that if you stand at the poles you'll see the Sun hover eerily slightly above the horizon due to refraction and circle all the …
- [4] astronomy-q59919-c0001: the circle, depending. Also, I do realize that height above the ground could have an effect, though I’m not sure it’ll matter with this geometry. I’d be happy with an answer addressing the height of a human being standing at the Pole, but a…
- [5] astronomy-q54352-c0001: you were "measuring" with the cloud was the 15 degrees per hour. A few minutes to cover the Moon's diameter is reasonable. Note: The rate is 15 degrees per hour in motion in right ascension, and is only accurate for how far an object moves …

## D03: Why does the boundary of a civil time zone not follow longitude?

Категорія: paraphrase.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q59305-c0000 (0.58746) | astronomy-q59305-c0001 (20.01734) | astronomy-q59305-c0001 (0.03252) |
| 2 | astronomy-q59305-c0001 (0.51873) | astronomy-q55987-c0004 (18.62767) | astronomy-q59305-c0000 (0.03110) |
| 3 | astronomy-q59305-c0005 (0.47264) | astronomy-q58112-c0001 (16.27884) | astronomy-q59305-c0004 (0.03031) |
| 4 | astronomy-q59593-c0000 (0.46680) | astronomy-q55703-c0006 (15.63284) | astronomy-q55703-c0006 (0.02828) |
| 5 | astronomy-q55703-c0009 (0.45672) | astronomy-q59305-c0004 (15.35377) | astronomy-q59305-c0002 (0.02822) |

**Фінальна відповідь**

The boundary of a civil time zone does not follow longitude because it is convenient to loop the timezone around the area rather than having it follow exact meridians. [1] [2] [3] [4] [5]

**Цитати**

- [1] astronomy-q59305-c0001 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude? — https://astronomy.stackexchange.com/questions/59305/utc-time-navigation-why-are-the-time-zones-not-following-perfect-meridian-circ/59312#59312
- [2] astronomy-q59305-c0000 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude? — https://astronomy.stackexchange.com/questions/59305/utc-time-navigation-why-are-the-time-zones-not-following-perfect-meridian-circ/59312#59312
- [3] astronomy-q59305-c0004 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude? — https://astronomy.stackexchange.com/questions/59305/utc-time-navigation-why-are-the-time-zones-not-following-perfect-meridian-circ/59312#59312
- [4] astronomy-q55703-c0006 — Elevation difference of analemmas' taken at different hours and the reason for the tendency of analemmas' being slanted with deviation from the noon — https://astronomy.stackexchange.com/questions/55703/elevation-difference-of-analemmas-taken-at-different-hours-and-the-reason-for-t/55912#55912
- [5] astronomy-q59305-c0002 — UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude? — https://astronomy.stackexchange.com/questions/59305/utc-time-navigation-why-are-the-time-zones-not-following-perfect-meridian-circ/59312#59312

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q59305-c0001: spot on the map, and high noon at the prime meridian. But they are not actually indicating detailed information about the time difference between local high noon and high noon at the prime meridian. The calculation of longitude from "the ti…
- [2] astronomy-q59305-c0000: UTC Time, navigation. Why are the time zones not following perfect meridian circles for longitude? Why are these meridian lines for time not following straight up and down every n (15 deg) from the poles of earth? Does it have something to …
- [3] astronomy-q59305-c0004: degree and 360 degrees in a circle This means the earth rotates at a rate of 360°/ 24 hours = 60 * 360 arcminute / 60 * 24 minutes = 15 arcminutes / minute. At the equator this corresponds to 15 nautical miles per minute. Why measuring long…
- [4] astronomy-q55703-c0006: Sun with uniform motion along the celestial equator. The apparent solar time can be determined by measuring the current position, or hour angle, of the Sun as indicated (with limited accuracy) by a sundial. Because human activities needed u…
- [5] astronomy-q59305-c0002: Rather, it's convenient to just loop the timezone around the area so that everyone falls in one or the other. The consequence is that high noon will occur a little bit differently than clock noon for everyone but that doesn't matter for day…

## D04: How does human artificial lighting affect earthshine?

Категорія: specialized term.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q57638-c0003 (0.63328) | astronomy-q57638-c0003 (25.58399) | astronomy-q57638-c0003 (0.03279) |
| 2 | astronomy-q57638-c0002 (0.55607) | astronomy-q57638-c0002 (22.77591) | astronomy-q57638-c0002 (0.03226) |
| 3 | astronomy-q57638-c0000 (0.52837) | astronomy-q57638-c0000 (18.58403) | astronomy-q57638-c0000 (0.03175) |
| 4 | astronomy-q57638-c0001 (0.49625) | astronomy-q61679-c0001 (15.90061) | astronomy-q57638-c0001 (0.03101) |
| 5 | astronomy-q51886-c0002 (0.44605) | astronomy-q57638-c0001 (13.82793) | astronomy-q61679-c0001 (0.02991) |

**Фінальна відповідь**

Human artificial lighting has a negligible effect on Earthshine. [1] [2]

**Цитати**

- [1] astronomy-q57638-c0003 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers? — https://astronomy.stackexchange.com/questions/57638/has-earthshine-in-fact-increased-since-lights-say-1900-that-is-to-say-can-we/57647#57647
- [2] astronomy-q57638-c0002 — Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers? — https://astronomy.stackexchange.com/questions/57638/has-earthshine-in-fact-increased-since-lights-say-1900-that-is-to-say-can-we/57647#57647

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q57638-c0003: about 20% of global electricity consumption (which is $\sim$ 2.5 terawatt-hours per year, or $\sim 3 \times 10^{12}$ watts) is used for lighting. If that were all incandescent, then only about 10% would be in the form of visible light; even…
- [2] astronomy-q57638-c0002: the global cloud patterns on Earth change and so does the Earth's albedo, especially with the seasonal changes in snow/ice cover and orbital tilt of the Earth. Ultimately, $F_{T}$ will also change appreciably as the Earth rotates and differ…
- [3] astronomy-q57638-c0000: Has earthshine in fact increased since lights (say 1900); that is to say can we measure or has there been a measurable increase? What are the numbers? Three questions, How would, or how is commonly, earthshine best stated (absolute magnitud…
- [4] astronomy-q57638-c0001: part of (say tonight's) moon would, I think, also include some earthshine - is that the case or is that extra far too small to be evaluated/distinguished? enter image description here enter image description here Let me see if I can at leas…
- [5] astronomy-q61679-c0001: bit, 1/10th of the intensity looks half as bright to your eye. (It's actually ln(10) = 2.30, but there's also variation between individual eyeballs, so 2 is close enough as a rule of thumb.) Neptune gets about 1/1000th as much light as Eart…

## D05: Do gravitational waves of equal amplitude transport different energy if their frequencies differ?

Категорія: physics.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q53544-c0000 (0.54053) | astronomy-q53544-c0001 (20.49392) | astronomy-q53544-c0001 (0.03154) |
| 2 | astronomy-q54825-c0000 (0.51491) | astronomy-q53613-c0000 (20.48396) | astronomy-q53873-c0000 (0.03150) |
| 3 | astronomy-q53923-c0000 (0.51435) | astronomy-q53873-c0000 (19.33408) | astronomy-q53923-c0000 (0.03126) |
| 4 | astronomy-q53873-c0000 (0.51403) | astronomy-q54358-c0000 (17.17171) | astronomy-q53613-c0000 (0.03083) |
| 5 | astronomy-q53654-c0000 (0.47433) | astronomy-q53923-c0000 (15.91422) | astronomy-q53544-c0000 (0.02921) |

**Фінальна відповідь**

Gravitational waves of equal amplitude but different frequencies transport different amounts of energy. [1] [2] [3] [4] [5]

**Цитати**

- [1] astronomy-q53544-c0001 — Gravitational-Wave Strain and Power (watt/square metre) — https://astronomy.stackexchange.com/questions/53544/gravitational-wave-strain-and-power-watt-square-metre/53549#53549
- [2] astronomy-q53873-c0000 — How far can a gravitational-wave pass through space? — https://astronomy.stackexchange.com/questions/53873/how-far-can-a-gravitational-wave-pass-through-space/53899#53899
- [3] astronomy-q53923-c0000 — bent space-time by Energy can radiate gravitational-wave? — https://astronomy.stackexchange.com/questions/53923/bent-space-time-by-energy-can-radiate-gravitational-wave/53924#53924
- [4] astronomy-q53613-c0000 — What is the formula that shows that gravitational waves can carry information and data? — https://astronomy.stackexchange.com/questions/53613/what-is-the-formula-that-shows-that-gravitational-waves-can-carry-information-an/53616#53616
- [5] astronomy-q53544-c0000 — Gravitational-Wave Strain and Power (watt/square metre) — https://astronomy.stackexchange.com/questions/53544/gravitational-wave-strain-and-power-watt-square-metre/53549#53549

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q53544-c0001: wrt time. For convenience, it is normal to resolve $h$ and $\dot h$ into + and × components. http://www.tapir.caltech.edu/~teviet/Waves/gwave_details.html gives a formula for the flux: $$\def\d{\mathrm{d}}\text{flux}=\frac{\d E}{\d A\, \d t…
- [2] astronomy-q53873-c0000: How far can a gravitational-wave pass through space? Is there any equation which shows how far a train of gravitational waves will travel from a source until it loses its ripples and amplitude? The wave train will lose energy as it travels.…
- [3] astronomy-q53923-c0000: bent space-time by Energy can radiate gravitational-wave? as we know , both mass and energy can bend space-time , and we know that accelerate mass can radiate gravitational-wave , but my question is that : bent space-time by energy can also…
- [4] astronomy-q53613-c0000: What is the formula that shows that gravitational waves can carry information and data? Gravitational waves can carry information about its source but for further information. Is there any equation which shows that gravitational waves can c…
- [5] astronomy-q53544-c0000: Gravitational-Wave Strain and Power (watt/square metre) If we detect a gravitational wave with a strain of, for example, $h=10^{-20}$, what is the flux of power carried by this wave, in SI units, $W/m^2$ ? How can flux of power be calculate…

## D06: How do I renew an expired driver's license in Ontario?

Категорія: outside astronomy.

| Ранг | Dense (cosine similarity) | BM25 (score) | Hybrid (RRF score) |
|---:|---|---|---|
| 1 | astronomy-q55257-c0000 (0.16760) | astronomy-q57034-c0001 (8.96462) | astronomy-q55257-c0000 (0.01639) |
| 2 | astronomy-q58104-c0000 (0.14255) | astronomy-q51136-c0000 (8.75382) | astronomy-q57034-c0001 (0.01639) |
| 3 | astronomy-q53737-c0000 (0.13490) | astronomy-q54676-c0005 (8.53171) | astronomy-q51136-c0000 (0.01613) |
| 4 | astronomy-q51931-c0000 (0.13119) | astronomy-q54796-c0001 (7.68903) | astronomy-q58104-c0000 (0.01613) |
| 5 | astronomy-q61279-c0000 (0.13073) | astronomy-q55725-c0003 (7.01548) | astronomy-q53737-c0000 (0.01587) |

**Фінальна відповідь**

There are no sources that directly support how to renew an expired driver's license in Ontario. [1] [2] [3] [4] [5]

**Цитати**

- [1] astronomy-q55257-c0000 — Where can i find dark frames in the ESO archive? — https://astronomy.stackexchange.com/questions/55257/where-can-i-find-dark-frames-in-the-eso-archive/55260#55260
- [2] astronomy-q57034-c0001 — Had Earth lost the Moon early, would we be able to determine it once had a companion? — https://astronomy.stackexchange.com/questions/57034/had-earth-lost-the-moon-early-would-we-be-able-to-determine-it-once-had-a-compa/57037#57037
- [3] astronomy-q51136-c0000 — Is it theoretically possible to see a spiral galaxy head on, and side on, if there is a convenient gravitational lensing effect? — https://astronomy.stackexchange.com/questions/51136/is-it-theoretically-possible-to-see-a-spiral-galaxy-head-on-and-side-on-if-the/51141#51141
- [4] astronomy-q58104-c0000 — How can you calculate the distance to an object knowing its cosmological redshift? (without Hubbles law) — https://astronomy.stackexchange.com/questions/58104/how-can-you-calculate-the-distance-to-an-object-knowing-its-cosmological-redshif/58106#58106
- [5] astronomy-q53737-c0000 — Practice noon sight in Colorado? — https://astronomy.stackexchange.com/questions/53737/practice-noon-sight-in-colorado/53753#53753

**Спроби генерації:**
- 1: валідний вихід

**Контекст hybrid (уривки):**

- [1] astronomy-q55257-c0000: Where can i find dark frames in the ESO archive? I am doing an image reduction with data from ESO but I can't find dark frames when I download the zip-folder even though I downloaded the associated callibration files. The image reduction I …
- [2] astronomy-q57034-c0001: planet narrowly avoids a direct hit, but the Moon is lost, say either shattered, ejected from the solar system, or plunging into the sun. So I ask, assuming this actually happened at some point between Solar System formation and now, and so…
- [3] astronomy-q51136-c0000: Is it theoretically possible to see a spiral galaxy head on, and side on, if there is a convenient gravitational lensing effect? I was thinking this when I heard Professor Mike Merrifield say something to the effect of "unfortunately we've …
- [4] astronomy-q58104-c0000: How can you calculate the distance to an object knowing its cosmological redshift? (without Hubbles law) Given some redshift z, how do we find the distance using the cosmological red shift formula (and presumably the Friedmann equations)? a…
- [5] astronomy-q53737-c0000: Practice noon sight in Colorado? I'm looking to get started in basic celestial navigation, but I live in Colorado1. The first problem that gives me is the absence of an accurate horizon in any direction. To help address this I bought an "ar…

## Межі оцінювання

П'ять тематичних запитів і один позатематичний — демонстраційні приклади, не незалежний gold set. Валідні цитати не гарантують, що твердження справді випливають із джерел. Коректність відмови D06 і відповідність змісту цитованим фрагментам потребують ручної перевірки. Корпус обмежений прийнятими відповідями Astronomy Stack Exchange; RRF не оцінює істинність джерел.
