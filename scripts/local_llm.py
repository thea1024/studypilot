"""Optional offline Apple Silicon model server. Only one fixed model and endpoint."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
from mlx_lm import generate, load
from mlx_lm.sample_utils import make_sampler

name = "Qwen2.5-1.5B-Instruct-4bit"
model, tokenizer = load(str(Path(__file__).resolve().parents[1] / ".cache/qwen"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if (
            self.path != "/v1/chat/completions"
            or self.headers.get("Origin")
            or self.headers.get_content_type() != "application/json"
        ):
            self.send_error(403)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n < 180000:
                raise ValueError
            data = json.loads(self.rfile.read(n))
            if data["model"] != name:
                raise ValueError
            prompt = tokenizer.apply_chat_template(
                data["messages"], tokenize=False, add_generation_prompt=True
            )
            tokens = len(tokenizer.encode(prompt))
            if tokens > 9500:
                raise ValueError
            answer = generate(
                model,
                tokenizer,
                prompt=prompt,
                max_tokens=min(512, int(data.get("max_tokens", 300))),
                sampler=make_sampler(temp=0.0),
                verbose=False,
            )
            out = len(tokenizer.encode(answer))
            body = json.dumps(
                {
                    "model": name,
                    "choices": [{"message": {"role": "assistant", "content": answer}}],
                    "usage": {
                        "prompt_tokens": tokens,
                        "completion_tokens": out,
                        "total_tokens": tokens + out,
                    },
                }
            ).encode()
        except (
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            IndexError,
            OverflowError,
        ):
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("127.0.0.1", 8081), Handler).serve_forever()
