# 🦒 WildlifeVision AI

**A wildlife dataset engineering and quality-assurance workbench for camera-trap computer vision.**
It turns image-level species labels from the real *Biome Health Project Maasai Mara 2018* dataset (37,075 camera-trap images, LILA BC) into reproducible, human-verified, bounding-box training data for five target species: **African elephant, African buffalo, plains zebra, wildebeest and giraffe**.

Live demo: (https://wildlifevision-ai.onrender.com/)
![WildlifeVision-AI](screenshot3.png)
## Features
| Area | What it does |
|---|---|
| **Dashboard** | Hero view with a random real frame, species cards, target-species share, label distribution, review pipeline, metadata health check, ranger XP and rank. |
| **Explorer** | Filter all 37,075 records by label, location, duplicate flag and review status. |
| **Sampling** | Reproducible stratified sampling: SHA-256(`seed:image_id`) ordering, per-location cap, optional duplicate exclusion, manifest hash for traceability. |
| **Duplicates** | Exact (hash field) and near-duplicate bursts (same location and label within an adjustable time window), when the metadata has timestamps. |
| **Review** | Manual bounding-box verification on the real photo. Statuses: pending, in_review, verified, rejected, no_object. Keyboard shortcuts: `1-5` species, `V` verify, `N` no animal, `R` reject, `U` undo. |
| **AI assist** | Gemini vision pre-labels boxes and identifies species in any uploaded camera-trap image, including animals outside the five targets. AI boxes are proposals and carry `source = "ai"` until a human verifies them. |
| **QA** | Dataset validation: unique IDs, no flagged duplicates in the sample, verified images have boxes, box geometry, box class vs image label, reviewer and timestamp present, class balance, review backlog. |
| **Export** | COCO (verified images only), CVAT task file, CSV image table, sample manifest. CVAT COCO re-import supported. |
| **Safari Quiz** | A game on real frames with streaks and XP, to make labelling quality tangible. |

**Image-level label vs object-level annotation:** LILA provides labels saying a species is somewhere in the frame. Bounding boxes exist only after manual verification here (or CVAT import), and only *verified* images enter the object-level COCO export, which keeps the original label as `image_level_label`.

## Architecture
- `public/index.html` is a single-page React app (React 18 + Tailwind via CDN, no build step).
- `server.py` is a FastAPI service that (1) downloads the official LILA metadata at startup and serves it compressed at `/api/dataset`, (2) proxies AI requests to Google Gemini at `/api/identify` so your API key never reaches the browser, and (3) serves the app.
- `tools/wv_sample.py` reproduces the app's sampling from the command line and gives the same manifest hash.
- Photos stream directly from LILA's public storage.

## Run locally
```bash
pip install -r requirements.txt
export GEMINI_API_KEY=your-ai-studio-key     # free key from aistudio.google.com/apikey (AI buttons only)
export APP_ACCESS_CODE=choose-a-secret       # optional, lifts the free-trial limit for you
uvicorn server:app --reload                  # http://localhost:8000
```

## Deploy on Render (free plan)
1. Push this repo to GitHub (`index.html` must be inside `public/`).
2. Render: New → Web Service → select the repo. Build `pip install -r requirements.txt`, start `uvicorn server:app --host 0.0.0.0 --port $PORT`.
3. Add environment variables below and deploy. The free plan sleeps when idle; the first visit can take about a minute while the metadata loads.

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Google AI Studio key for AI features | none (AI buttons show an error) |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `APP_ACCESS_CODE` | Secret that removes the free-trial limit | none |
| `FREE_TRIALS` | Free AI analyses per visitor per day | `3` |
| `DAILY_CAP` | Total AI analyses per day | `150` |
| `PYTHON_VERSION` | Python version on Render | set `3.12.7` |
| `LILA_METADATA_URL`, `LILA_IMAGE_BASE` | Override data sources | LILA's public files |

## Reproducible sampling in Python
```bash
python tools/wv_sample.py metadata.json --seed wv-2018 --n 200 --cap 15 --gap 2
```

## Data
Biome Health Project Maasai Mara 2018, hosted by LILA BC (Labeled Information Library of Alexandria: Biology and Conservation), license CDLA-Permissive-1.0. See the [dataset page](https://lila.science/datasets/biome-health-project-maasai-mara) for the required citation.

## License
The code in this repository is released under the [MIT License](LICENSE). The dataset is **not** included in the repository and is not covered by this license: it remains under CDLA-Permissive-1.0 from LILA BC (see Data above). AI features use the Google Gemini API and are subject to Google's terms.

## Limitations
- AI species names and boxes are approximate and must be human-verified; the model is a general vision model, not trained on this dataset.
- Duplicate and activity features depend on the metadata containing capture times; the Dashboard health check shows what the data actually has.
- Review progress and XP are stored in the visitor's browser (localStorage), not on the server.
- AI usage counters live in server memory and reset on restart.
- This tool prepares and audits training data; it does not train a model.
