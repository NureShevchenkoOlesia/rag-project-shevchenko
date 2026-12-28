"""Lab 1 scaffold check, without external services or data."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = json.loads((root / "config/settings.json").read_text(encoding="utf-8"))
for folder in ("ingestion", "embeddings", "retrieval", "generation", "evaluation"):
    if not (root / "src" / folder / "__init__.py").is_file():
        raise SystemExit(f"Missing module: {folder}")
if not 500 <= settings["corpus"]["target_documents"] <= 10000:
    raise SystemExit("Corpus size outside lab requirements")
print(f"{settings['project']} — {settings['stage']}")
print("Project structure and configuration: OK")
print("Retrieval and generation are planned for labs 2–5.")
