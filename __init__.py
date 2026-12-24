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

def build(text, artists, count, shot, light, quality, negative, extra_neg, style="不指定（偏半寫實）", model=ANIMA, written=False):
    """quality、negative 空白或還是 Anima 的預設，就用該模型自己的公版；written＝提示詞是反推或擴寫來的"""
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
    if written and not m["句子"]:  # 標籤詞庫沒有酒紅、墨綠這類細顏色，反推和擴寫時補前兩句給只吃標籤的模型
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
            "反推提示詞": ("STRING", {"forceInput": True, "tooltip": "接「圖片用途」節點；有內容時會代替自己寫的提示詞"}),
            "擴寫提示詞": ("STRING", {"forceInput": True, "tooltip": "接「中文擴寫」節點；有內容時會代替自己寫的提示詞（同時有反推時，以反推為準）"}),
        }}

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("提示詞", "不要的東西", "存檔名稱")
    OUTPUT_IS_LIST = (True, True, True)
    FUNCTION = "run"
    CATEGORY = "2D 動畫出圖"

    def run(self, 我的提示詞, 人數, 鏡頭, 光線, 另外不要的東西, 公版開頭, 公版不要的東西, 畫師名單, 畫面類型=list(STYLES)[0], 模型設定=ANIMA, 反推提示詞="", 擴寫提示詞=""):
        made = 反推提示詞.strip() or 擴寫提示詞.strip()
        我的提示詞 = made or 我的提示詞
        rows = [[a.strip().lstrip("@") for a in r.split("+") if a.strip()] for r in 畫師名單.splitlines() if r.strip()] or [[]]
        pos, neg, names = [], [], []
        for r in rows:
            p, n = build(我的提示詞, r, 人數, 鏡頭, 光線, 公版開頭, 公版不要的東西, 另外不要的東西, 畫面類型, 模型設定, bool(made))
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
        "Qwen3.5 9B 無審查版（反推、改內容、擴寫都行，約 9 GB）": ("qwen3.5_9b_uncensored_fp8_e4m3fn.safetensors",),
        "Qwen3-VL 8B（較準，約 9 GB）": ("qwen3vl_8b_int8_convrot.safetensors", "qwen3vl_8b_fp8_scaled.safetensors", "qwen3vl_8b.safetensors"),
        "Qwen3-VL 4B（較快，約 5 GB）": ("qwen3vl_4b_fp8_scaled.safetensors", "qwen3vl_4b.safetensors")}
ASK = """Look at the image and write a prompt for an anime image model so it can redraw this picture. {focus}
These tags were detected in the image and are mostly correct: [{tags}]
Be faithful: report exactly what is shown, do not tone anything down, do not invent anything, do not name artists, brands or real people. Do not mention art style, image quality, mood, watermarks or text.
Answer in English with exactly two lines and nothing else.
Line 1: the comma-separated tags that fit this request, corrected where the image clearly shows otherwise, starting with the number of people (such as 1girl, solo or 1boy, 1girl).
Line 2: three to five plain sentences describing the same picture: the person, clothing with colours and materials, pose and hands, camera angle and framing, background, light direction."""
# 改內容另外一步，只處理文字：明確列出要刪、要加的標籤，舊的才不會留下來
GARMENT = re.compile(r"\b(?:dress|shirt|skirt|jacket|coat|suit|blazer|sweater|hoodie|pants|shorts|jeans|kimono|yukata|hakama|uniform|vest|apron|necktie|collar|sleeves?|sleeveless|clothes|footwear|shoes|boots|heels|sandals|socks|thighhighs|pantyhose|lanyard|id card|belt|slit|buttons?)\b")
POSES = {"standing", "sitting", "lying", "walking", "running", "kneeling", "squatting"}
EDIT = """You edit prompts for an anime image model. You get tags, a description and a change request in any language. Answer in English with exactly three lines:
REMOVE: only the given tags that the change makes wrong. Hair change: old hair length, colour and style. Clothing change: old clothes, footwear and accessories that no longer fit. Place change: old location and background. Pose change: old pose. Never remove tags about anything the user did not mention, such as eyes, face, glasses, expression, body or held items.
ADD: at most 10 lowercase Danbooru-style tags, only for what the user asked for. No quality, mood or style words.
TEXT: the description of the picture after the change, in four to six sentences. Replace every sentence about the old version of what changes (old clothing, pose, held item or place must not be mentioned any more) and make the pose and hands fit the new objects. Keep the hair, face, body, camera and everything the user did not mention.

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
            if not re.search("髮|頭|hair", change):  # 沒要求改頭髮，模型自己加的不要
                new = [t for t in new if not re.search(r"hair|bangs|ponytail|braid|bob cut", t)]
            touched = " ".join(new)
            keep_words = [w for w, k in (("hair", "hair|bangs|ponytail|braid|bun|bob cut|hime cut"), ("eyes", "eyes")) if not re.search(k, touched)]  # 沒要求改頭髮、眼睛就不准刪
            kept = [t for t in tags.split(", ") if t.lower() not in drop or ("hair" in keep_words and re.search(r"hair|bangs|ponytail|braid|bob cut|hime cut", t)) or ("eyes" in keep_words and t.endswith("eyes"))]
            if any(HAIR_COLOR.match(t) for t in new):
                kept = [t for t in kept if not HAIR_COLOR.match(t)]
            if re.search("改穿|換穿|穿上|換上|衣服|服裝|換裝", change):  # 換衣服時舊的衣服鞋子一律清掉
                kept = [t for t in kept if not GARMENT.search(t)]
            if re.search("拿|撐|握|舉|抱著|hold", change):  # 手上換東西，原本拿的就放下
                old = " ".join(t for t in kept if t.startswith("holding"))
                kept = [t for t in kept if not t.startswith("holding") and not re.search(rf"\b{re.escape(t)}\b", old) and not (t == "food" or old and t.split()[0] in old.split()[1:] and len(t.split()) > 1)]
            if any(t.split()[0] in POSES for t in new):
                kept = [t for t in kept if t.split()[0] not in POSES]
            _seen[(*key, change)] = (", ".join(dict.fromkeys(kept + new)), got.get("TEXT") or body)
            del clip
        comfy.model_management.unload_all_models(); comfy.model_management.soft_empty_cache()  # 用完就把看圖模型從顯示卡卸掉，後面出圖不佔空間
        return "\n".join(_seen[(*key, change)] if change else _seen[key])

    def load(self, vlm, plain):
        """ToriiGate 只會照實描述，要改內容或只挑一部分時自動換 Qwen"""
        import folder_paths, nodes
        have = {re.split(r"[\\/]", f)[-1]: f for f in folder_paths.get_filename_list("text_encoders")}
        order = [vlm] if plain or "ToriiGate" not in vlm else [v for v in VLMS if "ToriiGate" not in v]
        name = next((have[f] for v in order for f in VLMS[v] if f in have), None)
        if name is None:
            raise FileNotFoundError(f"找不到看圖模型 {' 或 '.join(f for v in order for f in VLMS[v])}，請放進 ComfyUI/models/text_encoders/")
        return name, nodes.CLIPLoader().load_clip(name, "stable_diffusion")[0]

    def ask(self, clip, text, img=None, system="", seed=0):
        extra = {} if img is None else {"image": img, "images": [img]}
        if system:
            extra["system_prompt"] = system
        answer = clip.decode(clip.generate(clip.tokenize(text, skip_template=False, min_length=1, thinking=False, **extra), do_sample=seed > 0, seed=seed, temperature=0.8, max_length=600, repetition_penalty=1.05))
        return answer.partition("</think>")[2] or answer

LEVELS = {
    "幫我補細節": "The idea is short, so fill in fitting concrete details the user left open: hairstyle, clothing with colours and materials, pose and hands, expression, camera angle and framing, background objects, light direction.",
    "照我寫的，不加東西": "Only translate and organise what the user wrote. Do not add hair, clothing, objects or places the user did not mention.",
}
EXPAND = """You turn a rough idea, usually in Chinese, into a prompt for an anime image model. {level}
Never change or drop anything the user asked for: every colour, object, number of people, action and place must appear. People are adults unless the user says otherwise; anyone younger is always fully clothed and in an ordinary, wholesome scene. Do not name artists, art styles or image quality, and do not write about mood or story.
Never contradict the idea (short hair stays short, no ponytail unless asked). Keep one consistent camera angle. If the idea has no people, describe none.
Answer in English with exactly three lines:
PEOPLE: number of women, men as "women=1 men=0"
TEXT: four to six plain sentences: the person's looks, clothing with colours, pose, what each hand does, expression, camera angle and framing, background, light direction.
TAGS: 20 to 35 lowercase Danbooru tags with spaces, separated by commas, taken from TEXT. One simple thing per tag, with its colour (red dress, black umbrella). Include hair, eyes, every garment, pose, expression, held items, view (from behind, from below, from side), framing (full body, cowboy shot, upper body), place, weather and time of day.

Example 1
Idea: 老木匠在工作室裡做椅子
PEOPLE: women=0 men=1
TEXT: An old carpenter with short grey hair and a full beard sits at a workbench in his workshop. He wears a brown leather apron over a white linen shirt with the sleeves rolled up. He holds a hammer in his right hand and steadies a half-finished wooden chair with his left, looking down at it with his mouth closed. The view is from the front at eye level, framed from the waist up. Tools hang on the wall behind him, and sunlight falls through a window on the left.
TAGS: old man, grey hair, short hair, beard, brown apron, white shirt, sleeves rolled up, holding hammer, chair, workshop, table, window, sunlight, indoors, sitting, looking down, closed mouth, upper body

Example 2
Idea: 海邊的燈塔，暴風雨
PEOPLE: women=0 men=0
TEXT: A white lighthouse with a red roof stands on a rocky cliff above the sea. Tall dark waves crash against the rocks and throw up white foam. The view is wide and slightly from below. Heavy rain falls from black clouds, and the lamp throws a yellow beam to the right.
TAGS: lighthouse, cliff, rock, ocean, waves, storm, rain, dark clouds, cloudy sky, light rays, outdoors, night, scenery, from below

Now do this one
Idea: {idea}"""
SAME = {"qipao": "china dress", "cheongsam": "china dress", "rice field": "rice paddy", "paddy field": "rice paddy", "pickup truck": "truck", "cold smile": "smirk", "sneer": "smirk", "old street": "alley", "dusk": "evening", "arms crossed": "crossed arms", "back view": "from behind", "low angle": "from below", "high angle": "from above", "waist up": "upper body"}  # 說法不同、Danbooru 另有名稱的詞

def known_tags():
    import csv, folder_paths
    f = Path(folder_paths.models_dir) / TAGGER / "selected_tags.csv"
    if not f.exists():
        return set()
    with f.open(encoding="utf-8") as h:
        return {x["name"].replace("_", " ") for x in csv.DictReader(h) if x["category"] == "0"}

VAGUE = {"light", "people", "paint", "sun", "wind", "shot", "screen", "gold trim", "swinging", "sideways", "photo (medium)", "realistic"}
BODY = {"cowboy shot", "full body", "upper body", "portrait", "standing", "closed mouth"}

VIEWS = (  # 中文想法裡的鏡頭詞 → 標籤、句子；模型常漏，由程式補
    ("背影|背對|從後面|從背後", "from behind", "The view is from behind, with the back to the camera."),
    ("低角度|仰視|仰角|由下往上|從下面", "from below", "The camera is low, looking up."),
    ("高角度|俯視|俯角|鳥瞰|由上往下|從上面", "from above", "The camera is high, looking down."),
    ("側面|側臉|從旁邊", "from side", "The view is from the side."),
    ("全身", "full body", "The whole body is in frame."),
    ("半身|上半身", "upper body", "Framed from the waist up."),
    ("特寫|大頭", "close-up", "This is a close-up."),
)

def tags_in(body):
    """句子裡寫到、標籤行漏掉的兩三字標籤（只收 Danbooru 有的）"""
    known, w = known_tags(), re.findall(r"[a-z]+", re.sub(r"cross(?:es|ed|ing)? (?:her|his|their) arms|(?:arms|hands) crossed|arms folded|folds? (?:her|his) arms", "crossed arms", body.lower()))
    return [t for n in (3, 2) for i in range(len(w) - n + 1) if ((t := " ".join(w[i:i + n])) in known or t in SAME) and not t.startswith("from ") and t != "low angle" and t != "high angle"]

def fix_tags(tags):
    """只留 Danbooru 有的標籤；不認得的詞去掉前面的形容詞再找（beige linen shirt → linen shirt → shirt），還是沒有就丟掉，內容句子裡都有"""
    known, out = known_tags(), []
    words = []
    for x in (x.strip(" .[]").lower().replace("_", " ").replace("-", " ") for x in tags.split(",")):
        old = next((k for k in SAME if re.search(rf"\b{k}\b", x)), None)
        color = re.match(r"(red|blue|black|white|green|yellow|pink|purple|grey|brown|orange) (?:\w+ )?(?:qipao|cheongsam)", x)
        words += [SAME[old]] + ([color[1] + " dress"] if color else []) if old else [x]
    for t in words:
        w = t.split()
        hit = t if not known else next((" ".join(w[i:]) for i in range(len(w)) if " ".join(w[i:]) in known), None)
        if hit and hit not in out and hit not in VAGUE and not COUNT_RE.match(hit):
            out.append(hit)
    return ", ".join(out).replace("(", r"\(").replace(")", r"\)")

class AnimePromptExpand:
    """中文想法 → 英文標籤＋詳細句子；空白就不啟用"""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "中文想法": ("STRING", {"multiline": True, "default": "", "placeholder": "用中文寫大概想要的圖，例如：短髮女生在便利商店門口吃冰，夏天傍晚\n空白＝不啟用，用自己寫的提示詞"}),
            "擴寫方式": (list(LEVELS),),
            "擴寫模型": ([v for v in VLMS if "ToriiGate" not in v],),
            "換一種寫法": ("INT", {"default": 0, "min": 0, "max": 9999, "tooltip": "0＝固定寫法；不滿意就改成別的數字，同樣的想法會重寫一次"}),
        }}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("擴寫提示詞",)
    FUNCTION = "run"
    CATEGORY = "2D 動畫出圖"

    def run(self, 中文想法, 擴寫方式, 擴寫模型, 換一種寫法):
        import comfy.model_management
        idea = " ".join(中文想法.split())
        if not idea:
            return ("",)
        clip = AnimeImageUse().load(擴寫模型, True)[1]
        text = "<|im_start|>user\n" + EXPAND.format(level=LEVELS[擴寫方式], idea=idea) + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nPEOPLE:"
        head, _, rest = AnimeImageUse().ask(clip, text, seed=換一種寫法).partition("TEXT:")
        body, _, tags = rest.partition("TAGS:")
        del clip
        comfy.model_management.unload_all_models(); comfy.model_management.soft_empty_cache()
        body = " ".join(body.split())
        if not re.search("小孩|孩子|女孩|男孩|兒童|小朋友|國小|國中|高中|學生|幼|child|kid|teen|student", idea):  # 沒說是小孩就當成年人
            body = re.sub(r"\bgirl", "woman", re.sub(r"\bgirls\b", "women", body)); body = re.sub(r"\bboy\b", "man", body)
        view = [(t, x) for k, t, x in VIEWS if re.search(k, idea)]
        if any(t.startswith("from ") for t, _ in view):  # 有指定方向就不留模型自己寫的方向
            tags = re.sub(r"\bfrom (?:behind|below|above|side)\b|looking at viewer", "", tags)
        body = " ".join([body, *(x for t, x in view if t not in body.lower())])
        tags = fix_tags(", ".join([*(t for t, _ in view), " ".join(tags.split()), *tags_in(body)[:8]]))
        if not tags or not body:
            raise RuntimeError("擴寫沒有成功，請把「換一種寫法」改成別的數字，或換另一個擴寫模型")
        n = {k: int(v) for k, v in re.findall(r"(women|men)\s*=\s*(\d+)", head)}
        count = [f"{c}{w}{'s' if c > 1 else ''}" if c < 6 else f"6+{w}s" for w, c in (("girl", n.get("women", 0)), ("boy", n.get("men", 0))) if c]
        if not count:
            tags = ", ".join(t for t in tags.split(", ") if t not in BODY)
        who = ", ".join(count or ["no humans"]) + (", solo" if sum(n.values()) == 1 else "")
        return (who + ", " + tags + "\n" + body,)

WEB_DIRECTORY = "./web"
NODE_CLASS_MAPPINGS = {"AnimaArtistPrompt": AnimaArtistPrompt, "AnimeModelSwitch": AnimeModelSwitch, "AnimeImageUse": AnimeImageUse, "AnimePromptExpand": AnimePromptExpand}
NODE_DISPLAY_NAME_MAPPINGS = {"AnimaArtistPrompt": "Anima 提示詞（自動放畫師）", "AnimeModelSwitch": "選模型（公版跟著換）", "AnimeImageUse": "參考圖用途（圖生圖／反推提示詞）", "AnimePromptExpand": "中文擴寫（變成英文標籤＋句子）"}
