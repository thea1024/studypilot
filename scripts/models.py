"""Download public weights only. No telemetry or user data sent."""

import hashlib
import subprocess
import sys
from pathlib import Path

models = {
    "bge": (
        "Xenova/bge-small-zh-v1.5",
        "75c43b069aac4d136ba6bc1122f995fedcfd2781",
        "69a0b846f4f116b5e6aabf9546ea6754d02264f3211a13a1bd69b31b8040749a",
        "tokenizer.json onnx/model.onnx",
    ),
    "qwen": (
        "mlx-community/Qwen2.5-1.5B-Instruct-4bit",
        "8b403126fc14f14cfc99bb4cfa72ecbc129ea677",
        "0979f33d1bc58afcf696d13f57977644e7b11a6f0eec3e631d8e9463d18c0717",
        "config.json tokenizer_config.json special_tokens_map.json added_tokens.json merges.txt vocab.json tokenizer.json model.safetensors.index.json model.safetensors",
    ),
}
for key in sys.argv[1:]:
    repo, rev, sha, files = models[key]
    folder = Path(__file__).resolve().parents[1] / ".cache" / key
    folder.mkdir(parents=True, exist_ok=True)
    for name in files.split():
        path = folder / Path(name).name
        if path.exists():
            continue
        print("Downloading", name, flush=True)
        temp = path.with_suffix(path.suffix + ".part")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "900",
                "--retry",
                "3",
                "-C",
                "-",
                f"https://huggingface.co/{repo}/resolve/{rev}/{name}",
                "-o",
                str(temp),
            ],
            check=True,
        )
        if name.endswith((".onnx", ".safetensors")):
            with temp.open("rb") as src:
                if hashlib.file_digest(src, "sha256").hexdigest() != sha:
                    raise RuntimeError("Weight integrity check failed")
        temp.replace(path)
