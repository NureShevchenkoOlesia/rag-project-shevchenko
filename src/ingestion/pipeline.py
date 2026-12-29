"""AstroRAG lab 2: licensed Q&A acquisition, cleaning, chunking and statistics."""
import argparse
import collections
import datetime as dt
import gzip
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import random
import re
import statistics
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
LICENSE = "CC BY-SA 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
BLOCKS = set("p div br li ul ol h1 h2 h3 h4 h5 h6 pre blockquote table tr td th hr".split())


class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if not self.hidden:
            if tag in BLOCKS:
                self.parts.append(" ")
            elif tag == "img":
                alt = dict(attrs).get("alt", "").strip()
                if alt:
                    self.parts.append(" " + alt + " ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1
        if not self.hidden and tag in BLOCKS:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean_text(value):
    """Preserve Unicode, normalize to NFC, remove HTML and collapse whitespace."""
    parser = HTMLText()
    parser.feed(value)
    parser.close()
    text = unicodedata.normalize("NFC", "".join(parser.parts))
    text = "".join(c for c in text if unicodedata.category(c) != "Cc" or c.isspace())
    text = re.sub(r"\s+", " ", text).strip()
    return text.encode("utf-8", errors="strict").decode("utf-8")


def clean_title(value):
    # SE title is plain text with escaped entities; avoid deleting literal < or >.
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", html.unescape(value))).strip()


def iso_date(timestamp):
    return dt.datetime.fromtimestamp(timestamp, tz=dt.timezone.utc).isoformat()


def timestamp(day):
    return int(dt.datetime.combine(day, dt.time.min, tzinfo=dt.timezone.utc).timestamp())


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class StackAPI:
    def __init__(self, base, cache):
        self.base = base.rstrip("/")
        self.cache = cache
        self.live_requests = 0
        self.cached_requests = 0
        self.quota_remaining = None

    def get(self, endpoint, params):
        url = self.base + endpoint + "?" + urllib.parse.urlencode(params)
        path = self.cache / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.exists():
            self.cached_requests += 1
            payload = json.loads(path.read_text(encoding="utf-8"))
            return payload
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": "AstroRAG-student-research/1.0",
                    "Accept": "application/json", "Accept-Encoding": "gzip",
                })
                self.live_requests += 1
                with urllib.request.urlopen(req, timeout=60) as res:
                    raw = res.read()
                    if res.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                        raw = gzip.decompress(raw)
                payload = json.loads(raw.decode("utf-8"))
                if payload.get("error_id"):
                    raise RuntimeError(f"API error: {payload.get('error_name')}: {payload.get('error_message')}")
                self.quota_remaining = payload.get("quota_remaining", self.quota_remaining)
                write_json(path, payload)
                wait = max(0.4, float(payload.get("backoff", 0)))
                if wait > 0.4:
                    print(f"API backoff: waiting {wait:g}s", flush=True)
                time.sleep(wait)
                return payload
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    detail = e.read().decode("utf-8", errors="replace")[:400]
                    raise RuntimeError(f"HTTP {e.code}: {detail}") from e
                retry = e.headers.get("Retry-After", "")
                time.sleep(max(60, int(retry) if retry.isdigit() else 0))
            except (TimeoutError, urllib.error.URLError):
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("API retries exhausted")

    def make_filter(self):
        # Generate once, cache the immutable filter. Include licensing/attribution fields explicitly.
        fields = [
            "question.content_license", "question.body", "question.accepted_answer_id",
            "question.owner", "question.title", "question.tags", "question.question_id",
            "question.link", "question.creation_date", "question.last_edit_date", "question.score",
            "answer.content_license", "answer.body", "answer.answer_id", "answer.question_id",
            "answer.owner", "answer.is_accepted", "answer.creation_date", "answer.last_edit_date",
            "answer.link", "answer.score", "shallow_user.display_name", "shallow_user.link",
            "shallow_user.user_id", ".items", ".has_more", ".quota_remaining", ".backoff"
        ]
        r = self.get("/filters/create", {"base": "withbody", "include": ";".join(fields), "unsafe": "true"})
        return r["items"][0]["filter"]


def year_ranges(start, end):
    """Closed day ranges, newest first; avoid a large single paging window."""
    for y in range(end.year, start.year - 1, -1):
        yield max(start, dt.date(y, 1, 1)), min(end, dt.date(y, 12, 31))


def credit(post):
    owner = post.get("owner") or {}
    return {
        "display_name": html.unescape(owner.get("display_name") or "Deleted/unknown user"),
        "user_id": owner.get("user_id"), "profile_url": owner.get("link")
    }


def in_scope(post, earliest, latest):
    return (post.get("content_license") == LICENSE
            and earliest <= post.get("creation_date", -1) <= latest
            and isinstance(post.get("body"), str)
            and bool((post.get("owner") or {}).get("display_name")))


def make_pair(q, a, earliest, latest, min_score):
    if not (in_scope(q, earliest, latest) and in_scope(a, earliest, latest)):
        return None
    if q.get("score", -999) < min_score or q.get("accepted_answer_id") != a.get("answer_id"):
        return None
    if not a.get("is_accepted") or a.get("question_id") != q.get("question_id"):
        return None
    if not q.get("title") or not q.get("link"):
        return None
    return {
        "doc_id": f"astronomy-q{q['question_id']}", "question_id": q["question_id"],
        "answer_id": a["answer_id"], "title": q["title"], "question_html": q["body"],
        "answer_html": a["body"], "question_score": q["score"], "answer_score": a.get("score"),
        "tags": q.get("tags", []), "question_date": iso_date(q["creation_date"]),
        "answer_date": iso_date(a["creation_date"]),
        "question_last_edit": iso_date(q["last_edit_date"]) if q.get("last_edit_date") else None,
        "answer_last_edit": iso_date(a["last_edit_date"]) if a.get("last_edit_date") else None,
        "question_author": credit(q), "answer_author": credit(a),
        "question_url": q["link"], "answer_url": a.get("link") or f"https://astronomy.stackexchange.com/a/{a['answer_id']}",
        "license": LICENSE, "license_url": LICENSE_URL,
        "source": "Astronomy Stack Exchange"
    }


def fetch_corpus(cfg, target, api, raw_path):
    c = cfg["corpus"]
    start, end = dt.date.fromisoformat(c["from_date"]), dt.date.fromisoformat(c["to_date"])
    earliest, latest = timestamp(start), timestamp(end + dt.timedelta(days=1)) - 1
    filt = api.make_filter()
    common = {"site": c["site"], "filter": filt, "pagesize": 100}
    documents, seen = [], set()
    discovered = 0
    score = c["minimum_question_score"]
    for lo, hi in year_ranges(start, end):
        for page in range(1, 26):
            params = {**common, "page": page, "order": "desc", "sort": "votes",
                      "min": score, "fromdate": timestamp(lo),
                      "todate": timestamp(hi + dt.timedelta(days=1)) - 1, "accepted": "true"}
            res = api.get("/search/advanced", params)
            questions = res["items"]
            eligible = [q for q in questions if q.get("accepted_answer_id") and
                        in_scope(q, earliest, latest) and q.get("question_id") not in seen]
            discovered += len(questions)
            ids = list(dict.fromkeys(q["accepted_answer_id"] for q in eligible))
            if ids:
                answers = api.get("/answers/" + ";".join(map(str, ids)), common)["items"]
                by_id = {a["answer_id"]: a for a in answers}
                for q in eligible:
                    a = by_id.get(q["accepted_answer_id"])
                    if not a or q["question_id"] in seen:
                        continue
                    record = make_pair(q, a, earliest, latest, score)
                    if record:
                        documents.append(record)
                        seen.add(q["question_id"])
                        if len(documents) >= target:
                            break
            print(f"{lo.year} page {page:02d}: scanned {discovered}, accepted pairs {len(documents)}/{target}", flush=True)
            if len(documents) >= target or not res.get("has_more") or not questions:
                break
            if page == 25:
                print(f"Paging cap reached for {lo.year}; continuing with previous year", flush=True)
        if len(documents) >= target:
            break
    write_jsonl(raw_path, documents)
    return documents, {"questions_scanned": discovered, "api_live_requests": api.live_requests,
                       "api_cached_requests": api.cached_requests, "api_quota_remaining": api.quota_remaining}


def clean_document(raw):
    q, a = clean_text(raw["question_html"]), clean_text(raw["answer_html"])
    title = clean_title(raw["title"])
    # Require both halves and >=100 characters of actual source text.
    text = f"{title}\n\n{q}\n\n{a}"
    if not q or not a or len(text.strip()) < 100:
        return None
    result = {k: v for k, v in raw.items() if k not in ("question_html", "answer_html")}
    result.update(title=title, text=text, question_text=q, answer_text=a,
                  transformation="HTML stripped; Unicode NFC; whitespace normalized; Q&A combined")
    return result


def chunk_document(doc, size, overlap):
    if not 200 <= size <= 500 or not 0.1 <= overlap / size <= 0.2:
        raise ValueError("Require 200–500 words and 10–20% nominal overlap")
    words = doc["text"].split()
    out, start = [], 0
    metadata = {k: v for k, v in doc.items() if k not in ("text", "question_text", "answer_text")}
    while start < len(words):
        end = min(start + size, len(words))
        out.append({**metadata, "chunk_id": f"{doc['doc_id']}-c{len(out):04d}",
                    "chunk_index": len(out), "start_word": start, "end_word": end,
                    "word_count": end - start, "text": " ".join(words[start:end])})
        if end == len(words):
            break
        start = end - overlap
    return out


def data_card(stats, path):
    top = "\n".join(f"| {i} | {w} | {n} |" for i, (w, n) in enumerate(stats["top_words"], 1))
    text = f"""# Data card — AstroRAG, ЛБ 2

## Джерело, походження та ліцензія
- Astronomy Stack Exchange: https://astronomy.stackexchange.com/
- API 2.3: https://api.stackexchange.com/docs/advanced-search та https://api.stackexchange.com/docs/answers-by-ids
- Ліцензія обох постів: [CC BY-SA 4.0]({LICENSE_URL}); [правила сайту](https://astronomy.stackexchange.com/help/licensing).
- Документ: англомовна пара «питання + прийнята відповідь», збережено авторів та URL обох постів, ідентифікатори, дати, ліцензію і опис змін. Опублікований похідний корпус поширюється за CC BY-SA 4.0.
- Відбір: створення обох постів у період {stats['from_date']}–{stats['to_date']}; оцінка питання ≥ {stats['minimum_question_score']}; підтверджена ліцензія; відомі автори.
- Дата формування: {stats['generated_utc']} UTC; джерело динамічне, версії постів можуть змінюватися.

## Обсяг і підготовка
| Показник | Значення |
|---|---:|
| Цільова кількість пар | {stats['target_documents']} |
| Пар до очищення | {stats['raw_documents']} |
| Після очищення | {stats['clean_documents']} |
| Видалено | {stats['removed_documents']} |
| Кількість чанків | {stats['chunks']} |
| Середня кількість слів у чанку | {stats['mean_chunk_words']:.2f} |
| Мінімум / максимум слів | {stats['min_chunk_words']} / {stats['max_chunk_words']} |
| Номінальний розмір / перекриття | {stats['chunk_size_words']} / {stats['overlap_words']} слів |
| Розмір chunks.jsonl | {stats['chunks_bytes']} байтів |

Очищення: UTF-8, Unicode NFC, видалення HTML, нормалізація пробілів, вилучення пар з порожньою половиною або текстом менш як 100 символів. Чанки мають порядковий номер (від 0), стабільний глобальний ID, doc_id і межі слів. Кінцевий фрагмент може бути коротшим. Частоти рахуються один раз на очищеному корпусі, без подвійного підрахунку перекриття; враховано англійські слова, включно зі службовими.

## Топ-20 слів
| № | Слово | Частота |
|---:|---|---:|
{top}

## Обмеження
- Матеріал створений спільнотою, не є рецензованим; прийнята відповідь не гарантує правильності.
- Вибір позитивно оцінених запитань і лише прийнятих відповідей створює відбіркове зміщення.
- Корпус англомовний; HTML, візуальні матеріали та частина форматування втрачаються.
- Фіксовані словесні межі не гарантують семантичної цілісності чи відповідності ліміту токенізатора; перевірка перед ембедингами у ЛБ 3.
- Випадкова вибірка 10 очищених документів з seed 42 підготовлена в review_sample.jsonl. Ручні спостереження фіксуються окремо у звіті після перевірки.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def process(raw, cfg, target, extra, root=ROOT):
    docs = [d for r in raw if (d := clean_document(r)) is not None]
    if len(docs) < 500:
        raise RuntimeError(f"Only {len(docs)} documents after cleaning; minimum is 500. Do not submit. Inspect logs.")
    size, overlap = cfg["chunking"]["size_words"], cfg["chunking"]["overlap_words"]
    chunks = [ch for d in docs for ch in chunk_document(d, size, overlap)]
    counts = [c["word_count"] for c in chunks]
    freq = collections.Counter(w.lower() for d in docs for w in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", d["text"]))
    clean_path, chunk_path = root / "data/processed/documents.jsonl", root / "data/processed/chunks.jsonl"
    write_jsonl(clean_path, docs)
    write_jsonl(chunk_path, chunks)
    if chunk_path.stat().st_size > 100_000_000 or clean_path.stat().st_size > 100_000_000:
        raise RuntimeError("Processed file is too large for GitHub; use external storage or Git LFS.")
    report = root / "reports/lab-2"
    review = random.Random(42).sample(docs, 10)
    write_jsonl(report / "review_sample.jsonl", review)
    # Full text of the ten random originals for the required manual review.
    review_txt = "\n\n".join(f"=== {i}. {d['doc_id']} | {d['title']} ===\n{d['question_url']}\n{d['answer_url']}\n{d['text']}"
                                for i, d in enumerate(review, 1))
    (report / "review_sample.txt").write_text(review_txt + "\n", encoding="utf-8")
    stats = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "source": "Astronomy Stack Exchange", "license": LICENSE,
        "target_documents": target, "from_date": cfg["corpus"]["from_date"], "to_date": cfg["corpus"]["to_date"],
        "minimum_question_score": cfg["corpus"]["minimum_question_score"],
        "raw_documents": len(raw), "clean_documents": len(docs), "removed_documents": len(raw)-len(docs),
        "chunks": len(chunks), "mean_chunk_words": statistics.mean(counts),
        "min_chunk_words": min(counts), "max_chunk_words": max(counts),
        "chunk_size_words": size, "overlap_words": overlap, "overlap_percent": overlap/size*100,
        "chunks_bytes": chunk_path.stat().st_size, "documents_bytes": clean_path.stat().st_size,
        "top_words": freq.most_common(20), "review_seed": 42, "review_doc_ids": [d["doc_id"] for d in review],
        **extra
    }
    write_json(report / "statistics.json", stats)
    data_card(stats, report / "data-card.md")
    (root / "data/processed/LICENSE.md").write_text(
        "# Corpus license\n\nAstronomy Stack Exchange user content, CC BY-SA 4.0: " + LICENSE_URL +
        "\n\nAttribution, source URLs and transformation details are in each JSONL record. "
        "This license covers the derived textual corpus, not the application code.\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("Lab 2 artifacts generated. Review reports/lab-2/review_sample.txt before final submission.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", type=int)
    p.add_argument("--minimum-score", type=int)
    p.add_argument("--offline", action="store_true", help="Reprocess locally saved raw corpus")
    args = p.parse_args()
    cfg = json.loads((ROOT / "config/settings.json").read_text(encoding="utf-8"))
    if args.minimum_score is not None:
        cfg["corpus"]["minimum_question_score"] = args.minimum_score
    target = args.target or cfg["corpus"]["target_documents"]
    if not 500 <= target <= 10_000:
        p.error("--target must be between 500 and 10000")
    raw_path = ROOT / "data/raw/pairs.jsonl"
    if args.offline:
        raw = read_jsonl(raw_path)
        old_stats = ROOT / "reports/lab-2/statistics.json"
        extra = {"source_mode": "offline"}
        if old_stats.exists():
            old = json.loads(old_stats.read_text(encoding="utf-8"))
            for key in ("questions_scanned", "api_live_requests", "api_cached_requests", "api_quota_remaining"):
                if key in old:
                    extra[key] = old[key]
        raw = raw[:target]
    else:
        api = StackAPI(cfg["corpus"]["api_base"], ROOT / "data/raw/cache")
        raw, extra = fetch_corpus(cfg, target, api, raw_path)
        extra["source_mode"] = "api"
    process(raw, cfg, target, extra)


if __name__ == "__main__":
    main()
