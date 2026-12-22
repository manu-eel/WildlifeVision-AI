"""WildlifeVision AI - static site + real LILA metadata API + Gemini vision proxy."""
import base64, gzip, json, os, re, threading, time
from collections import defaultdict
import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles

META_URL = os.getenv("LILA_METADATA_URL", "https://lilawildlife.blob.core.windows.net/lila-wildlife/biome-health-project-maasai-mara-2018/biome-health-project-maasai-mara-2018.json")
IMG_BASE = os.getenv("LILA_IMAGE_BASE", "https://storage.googleapis.com/public-datasets-lila/biome-health-project-maasai-mara-2018/")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
CODE = os.getenv("APP_ACCESS_CODE", "")
FREE = int(os.getenv("FREE_TRIALS", "3"))
CAP = int(os.getenv("DAILY_CAP", "150"))
MAX_BYTES = 8 * 1024 * 1024
PROMPT = ("You are a camera-trap wildlife expert. The image is a camera-trap frame from the Maasai Mara, Kenya. "
  "Detect EVERY animal, bird, person or vehicle, not only common species. Return ONLY JSON: {\"empty\":boolean,"
  "\"detections\":[{\"species\":the most specific common name you can justify, e.g. African elephant, African buffalo, "
  "plains zebra, wildebeest, giraffe, impala, topi, Thomson's gazelle, spotted hyena, lion, leopard, cheetah, jackal, "
  "warthog, ostrich, hare, cattle, human, vehicle; if unsure use a broader name such as antelope, bird or unknown animal,"
  "\"confidence\":0-1,\"box_2d\":[ymin,xmin,ymax,xmax] normalized to 0-1000}],\"note\":short string}. Be conservative: "
  "lower the confidence for blurry, partial, distant or night-time animals, and never guess a species you cannot see.")
LOC = ("location", "site", "station", "camera", "location_id", "site_id", "camera_id")
TIM = ("datetime", "date_captured", "timestamp", "datetime_taken", "date_time", "time", "date")
def pick(d, keys):
    for k in keys:
        if d.get(k) not in (None, ""): return d[k]
app = FastAPI(title="WildlifeVision AI")
used, state = defaultdict(int), {"day": "", "total": 0}
DATA = {"status": "idle", "error": "", "gz": b"", "at": 0.0}

def build():
    DATA.update(status="loading", error="", at=time.time())
    try:
        with httpx.stream("GET", META_URL, timeout=180, follow_redirects=True) as r:
            r.raise_for_status(); raw = b"".join(r.iter_bytes())
        j = json.loads(raw); del raw
        cats = j["categories"]; idx = {c["id"]: i for i, c in enumerate(cats)}
        lab, aux = defaultdict(list), {}
        for a in j.get("annotations", []):
            ci, iid = idx.get(a.get("category_id")), a.get("image_id")
            if ci is not None and ci not in lab[iid]: lab[iid].append(ci)
            aux.setdefault(iid, (pick(a, LOC), pick(a, TIM)))
        def row(i):
            al, at = aux.get(i["id"], (None, None))
            return [i["id"], i["file_name"], str(pick(i, LOC) or al or "NA"), str(pick(i, TIM) or at or ""), lab.get(i["id"], [])]
        rows = [row(i) for i in j["images"]]
        payload = {"source": META_URL, "imageBase": IMG_BASE, "categories": [c["name"] for c in cats], "images": rows,
                   "imageFields": sorted(j["images"][0].keys()), "annFields": sorted(j["annotations"][0].keys()) if j.get("annotations") else []}
        DATA.update(gz=gzip.compress(json.dumps(payload, separators=(",", ":")).encode()), status="ready")
    except Exception as e:
        DATA.update(status="error", error=f"{type(e).__name__}: {str(e)[:150]}")

@app.on_event("startup")
def start(): threading.Thread(target=build, daemon=True).start()

@app.get("/healthz")
def health(): return {"ok": True, "dataset": DATA["status"]}

@app.get("/api/dataset")
def dataset():
    if DATA["status"] == "error" and time.time() - DATA["at"] > 30:
        threading.Thread(target=build, daemon=True).start()
    if DATA["status"] == "ready":
        return Response(DATA["gz"], media_type="application/json", headers={"Content-Encoding": "gzip", "Cache-Control": "public, max-age=3600"})
    if DATA["status"] == "error": raise HTTPException(502, DATA["error"])
    raise HTTPException(503, "Dataset is loading", headers={"Retry-After": "3"})

def roll():
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if state["day"] != today: used.clear(); state.update(day=today, total=0)

def to_bbox(b):
    y0, x0, y1, x1 = [max(0.0, min(1000.0, float(v))) / 1000 for v in b]
    return [x0, y0, max(0.0, x1 - x0), max(0.0, y1 - y0)]

MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}

@app.post("/api/identify")
def identify(request: Request, file: UploadFile | None = File(None), url: str = Form(""), x_access_code: str = Header(default="")):
    roll()
    ip = (request.headers.get("x-forwarded-for") or request.client.host or "?").split(",")[0].strip()
    vip = bool(CODE) and x_access_code == CODE
    if state["total"] >= CAP: raise HTTPException(429, "Daily demo capacity reached. Please try again tomorrow.")
    if not vip and used[ip] >= FREE:
        raise HTTPException(401, f"You have used your {FREE} free AI analyses for today. Enter the access code from the author to continue.")
    key = os.getenv("GEMINI_API_KEY")
    if not key: raise HTTPException(500, "GEMINI_API_KEY is not set on the server")
    if url:  # only LILA's public image bucket is allowed
        if not url.startswith(IMG_BASE) or ".." in url[len(IMG_BASE):]: raise HTTPException(400, "Image URL not allowed")
        try: ir = httpx.get(url, timeout=60, follow_redirects=False)
        except httpx.HTTPError: raise HTTPException(504, "Could not download the image")
        if ir.status_code != 200: raise HTTPException(502, "Image download failed")
        data, mt = ir.content, MIME.get(url.rsplit(".", 1)[-1].lower())
    elif file:
        data, mt = file.file.read(MAX_BYTES + 1), file.content_type
    else: raise HTTPException(400, "Send a file or url")
    if len(data) > MAX_BYTES: raise HTTPException(413, "Image larger than 8 MB")
    if mt not in MIME.values(): raise HTTPException(415, "Use JPEG, PNG or WebP")
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": mt, "data": base64.b64encode(data).decode()}}, {"text": PROMPT}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    try:
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                       headers={"x-goog-api-key": key}, json=body, timeout=90)
    except httpx.HTTPError: raise HTTPException(504, "Could not reach the Gemini API")
    if r.status_code == 429: raise HTTPException(429, "Free-tier rate limit reached; wait a minute and retry")
    if r.status_code != 200: raise HTTPException(502, f"Gemini error {r.status_code}: {r.text[:200]}")
    try:
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        out = json.loads(re.sub(r"^```(?:json)?|```$", "", txt.strip()).strip())
        dets = [{"species": str(d.get("species", "other")), "confidence": float(d.get("confidence", 0.5)), "bbox": to_bbox(d["box_2d"])}
                for d in out.get("detections", []) if isinstance(d.get("box_2d"), list) and len(d["box_2d"]) == 4]
        state["total"] += 1
        if not vip: used[ip] += 1
        return {"empty": bool(out.get("empty", not dets)), "detections": dets, "note": str(out.get("note", ""))}
    except Exception: raise HTTPException(502, "The model returned no usable result (image may have been blocked)")

app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "public"), html=True), name="site")
