#!/usr/bin/env python3
"""WildlifeVision AI - reproducible sampler (matches the web app byte-for-byte).
Usage: python wv_sample.py metadata.json --seed wv-2018 --n 200 --cap 15 --gap 2 [--keep-dups]
Input: COCO Camera Traps JSON (images/annotations/categories) with image-level labels."""
import argparse, hashlib, json, re
from datetime import datetime

SP = ["elephant", "buffalo", "zebra", "wildebeest", "giraffe"]
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()

def ts(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "")).timestamp() * 1000
    except Exception: return 0

ap = argparse.ArgumentParser()
ap.add_argument("meta"); ap.add_argument("--seed", default="wv-2018")
ap.add_argument("--n", type=int, default=200); ap.add_argument("--cap", type=int, default=15)
ap.add_argument("--gap", type=float, default=2); ap.add_argument("--keep-dups", action="store_true")
ap.add_argument("--out", default="sample_manifest.json")
a = ap.parse_args()

j = json.load(open(a.meta))
cat = {c["id"]: c["name"] for c in j["categories"]}
lab = {}
for x in j.get("annotations", []):
    n = cat.get(x["category_id"])
    if n and n not in lab.setdefault(x["image_id"], []): lab[x["image_id"]].append(n)
rows = []
for i in j["images"]:
    al = lab.get(i["id"], ["empty"])
    rows.append(dict(id=str(i["id"]), loc=str(i.get("location") or "NA"), t=ts(i.get("datetime", "")),
                     sp=al[0], hash=i.get("md5") or i.get("hash") or "",
                     T=[k for k in SP if any(re.search(k, n, re.I) for n in al)]))
dups, seen = {}, {}
for r in rows:
    if r["hash"]:
        if r["hash"] in seen: dups[r["id"]] = "exact"
        else: seen[r["hash"]] = r["id"]
anchor = None
for r in sorted(rows, key=lambda r: (r["loc"], r["t"])):
    if anchor and anchor["loc"] == r["loc"] and anchor["sp"] == r["sp"] and r["sp"] not in ("empty", "blank") and r["t"] > 0 and anchor["t"] > 0 \
       and r["t"] - anchor["t"] <= a.gap * 1000:
        dups.setdefault(r["id"], "near")
    else: anchor = r
out = []
for k in SP:
    pool = [r for r in rows if k in r["T"] and (a.keep_dups or r["id"] not in dups)]
    pool.sort(key=lambda r: sha(f"{a.seed}:{r['id']}"))
    lc, n = {}, 0
    for r in pool:
        if n >= a.n: break
        if r["loc"] != "NA" and lc.get(r["loc"], 0) >= a.cap: continue
        lc[r["loc"]] = lc.get(r["loc"], 0) + 1; out.append({"id": r["id"], "k": k}); n += 1
h = sha("|".join(f"{o['id']}:{o['k']}" for o in out))
json.dump({"seed": a.seed, "n": a.n, "cap": a.cap, "gap": a.gap, "hash": h, "items": out}, open(a.out, "w"))
print(len(out), "images sampled; manifest hash", h)
