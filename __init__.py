"""2D 動畫出圖節點：只寫人物內容，品質詞、人數、畫師、鏡頭、光線自動照各模型的順序排好；「選模型」一個開關換掉模型、公版和取樣設定。
多位畫師一次填好會輸出清單，ComfyUI 會一位一張依序跑完。挑畫師視窗在 web/picker.js。名單改 畫師名單.txt（一行一位，# 開頭是分隔）後重開 ComfyUI。"""
import re
from pathlib import Path

HERE = Path(__file__).parent
NONE = "不加畫師"
# 12/24 對照測試：不寫這兩樣，畫風弱的畫師會變成同一張半寫實臉。反寫實詞取自 Work-Fisher 的工作流
STYLES = {"2D 插畫（畫師風格明顯）": ("This is an anime illustration.", "3d, realistic, photorealistic, lips, nose"), "不指定（偏半寫實）": ("", "")}

def load_artists():
    out = []
    for line in (HERE / "畫師名單.txt").read_text(encoding="utf-8-sig").splitlines():
        n = line.strip().lstrip("@")
        if n and not n.startswith("#") and n not in out:
            out.append(n)
    return out

ARTISTS = load_artists()
QUALITY = "masterpiece, best quality, score_9, score_8, newest, year 2025, highres, safe"
NEGATIVE = ("worst quality, low quality, score_1, score_2, score_3, artist name, signature, watermark, text, blurry, jpeg artifacts, "
            "chromatic aberration, chibi, multiple views, zoom layer, bad hands, extra fingers, nsfw, nude")
XL_NEG = ("bad quality, worst quality, worst detail, lowres, sketch, censor, signature, watermark, text, jpeg artifacts, bad anatomy, bad hands, extra fingers, "
          "multiple views, nsfw, nude")
# 每個模型的公版與設定（照作者說明頁，2026-12-24）。加新模型＝加一段，重開 ComfyUI。
# 檔＝主模型檔名（可列多個別名，放在哪個子資料夾都找得到）；整包＝True 表示主模型檔裡已含文字編碼器和 VAE；畫師＝標籤寫法；句子＝False 只送第一行標籤（ill 系列吃標籤，長句子會沖淡）；品質在後＝品質詞放標籤後面
MODELS = {
    "Anima 基礎版（畫師最多、聽得懂句子）": dict(檔=("anima-base-v1.0.safetensors",), 整包=False, 畫師="@{}", 句子=True, 開頭=QUALITY, 不要=NEGATIVE, 步數=30, cfg=4.0, 取樣="er_sde", 排程="simple"),
    "WAI-ANIMA（Anima 改良版）": dict(檔=("WAI-ANIMA1.safetensors",), 整包=False, 畫師="@{}", 句子=True, 開頭="masterpiece, best quality, score_7, safe",
        不要=NEGATIVE + ", lowres, censor", 步數=30, cfg=4.5, 取樣="euler_ancestral", 排程="normal"),
    "WAI-illustrious（ill）": dict(檔=("WAI-illustrious-v17.safetensors", "WAI-Nsfw-Illustrious-17.safetensors"), 整包=True, 畫師="{}", 句子=False, 開頭="masterpiece, best quality, amazing quality, general", 不要=XL_NEG, 步數=30, cfg=6.0, 取樣="euler_ancestral", 排程="normal"),
    "Hassaku XL（ill，公開作品要標模型名）": dict(檔=("hassakuXL-v3.4.safetensors", "hassakuV3_4.safetensors"), 整包=True, 畫師="{}", 句子=False, 品質在後=True, 開頭="masterpiece, best quality", 不要=XL_NEG, 步數=30, cfg=6.0, 取樣="euler_ancestral", 排程="normal"),
    "JANKU（ill）": dict(檔=("JANKU-v7.77.safetensors", "JANKU v7.777.safetensors"), 整包=True, 畫師="by {}", 句子=False, 開頭="masterpiece, best quality, amazing quality, newest, general", 不要=XL_NEG, 步數=30, cfg=5.0, 取樣="euler_ancestral", 排程="simple"),
}
ANIMA = next(iter(MODELS))
EXAMPLE = """adult woman, long hair, black hair, brown eyes, light smile, slender, medium breasts, white shirt, grey jacket, office
A calm, confident woman in her late twenties with glossy straight black hair and clear brown eyes. She wears a fitted white shirt under an open grey jacket. She stands in a bright modern office."""
SHOTS = {
    "不指定（我自己寫）": ("", ""),
    "半身": ("upper body, looking at viewer", "Half-length portrait at eye level."),
    "膝蓋以上": ("cowboy shot, looking at viewer", "Framed from the knees up."),
    "全身": ("full body, standing", "Full-length view from head to shoes."),
    "臉部特寫": ("portrait, close-up, looking at viewer", "Close-up portrait of the face."),
}
LIGHTS = {
    "不指定（我自己寫）": ("", "", ""),
    "正面柔光（臉亮）": ("bright, soft lighting, depth of field, blurry background",
                "Soft light from the front lights the face evenly, and the background is softly blurred.", "dark, backlighting, shaded face"),
    "左上柔光（立體感）": ("soft lighting, depth of field, blurry background",
                 "Soft light from the upper left gives gentle shading and volume.", "flat shading, backlighting, shaded face"),
    "夕陽": ("sunset, golden hour, warm lighting", "Warm low sunset light falls across the face from the side.", "shaded face"),
    "夜晚燈光": ("night, city lights, depth of field", "At night, a warm lamp nearby lights the face clearly.", "shaded face"),
}
COUNTS = {"自動（看我寫的，沒寫就 1 女）": None, "1 女": "1girl, solo", "1 男": "1boy, solo", "2 女": "2girls", "2 男": "2boys", "1 男 1 女": "1boy, 1girl", "沒有人（風景）": "no humans, scenery"}
COUNT_RE = re.compile(r"(\d\+?(girl|boy|other)s?|solo|no humans|multiple (girls|boys))$")
ARTIST_RE = re.compile(r"\(?@(?:\\[()]|\([^()\n]*\)|\.(?=\S)|[^,.\n()\\])+(?::[\d.]+)?\)?[ ]*[,.]?[ ]*")

def slug(name):
    """畫師名轉成可以當檔名的字"""
    return re.sub(r'[\\/:*?"<>|%]', "", name).strip(" .")

def tag(name, fmt="@{}"):
    """括號不加反斜線會被 ComfyUI 當成加權符號吃掉"""
    return fmt.format(re.sub(r"\\?([()])", r"\\\1", name.strip().lstrip("@")))

def split_user(text, quality):
    """拿掉使用者文字裡重複的品質詞、人數、舊畫師標籤，回傳（人數標籤, 標籤段, 句子段）"""
    text = ARTIST_RE.sub("", text.strip().replace("，", ", "))
    first, _, rest = text.partition("\n")
    known = {t.strip().lower() for t in quality.split(",")}
    counts, keep = [], []
    for t in first.split(","):
        low = t.strip().rstrip(".").lower()
        if COUNT_RE.match(low):
            counts.append(low)
        elif low and low not in known:
            keep.append(t.strip())
    return ", ".join(dict.fromkeys(counts)), ", ".join(keep).rstrip(" .,"), rest.strip()

def build(text, artists, count, shot, light, quality, negative, extra_neg, style="不指定（偏半寫實）", model=ANIMA, from_image=False):
    """quality、negative 空白或還是 Anima 的預設，就用該模型自己的公版；from_image＝提示詞是看圖反推來的"""
    m = MODELS[model]
    quality = m["開頭"] if quality.strip() in ("", QUALITY) else quality
    negative = m["不要"] if negative.strip() in ("", NEGATIVE) else negative
    found, tags, prose = split_user(text, quality)
    who = COUNTS[count] or found or "1girl, solo"
    st, sn = SHOTS[shot]
    lt, ln, lneg = LIGHTS.get(light, ("", "", ""))
    yn, yneg = STYLES[style]
    q = quality.strip(" ,\n")
    head = [who, *[tag(a, m["畫師"]) for a in artists], tags or prose, st, lt]
    head = [*head, q] if m.get("品質在後") else [q, *head]
    body = " ".join(x for x in (yn, prose, sn, ln) if x) if m["句子"] and tags else " ".join(x for x in (yn, sn, ln) if x) if m["句子"] else ""
    if from_image and not m["句子"]:  # 標籤詞庫沒有酒紅、墨綠這類細顏色，反推時補前兩句給只吃標籤的模型
        body = " ".join(re.split(r"(?<=[.!?])\s+", prose)[:2])
    pos = ", ".join(x for x in head if x) + "." + ("\n" + body if body else "")
    neg = ", ".join(x for x in (negative.strip(" ,\n"), yneg, lneg, "flat chest" if "girl" in who else "", extra_neg.strip(" ,\n")) if x)
    want = {t.strip().lower() for t in tags.split(",")} - {"nsfw", "nude"}  # 自己要的東西不要又放進「不要」
    neg = ", ".join(t.strip() for t in neg.split(",") if t.strip() and t.strip().lower() not in want)
    return pos, neg

class AnimaArtistPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "我的提示詞": ("STRING", {"multiline": True, "default": EXAMPLE, "tooltip": "第一行寫標籤（用逗號隔開），第二行起寫英文句子。品質詞、人數、畫師都不用寫。"}),
            "人數": (list(COUNTS),),
            "鏡頭": (list(SHOTS), {"default": "半身"}),
            "光線": (list(LIGHTS), {"default": list(LIGHTS)[0]}),
            "另外不要的東西": ("STRING", {"multiline": True, "default": "", "placeholder": "另外不要的東西（英文，可空白）"}),
            "公版開頭": ("STRING", {"multiline": True, "default": "", "placeholder": "公版開頭：空白＝自動用所選模型的公版；想自己寫才填"}),
            "公版不要的東西": ("STRING", {"multiline": True, "default": "", "placeholder": "公版不要的東西：空白＝自動用所選模型的公版"}),
            "畫師名單": ("STRING", {"multiline": True, "default": ARTISTS[0], "placeholder": "按下面的「挑畫師」選，或自己打：一行一位，一位出一張", "tooltip": "一行一位＝一位出一張；同一行用 + 連起來＝混在同一張；空白＝不加畫師"}),
        }, "optional": {
            "畫面類型": (list(STYLES), {"tooltip": "2D 插畫：畫風最清楚。不指定：會往半寫實 3D 臉靠"}),
            "模型設定": ("MODEL_PRESET", {"tooltip": "接「選模型」節點；沒接就當作 Anima 基礎版"}),
            "反推提示詞": ("STRING", {"forceInput": True, "tooltip": "接「圖片用途」節點；有內容時會代替左邊寫的提示詞"}),
        }}

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("提示詞", "不要的東西", "存檔名稱")
    OUTPUT_IS_LIST = (True, True, True)
    FUNCTION = "run"
    CATEGORY = "2D 動畫出圖"

    def run(self, 我的提示詞, 人數, 鏡頭, 光線, 另外不要的東西, 公版開頭, 公版不要的東西, 畫師名單, 畫面類型=list(STYLES)[0], 模型設定=ANIMA, 反推提示詞=""):
        from_image = bool(反推提示詞.strip())
        我的提示詞 = 反推提示詞.strip() or 我的提示詞
        rows = [[a.strip().lstrip("@") for a in r.split("+") if a.strip()] for r in 畫師名單.splitlines() if r.strip()] or [[]]
        pos, neg, names = [], [], []
        for r in rows:
            p, n = build(我的提示詞, r, 人數, 鏡頭, 光線, 公版開頭, 公版不要的東西, 另外不要的東西, 畫面類型, 模型設定, from_image)
            pos.append(p); neg.append(n)
            names.append(f"2D出圖/{re.split('[（ ]', 模型設定)[0]}/" + (slug("+".join(r)) or NONE))
        return pos, neg, names

try:
    from comfy.samplers import KSampler as _K
    SAMPLER_T, SCHED_T = _K.SAMPLERS, _K.SCHEDULERS
except ImportError:  # 在 ComfyUI 外面被小工具載入
    SAMPLER_T = SCHED_T = "COMBO"

class AnimeModelSwitch:
    """選一個模型，主模型、文字編碼器、VAE、取樣設定、公版提示詞一起換"""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"模型": (list(MODELS),)}}

    RETURN_TYPES = ("MODEL", "CLIP", "VAE", "MODEL_PRESET", "INT", "FLOAT", SAMPLER_T, SCHED_T)
    RETURN_NAMES = ("模型", "文字編碼器", "VAE", "模型設定", "步數", "CFG", "取樣器", "排程")
    FUNCTION = "run"
    CATEGORY = "2D 動畫出圖"

    def run(self, 模型):
        import folder_paths, nodes
        m = MODELS[模型]
        kind = "checkpoints" if m["整包"] else "diffusion_models"
        name = next((f for f in folder_paths.get_filename_list(kind) if re.split(r"[\\/]", f)[-1] in m["檔"]), None)
        if name is None:
            raise FileNotFoundError(f"找不到模型檔 {' 或 '.join(m['檔'])}，請放進 ComfyUI/models/{kind}/")
        if m["整包"]:
            model, clip, vae = nodes.CheckpointLoaderSimple().load_checkpoint(name)[:3]
        else:
            model = nodes.UNETLoader().load_unet(name, "default")[0]
            clip = nodes.CLIPLoader().load_clip("qwen_3_06b_base.safetensors", "stable_diffusion")[0]
            vae = nodes.VAELoader().load_vae("qwen_image_vae.safetensors")[0]
        return model, clip, vae, 模型, m["步數"], m["cfg"], m["取樣"], m["排程"]

USES = {"文生圖（不用參考圖）": (False, False), "圖生圖（照參考圖改）": (False, True), "看圖反推提示詞，重新畫一張": (True, False), "看圖反推＋圖生圖": (True, True)}  # （要不要反推, 要不要用原圖打底）
FOCUS = {
    "整張照實描述": "Describe everything visible: the person, hairstyle, clothing (neckline, sleeves, material, colour, fit), pose, hands, expression, camera angle, framing, background and lighting.",
    "只要人物長相和服裝": "Describe only the person: face, hairstyle, body shape, clothing and accessories. Do not mention pose, background or lighting.",
    "只要姿勢、構圖和場景": "Describe only the pose, hand positions, camera angle, framing, background and lighting. Do not describe the person's face, hair or clothing.",
}
VLMS = {"ToriiGate 0.5（專看動漫圖、無審查，約 10 GB）": ("ToriiGate-0.5.safetensors",),
        "Qwen3.5 4B 無審查版（會照中文改內容，約 9 GB）": ("Huihui-Qwen3.5-4B-abliterated.safetensors",),
        "Qwen3.5 2B 無審查版（最小最快，不會改內容，約 4.5 GB）": ("Huihui-Qwen3.5-2B-abliterated.safetensors",),
        "Qwen3-VL 8B（較準，約 9 GB）": ("qwen3vl_8b_int8_convrot.safetensors", "qwen3vl_8b_fp8_scaled.safetensors", "qwen3vl_8b.safetensors"),
        "Qwen3-VL 4B（較快，約 5 GB）": ("qwen3vl_4b_fp8_scaled.safetensors", "qwen3vl_4b.safetensors")}
ASK = """Look at the image and write a prompt for an anime image model so it can redraw this picture. {focus}
These tags were detected in the image and are mostly correct: [{tags}]
Be faithful: report exactly what is shown, do not tone anything down, do not invent anything, do not name artists, brands or real people. Do not mention art style, image quality, mood, watermarks or text.
Answer in English with exactly two lines and nothing else.
Line 1: the comma-separated tags that fit this request, corrected where the image clearly shows otherwise, starting with the number of people (such as 1girl, solo or 1boy, 1girl).
Line 2: three to five plain sentences describing the same picture: the person, clothing with colours and materials, pose and hands, camera angle and framing, background, light direction."""
# 改內容另外一步，只處理文字：明確列出要刪、要加的標籤，舊的才不會留下來
EDIT = """You edit prompts for an anime image model. You get tags, a description and a change request in any language. Answer in English with exactly three lines:
REMOVE: only the given tags that the change makes wrong. Hair change: old hair length, colour and style. Clothing change: old clothes, footwear and accessories that no longer fit. Place change: old location and background. Pose change: old pose. Never remove tags about anything the user did not mention, such as eyes, face, glasses, expression, body or held items.
ADD: at most 10 lowercase Danbooru-style tags, only for what the user asked for. No quality, mood or style words.
TEXT: the description with only the requested parts rewritten, everything else kept word for word.

Example 1
Tags: 1boy, solo, armor, helmet, sword, holding sword, blue eyes, castle, night, standing, serious
Description: A serious man with blue eyes in silver armor and a helmet stands before a castle at night, holding a sword.
Change: 背景換成雪山，改成白天
REMOVE: castle, night
ADD: snow, mountain, outdoors, day
TEXT: A serious man with blue eyes in silver armor and a helmet stands before a snowy mountain in daylight, holding a sword.

Example 2
Tags: 1boy, solo, armor, helmet, sword, holding sword, blue eyes, castle, night, standing, serious
Description: A serious man with blue eyes in silver armor and a helmet stands before a castle at night, holding a sword.
Change: 改穿黑色西裝，坐著
REMOVE: armor, helmet, standing
ADD: black suit, necktie, sitting
TEXT: A serious man with blue eyes in a black suit and necktie sits before a castle at night, holding a sword.

Now do this one
Tags: {tags}
Description: {body}
Change: {change}"""
HAIR = [(r"burgundy|maroon|wine|crimson|dark red|reddish.purple", "dark red hair"), (r"auburn|copper|ginger|reddish.brown", "red hair, brown hair"), (r"teal|turquoise|cyan", "aqua hair")]
HAIR_COLOR = re.compile(r"(?:black|brown|light brown|red|orange|blonde|purple|pink|blue|green|aqua|grey|white|dark) hair$")
# ToriiGate 只認作者規定的問法（scripts/prompts.py 的 short 格式），附上標籤會更準
TORII_SYSTEM = "You are image captioning expert. Describe user's picture according to requested format and instructions."
TORII_ASK = """# Captioning format:
The caption for image should be quite short without long purple prose and slop. Cover main objects and details.

# Booru tags for the image
[{tags}]

# Characters on picture:
Avoid to guess names for characters.
"""
TAGGER = "wd14_tagger/wd-eva02-large-tagger-v3"
SKIP = {"signature", "watermark", "artist name", "twitter username", "web address", "dated", "patreon username", "username", "logo", "copyright notice", "english text", "commentary", "virtual youtuber"}
def detect_tags(img, limit=0.35):
    """WD Tagger：直接輸出 Danbooru 標籤，跟 Anima、ill 系列訓練用的是同一套詞"""
    import csv, folder_paths, numpy as np, onnxruntime as ort
    from PIL import Image
    d = Path(folder_paths.models_dir) / TAGGER
    if not (d / "model.onnx").exists() or not (d / "selected_tags.csv").exists():
        raise FileNotFoundError(f"找不到標籤辨識模型，請到 https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3 下載 model.onnx 和 selected_tags.csv，放進 ComfyUI/models/{TAGGER}/")
    im = Image.fromarray((img[0].cpu().numpy() * 255).round().clip(0, 255).astype("uint8"))
    net = ort.InferenceSession(str(d / "model.onnx"), providers=["CPUExecutionProvider"])
    size = net.get_inputs()[0].shape[1]
    sq = Image.new("RGB", (max(im.size),) * 2, "white")
    sq.paste(im, ((sq.width - im.width) // 2, (sq.height - im.height) // 2))
    x = np.asarray(sq.resize((size, size), Image.BICUBIC), dtype=np.float32)[None, :, :, ::-1]  # 模型吃 BGR
    prob = net.run(None, {net.get_inputs()[0].name: np.ascontiguousarray(x)})[0][0]
    rows = list(csv.DictReader((d / "selected_tags.csv").open(encoding="utf-8")))
    hit = [(p, r["name"] if len(r["name"]) <= 3 else r["name"].replace("_", " ")) for p, r in zip(prob, rows) if r["category"] == "0" and p >= limit]
    names = [n for _, n in sorted(hit, reverse=True) if n not in SKIP]
    return sorted(names, key=lambda n: not COUNT_RE.match(n))  # 人數放最前面

_seen = {}  # 同一張圖同樣設定不重新反推，換模型、換畫師時省時間

def clean(text):
    """看圖模型的回答整理成「第一行標籤、第二行句子」"""
    lines = [re.sub(r"^\W*(line ?[12]|tags|description)\W*:\W*", "", x.strip(" *`"), flags=re.I) for x in text.replace("_", " ").splitlines() if x.strip(" *`")]
    if not lines:
        return ""
    return ", ".join(dict.fromkeys(t.strip(" .") for t in lines[0].split(",") if t.strip(" ."))) + ("\n" + " ".join(lines[1:]) if lines[1:] else "")

class AnimeImageUse:
    """一個開關決定參考圖怎麼用：不用、圖生圖、反推提示詞、兩個都要"""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "vae": ("VAE",),
            "用途": (list(USES),),
            "寬": ("INT", {"default": 896, "min": 256, "max": 2048, "step": 16}),
            "高": ("INT", {"default": 1152, "min": 256, "max": 2048, "step": 16}),
            "跟著參考圖比例": ("BOOLEAN", {"default": True, "tooltip": "有用參考圖時，照它的長寬比，大小跟上面的寬×高差不多"}),
            "改動幅度": ("FLOAT", {"default": 0.6, "min": 0.05, "max": 1.0, "step": 0.05, "tooltip": "圖生圖才有用。0.3＝只微調，0.6＝換畫風但構圖還在，0.8＝大改"}),
            "看圖模型": (list(VLMS),),
            "反推重點": (list(FOCUS),),
            "反推時要改的地方": ("STRING", {"multiline": True, "default": "", "placeholder": "反推時想改的地方，中文就可以，例如：頭髮改成黑色短髮、背景換成海邊（可空白）"}),
        }, "optional": {"參考圖": ("IMAGE",)}}

    RETURN_TYPES = ("LATENT", "FLOAT", "STRING")
    RETURN_NAMES = ("起始畫面", "改動幅度", "反推提示詞")
    FUNCTION = "run"
    CATEGORY = "2D 動畫出圖"

    def run(self, vae, 用途, 寬, 高, 跟著參考圖比例, 改動幅度, 看圖模型, 反推重點, 反推時要改的地方, 參考圖=None):
        import nodes, comfy.utils
        read, base = USES[用途]
        if (read or base) and 參考圖 is None:
            raise ValueError("這個用途需要參考圖，請把「載入圖片」接到「參考圖」")
        if (read or base) and 跟著參考圖比例:
            h, w = 參考圖.shape[1:3]
            k = (寬 * 高 / (w * h)) ** 0.5
            寬, 高 = (max(256, round(x * k / 16) * 16) for x in (w, h))
        text = self.read(參考圖[:1, :, :, :3], 看圖模型, 反推重點, 反推時要改的地方.strip()) if read else ""
        if not base:
            return nodes.EmptyLatentImage().generate(寬, 高, 1)[0], 1.0, text
        img = comfy.utils.common_upscale(參考圖[:1, :, :, :3].movedim(-1, 1), 寬, 高, "lanczos", "center").movedim(1, -1)
        return {"samples": vae.encode(img)}, 改動幅度, text

    def read(self, img, vlm, focus, change):
        import hashlib, comfy.utils, comfy.model_management
        whole = focus == next(iter(FOCUS))
        key = (hashlib.sha256(img.cpu().numpy().tobytes()).hexdigest(), vlm, focus)
        if key not in _seen:
            h, w = img.shape[1:3]
            k = min(1.0, 1024 / max(h, w))
            img = comfy.utils.common_upscale(img.movedim(-1, 1), round(w * k), round(h * k), "area", "disabled").movedim(1, -1)
            tags = ", ".join(t.replace("(", r"\(").replace(")", r"\)") for t in detect_tags(img))
            name, clip = self.load(vlm, whole)
            if "ToriiGate" in name:
                body = " ".join(self.ask(clip, TORII_ASK.format(tags=tags), img, TORII_SYSTEM).split())
            else:
                got, _, body = clean(self.ask(clip, ASK.format(tags=tags, focus=FOCUS[focus]), img)).partition("\n")
                tags = tags if whole else got  # 整張照實時標籤直接用辨識結果，不讓看圖模型改壞
            if not {"child", "female child", "male child"} & set(tags.split(", ")):  # 看圖模型習慣把成年人叫 girl，會畫得太年輕
                body = re.sub(r"\b(?:young )?(girl|boy)\b", lambda m: "woman" if m[1].lower() == "girl" else "man", body, flags=re.I)
            body = " ".join(x for x in re.split(r"(?<=[.!?])\s+", body) if not re.search(r"atmosphere|art style|is rendered|anime style\.|conveys", x, re.I))
            color = next((v for k, v in HAIR if re.search(rf"\b(?:{k})\b[^.,]{{0,12}}\bhair", body, re.I)), None)
            if color and re.match("1(girl|boy), solo", tags):  # 標籤詞庫沒有酒紅這類顏色，照句子改成最接近的標籤
                tags = ", ".join([t for t in tags.split(", ") if not HAIR_COLOR.match(t)] + [color])
            if not tags:
                raise RuntimeError("看圖模型沒有回答，請換另一個看圖模型再試")
            _seen[key] = (tags, body)
            del clip
        tags, body = _seen[key]
        if change and (*key, change) not in _seen:
            clip = self.load(vlm, False)[1]
            answer = "REMOVE:" + self.ask(clip, "<|im_start|>user\n" + EDIT.format(tags=tags, body=body, change=change) + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nREMOVE:")
            got = {m[1].upper(): " ".join(m[2].split()) for m in re.finditer(r"(REMOVE|ADD|TEXT)\W*:\W*(.*?)(?=\W*\n\W*(?:REMOVE|ADD|TEXT)\W*:|\Z)", answer, re.S)}
            if not got.get("ADD") and not got.get("TEXT"):
                raise RuntimeError("看圖模型沒看懂要改什麼，請換個說法，或換另一個看圖模型。模型回答：" + answer[:300])
            drop = {t.strip(" .[]").lower() for t in got.get("REMOVE", "").split(",")}
            new = [t.strip(" .[]") for t in got.get("ADD", "").split(",") if t.strip(" .[]")]
            touched = " ".join(new)
            keep_words = [w for w, k in (("hair", "hair|bangs|ponytail|braid|bun|bob cut|hime cut"), ("eyes", "eyes")) if not re.search(k, touched)]  # 沒要求改頭髮、眼睛就不准刪
            kept = [t for t in tags.split(", ") if t.lower() not in drop or ("hair" in keep_words and re.search(r"hair|bangs|ponytail|braid|bob cut|hime cut", t)) or ("eyes" in keep_words and t.endswith("eyes"))]
            if any(HAIR_COLOR.match(t) for t in new):
                kept = [t for t in kept if not HAIR_COLOR.match(t)]
            _seen[(*key, change)] = (", ".join(dict.fromkeys(kept + new)), got.get("TEXT") or body)
            del clip
        comfy.model_management.unload_all_models(); comfy.model_management.soft_empty_cache()  # 用完就把看圖模型從顯示卡卸掉，後面出圖不佔空間
        return "\n".join(_seen[(*key, change)] if change else _seen[key])

    def load(self, vlm, plain):
        """ToriiGate 和 2B 只會照實描述，要改內容或只挑一部分時自動換大一點的"""
        import folder_paths, nodes
        weak = ("ToriiGate", "2B")
        have = {re.split(r"[\\/]", f)[-1]: f for f in folder_paths.get_filename_list("text_encoders")}
        order = [vlm] if plain or not any(x in vlm for x in weak) else [v for v in VLMS if not any(x in v for x in weak)]
        name = next((have[f] for v in order for f in VLMS[v] if f in have), None)
        if name is None:
            raise FileNotFoundError(f"找不到看圖模型 {' 或 '.join(f for v in order for f in VLMS[v])}，請放進 ComfyUI/models/text_encoders/")
        return name, nodes.CLIPLoader().load_clip(name, "stable_diffusion")[0]

    def ask(self, clip, text, img=None, system=""):
        extra = {} if img is None else {"image": img, "images": [img]}
        if system:
            extra["system_prompt"] = system
        answer = clip.decode(clip.generate(clip.tokenize(text, skip_template=False, min_length=1, thinking=False, **extra), do_sample=False, max_length=600, repetition_penalty=1.05))
        return answer.partition("</think>")[2] or answer

WEB_DIRECTORY = "./web"
NODE_CLASS_MAPPINGS = {"AnimaArtistPrompt": AnimaArtistPrompt, "AnimeModelSwitch": AnimeModelSwitch, "AnimeImageUse": AnimeImageUse}
NODE_DISPLAY_NAME_MAPPINGS = {"AnimaArtistPrompt": "Anima 提示詞（自動放畫師）", "AnimeModelSwitch": "選模型（公版跟著換）", "AnimeImageUse": "參考圖用途（圖生圖／反推提示詞）"}
