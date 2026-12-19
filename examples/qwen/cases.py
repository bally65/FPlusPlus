"""Public prompts and pinning for the offline Qwen3 benchmark."""
from pathlib import Path
import hashlib
import os

PINS = {
    "0.6": ("73e3e38d981303bc594367cd910ea6eb48349da8",
            "392e8d466d56100ada00eb82031fb854297fc9e389b7d303eba3af114e87bce2"),
    "1.7": ("3b1b1768f8f8cf8351c712464f906e86c2b8269e",
            "0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f"),
    "8": ("545dc4251c05440727734bcd94334791f6ab0192",
          "f2d29621aab300336ad645567ff38c42aac755513006ef4e8a579cf7ef5256d8"),
}
PROMPTS = {
    "sky": "請用三句話解釋為什麼天空是藍色的。",
    "river": "Explain how a river forms a delta in words a child can understand.",
    "code": "Write Python code to implement binary search with unit tests.",
    "count": "從 1 數到 100，每行一個數字，不要說明。",
    "copy": "請完整照抄下面這段文字，不要加說明。\n" +
            "能量守恆定律指出，孤立系統的總能量不隨時間改變。光合作用將光能轉換成化學能。" * 4,
    "report": "請讀完全部觀測，找出氣溫最高與最低的站名及溫度，並說明溫差。\n" + "".join(
        f"第{i+1}站，氣溫 {(37*i+19)%83-18} 度，相對溼度 {(41*i+13)%68+28}%。\n" for i in range(64)
    ),
}


def snapshot(size, verify=True):
    home = Path(os.environ.get("HF_HOME", Path.home()/".cache/huggingface"))
    hub = Path(os.environ.get("HF_HUB_CACHE", home/"hub"))
    revision, expected = PINS[size]
    directory = hub/f"models--mlx-community--Qwen3-{size}B-4bit"/"snapshots"/revision
    if verify:
        with (directory/"model.safetensors").open("rb") as stream:
            sha = hashlib.sha256()
            for data in iter(lambda: stream.read(8*1024**2), b""):
                sha.update(data)
            if sha.hexdigest() != expected:
                raise ValueError(f"weight digest mismatch for {size}B")
    return directory
