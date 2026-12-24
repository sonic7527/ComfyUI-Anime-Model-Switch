"""替每位畫師畫一張參考圖，放進 web/ref/，「挑畫師」視窗就會顯示。ComfyUI 要先開著。
用法：python 產生參考圖.py [畫師,畫師]   不給名字＝全部（已有的跳過，中斷可接著跑）
      python 產生參考圖.py --url http://127.0.0.1:8188"""
import importlib.util, io, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image

H = Path(__file__).parent
REF = H / "web" / "ref"
args = sys.argv[1:]
URL = "http://127.0.0.1:8188"
if "--url" in args:
    i = args.index("--url"); URL = args[i + 1].rstrip("/"); del args[i:i + 2]
spec = importlib.util.spec_from_file_location("node", H / "__init__.py")
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)

def graph(artist):
    p, n = M.build(M.EXAMPLE, [artist], list(M.COUNTS)[0], "半身", list(M.LIGHTS)[0], "", "", "", list(M.STYLES)[0])
    return {"1": {"class_type": "AnimeModelSwitch", "inputs": {"模型": M.ANIMA}},
            "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": p}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": n}},
            "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 672, "height": 896, "batch_size": 1}},
            "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0], "seed": 2468,
                  "steps": 20, "cfg": ["1", 5], "sampler_name": ["1", 6], "scheduler": ["1", 7], "denoise": 1.0}},
            "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
            "7": {"class_type": "PreviewImage", "inputs": {"images": ["6", 0]}}}

def get(path):
    return urllib.request.urlopen(URL + path, timeout=60).read()

data = json.loads((H / "web/artists.json").read_text(encoding="utf-8"))
known = {a["n"]: a for a in data}
for name in (args[0].split(",") if args else M.ARTISTS):
    out = REF / f"{M.slug(name)}_1.jpg"
    if not out.exists():
        req = urllib.request.Request(URL + "/prompt", json.dumps({"prompt": graph(name)}).encode(), {"Content-Type": "application/json"})
        pid = json.loads(urllib.request.urlopen(req).read())["prompt_id"]
        while pid not in (h := json.loads(get("/history/" + pid))):
            time.sleep(0.5)
        images = h[pid]["outputs"].get("7", {}).get("images")
        if not images:
            print("失敗", name, h[pid]["status"]); continue
        q = urllib.parse.urlencode({k: images[0][k] for k in ("filename", "subfolder", "type")})
        Image.open(io.BytesIO(get("/view?" + q))).convert("RGB").resize((384, 512), Image.LANCZOS).save(out, quality=86)
        print("完成", name, flush=True)
    known.setdefault(name, dict(n=name, s=M.slug(name), g="未分類", d="", r=0, r3=0, v=""))["r"] = 1
    (H / "web/artists.json").write_text(json.dumps(list(known.values()), ensure_ascii=False, indent=0), encoding="utf-8")
