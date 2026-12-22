# WildlifeVision AI
Wildlife dataset engineering and QA workbench for camera-trap data (LILA BC Biome Health – Maasai Mara 2018 workflow):
dataset explorer, reproducible sampling, duplicate detection, bounding-box verification, QA checks, COCO/CSV export,
CVAT import/export, and AI species identification.
Live demo: https://wildlifevision-ai.onrender.com/ (Hosted on a free plan: the first visit after a quiet period can take 30–60 seconds to wake up.)
![WildlifeVision-AI](screenshot3.png)
On startup the server downloads the **real** LILA BC *Biome Health Project Maasai Mara 2018* COCO Camera Traps metadata
(37,075 images, image-level labels) and serves it to the app; Review shows the real photos streamed from LILA's public
storage. No synthetic data. Override sources with `LILA_METADATA_URL` / `LILA_IMAGE_BASE`. *Load from file* is a fallback.

## Run locally
    pip install -r requirements.txt
    export GEMINI_API_KEY=your-ai-studio-key   # free key from aistudio.google.com/apikey; only for AI buttons
    export APP_ACCESS_CODE=choose-a-secret   # optional, recommended on a public URL
    uvicorn server:app --reload              # http://localhost:8000

## Deploy on Render
1. Push this folder to GitHub.
2. Render → New → Blueprint (uses `render.yaml`), or New → Web Service with
   build `pip install -r requirements.txt` and start `uvicorn server:app --host 0.0.0.0 --port $PORT`.
3. Set `GEMINI_API_KEY` (and `APP_ACCESS_CODE`) in the service's Environment tab.
Without a key the whole app still works except the AI buttons.

## Reproducible sampling in Python
    python tools/wv_sample.py metadata.json --seed wv-2018 --n 200 --cap 15 --gap 2
Produces the same manifest hash as the web app for the same inputs.

## Notes
- AI trials: each visitor gets `FREE_TRIALS` (default 3) free AI analyses per day; after that the `APP_ACCESS_CODE` is required. `DAILY_CAP` (default 150) limits total AI calls per day. Counters live in server memory and reset on restart.
- AI identification uses Google Gemini (`GEMINI_MODEL`, default `gemini-2.5-flash`) through a free Google AI Studio key; free-tier rate limits apply.
- Image-level labels (source metadata) are kept separate from object-level boxes; only *verified* images enter the COCO export.
- AI boxes are proposals (`attributes.source = "ai"`) and need human verification.
- Review progress is stored in the browser (localStorage).
