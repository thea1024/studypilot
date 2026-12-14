#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p .cache
export UV_CACHE_DIR="$PWD/.cache/uv"
if ! test -x .bootstrap/bin/uv; then
  python3 -m venv .bootstrap
  .bootstrap/bin/python -m pip install --disable-pip-version-check uv==0.13.15
fi
if ! test -x .venv/bin/python; then
  .bootstrap/bin/uv venv --python 3.12 .venv
fi
.bootstrap/bin/uv pip install --python .venv/bin/python -r backend/requirements.txt
npm --prefix frontend ci --cache "$PWD/.cache/npm" --no-audit --no-fund
if [[ "$(uname -s)" == "Darwin" ]] && command -v swiftc >/dev/null && [[ ! -x .cache/recognize || scripts/recognize.swift -nt .cache/recognize ]]; then
  mkdir -p .cache/swift
  swiftc -module-cache-path "$PWD/.cache/swift" scripts/recognize.swift -o .cache/recognize || echo 'Vision 未安装，将保留 PDF 文字层和解析警告'
fi
if [[ ! -d '/Applications/Google Chrome.app' ]] && [[ -z "${CHROME_PATH:-}" ]]; then
  (cd frontend && ./node_modules/.bin/playwright install chromium)
fi
if [[ "${SKIP_MODELS:-0}" != 1 ]]; then .venv/bin/python scripts/models.py bge;fi
if [[ "${1:-}" == --local-model ]]; then
  test "$(uname -sm)" = "Darwin arm64" || { echo 'MLX 需要 Apple Silicon';exit 1; }
  .venv/bin/python scripts/models.py qwen
  if ! test -x .venv-mlx/bin/python;then .bootstrap/bin/uv venv --python .venv/bin/python .venv-mlx;fi
  .bootstrap/bin/uv pip install --python .venv-mlx/bin/python -r backend/requirements-mlx.txt
  if [[ ! -e .env ]];then
    printf '%s\n' 'LLM_PROVIDER=compatible' 'LLM_BASE_URL=http://127.0.0.1:8081/v1' 'LLM_MODEL=Qwen2.5-1.5B-Instruct-4bit' 'ALLOW_REMOTE=false' >.env
  else echo '已保留现有 .env，详见 README 的本地模型设置。';fi
fi
echo '安装完成。运行 make dev 启动知航。'
