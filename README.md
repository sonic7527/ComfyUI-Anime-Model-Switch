# ComfyUI-Anime-Model-Switch

一個開關切換多個 2D 動畫出圖模型，公版提示詞、負面提示詞、畫師標籤寫法、取樣設定會跟著一起換；附多選畫師視窗、圖生圖、用本機看圖模型反推提示詞，全部在同一個工作流裡用開關切換。

*A model switch for 2D anime checkpoints in ComfyUI. Pick a model and its loader, prompt template, negative prompt, artist-tag syntax, steps, CFG, sampler and scheduler change together. Includes a multi-select artist picker that queues one image per artist, img2img, and local image-to-prompt with small vision models that ComfyUI loads natively. The interface is in Traditional Chinese.*

## 三個節點

**選模型（公版跟著換）**：選一個模型，輸出模型、文字編碼器、VAE、步數、CFG、取樣器、排程，還有給提示詞節點用的「模型設定」。

**Anima 提示詞（自動放畫師）**：你只寫人物內容，品質詞、人數、畫師、鏡頭、光線自動排到該模型要的位置。
- 第一行寫標籤（逗號隔開），第二行起寫英文句子。Illustrious 系列只會送出第一行標籤。
- 按「🎨 挑畫師」可以搜尋、多選、全選，選完一次全部生成，一位一張。
- 內附 979 位畫師的簡介：明暗、彩度、線條多寡，以及畫風明顯／中等／不明顯。這些是用 Anima 基礎版同題同種子各畫一張，再跟沒加畫師的圖比出來的；「不明顯」的加了名字也看不太出差別。
- 勾「混成一張」會把選的畫師混在同一張圖。
- 「公版開頭」「公版不要的東西」留空就用該模型的公版，填了就用你寫的。

**參考圖用途**：一個開關選四種用法。

| 用途 | 做什麼 |
|---|---|
| 文生圖 | 不用參考圖 |
| 圖生圖 | 用參考圖打底，「改動幅度」越大改越多 |
| 看圖反推提示詞，重新畫一張 | 本機看圖模型把圖寫成提示詞，換模型、換畫師重畫 |
| 看圖反推＋圖生圖 | 兩個都用，最像原圖 |

- 反推分兩段：WD Tagger 先認出 Danbooru 標籤（跟這些出圖模型訓練用的是同一套詞），看圖模型再看著標籤寫句子。提示詞節點會排成所選模型要的格式：Anima 送標籤加句子，Illustrious 系列送標籤加前兩句。
- 反推時，提示詞節點裡自己寫的內容不會送出。
- 「反推時要改的地方」可以用中文寫，例如「頭髮改成黑色短髮，背景換成海邊」。換髮型、換背景比較準；整套換服裝時，偶爾會漏掉一些細節。
- 反推完會把看圖模型從顯示卡卸掉；同一張圖、同樣設定不會重跑，換模型、換畫師不用再等。

## 安裝

```
cd ComfyUI/custom_nodes
git clone https://github.com/sonic7527/ComfyUI-Anime-Model-Switch
```

重開 ComfyUI，載入 `example_workflows/2D出圖_選模型_自動放畫師.json`。工作流裡的 `ShowText|pysssss` 只是用來顯示完整提示詞，來自 [ComfyUI-Custom-Scripts](https://github.com/pythongosssss/ComfyUI-Custom-Scripts)，沒裝可以刪掉那一格。

## 中文擴寫

用中文寫大概想要的圖，例如「穿紅色旗袍的女人撐黑傘走在下雨的老街，背影，低角度」，節點會寫成英文標籤加詳細句子，再照所選模型排好格式。

- 空白就不啟用，照舊用提示詞節點裡自己寫的。
- 「幫我補細節」會補髮型、服裝、動作、背景；「照我寫的，不加東西」只翻譯和整理。
- 標籤會對照 Danbooru 標籤表，模型不認得的詞不會送出去。背影、低角度、俯視、全身、特寫這類鏡頭詞由程式直接對照。
- 不滿意就把「換一種寫法」改成別的數字，會重寫一次。
- 同時有看圖反推時，以反推為準。

## 模型（請自行下載）

| 模型 | 放哪裡 | 來源 |
|---|---|---|
| Anima 基礎版 | `models/diffusion_models/` | [Hugging Face](https://huggingface.co/circlestone-labs/Anima) |
| WAI-ANIMA | `models/diffusion_models/` | [Civitai 2544636](https://civitai.com/models/2544636) |
| WAI-illustrious v17 | `models/checkpoints/` | [Civitai 827184](https://civitai.com/models/827184) |
| Hassaku XL v3.4 | `models/checkpoints/` | [Civitai 140272](https://civitai.com/models/140272) |
| JANKU v7.77 | `models/checkpoints/` | [Civitai 1277670](https://civitai.com/models/1277670) |

兩個 Anima 系列另外需要 `text_encoders/qwen_3_06b_base.safetensors` 和 `vae/qwen_image_vae.safetensors`（在 Anima 的 Hugging Face 頁面）。只裝其中一個模型也能用。各模型的授權請看原作者頁面。

看圖反推另外需要標籤辨識模型，兩個檔案放在 `models/wd14_tagger/wd-eva02-large-tagger-v3/`：從 [SmilingWolf/wd-eva02-large-tagger-v3](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3) 下載 `model.onnx` 和 `selected_tags.csv`。

看圖模型放在 `models/text_encoders/`（子資料夾也可以），先裝第一個就能用；想用中文改內容再裝第二個：

| 看圖模型 | 適合 | 檔案要改成的名字 | 來源 |
|---|---|---|---|
| ToriiGate 0.5 | 照實反推，動漫圖看得最細 | `ToriiGate-0.5.safetensors` | [Minthy/ToriiGate-0.5](https://huggingface.co/Minthy/ToriiGate-0.5) 的 `model.safetensors` |
| Qwen3.5 9B 無審查版 | 反推＋改內容＋中文擴寫 | `qwen3.5_9b_uncensored_fp8_e4m3fn.safetensors`（不用改） | [prithivMLmods/Qwen3.5-9B-Uncensored-ComfyUI](https://huggingface.co/prithivMLmods/Qwen3.5-9B-Uncensored-ComfyUI) |
| Qwen3-VL 8B／4B | 反推＋改內容＋中文擴寫 | 不用改 | ComfyUI 給 Qwen-Image 2.1、Krea 2 等模型用的文字編碼器，有裝過就能直接用 |

選 ToriiGate 又有填「要改的地方」時，會自動換成有裝的 Qwen 來改。

需要 2026 年下半年以後的 ComfyUI（內建要支援 Qwen3.5／Qwen3-VL），以及 `onnxruntime`（`pip install onnxruntime`）。

## 加自己的模型

打開 `__init__.py`，在 `MODELS` 加一段，重開 ComfyUI：

```python
"我的模型": dict(檔=("my_model.safetensors",), 整包=True, 畫師="{}", 句子=False,
    開頭="masterpiece, best quality", 不要=XL_NEG, 步數=28, cfg=5.0, 取樣="euler_ancestral", 排程="normal"),
```

## 畫師參考圖

參考圖沒有附在裡面。ComfyUI 開著時執行 `python 產生參考圖.py "wlop,rurudo"` 會畫出來放進視窗；不給名字就是畫全部（很久，可以中斷再接）。簡介裡的明暗、色調和「畫風明顯／中等／不明顯」是程式量 Anima 出的圖算出來的，只供參考；名單裡的名字不保證每個模型都認得。

## 授權

本專案的程式採 [MIT 授權](LICENSE)。各模型不包含在內，請照原作者的授權使用。
