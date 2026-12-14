from contextvars import ContextVar
from functools import lru_cache
from urllib.parse import urlparse

import httpx

from app.core.config import cfg

meter = ContextVar("meter", default=None)


class ProviderError(RuntimeError):
    pass


def remote(base):
    return urlparse(base).hostname not in ("localhost", "127.0.0.1", "::1")


def request(kind, base, key, body):
    if remote(base) and (not cfg.allow_remote or not base.startswith("https://")):
        raise ProviderError("外部供应商未授权或地址不符合 HTTPS 要求")
    if remote(base) and not key:
        raise ProviderError("未设置模型密钥")
    if not base or not body["model"]:
        raise ProviderError("请检查模型地址和名称")
    stats = meter.get()
    if stats is not None:
        if stats["calls"] >= stats["limit"]:
            raise ProviderError("请求预算已用完")
        stats["calls"] += 1
    try:
        resp = httpx.post(
            base.rstrip("/") + "/" + kind,
            json=body,
            timeout=cfg.timeout_seconds,
            trust_env=False,
            headers={"Authorization": "Bearer " + key} if key else {},
        )
        if resp.status_code in (401, 403):
            raise ProviderError("模型鉴权失败，请检查密钥或访问权限")
        if not resp.is_success:
            raise ProviderError(f"模型服务返回 HTTP {resp.status_code}")
        data = resp.json()
        usage = {
            k: v
            for k, v in (data.get("usage") or {}).items()
            if k in ("prompt_tokens", "completion_tokens", "total_tokens") and type(v) is int
        }
        if stats is not None:
            stats["usage"].append([kind, usage])
        if kind == "embeddings":
            values = sorted(data["data"], key=lambda x: x["index"])
            if [x["index"] for x in values] != list(range(len(body["input"]))):
                raise ValueError
            return [item["embedding"] for item in values], usage
        text = data["choices"][0]["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError
        for secret in (cfg.embedding_api_key, cfg.llm_api_key):
            if secret.get_secret_value():
                text = text.replace(secret.get_secret_value(), "[已隐藏]")
        return text[:10000], usage
    except httpx.TimeoutException:
        raise ProviderError("模型请求超时") from None
    except httpx.HTTPError:
        raise ProviderError("模型服务连接失败，请检查本地服务或网络") from None
    except (IndexError, ValueError, KeyError, TypeError, AttributeError):
        raise ProviderError("模型返回格式不兼容") from None


@lru_cache(12)
def probe(kind, model, base):
    # Never probe with actual user content, never assume tool or JSON mode.
    if kind == "embeddings":
        vectors, _ = request(
            kind, base, cfg.embedding_api_key.get_secret_value(), dict(model=model, input=["test"])
        )
        return len(vectors[0])
    request(
        kind,
        base,
        cfg.llm_api_key.get_secret_value(),
        dict(
            model=model,
            messages=[dict(role="system", content="Reply OK"), dict(role="user", content="test")],
            max_tokens=8,
            temperature=0,
        ),
    )
    return True


def complete(system, user, model=None, max_tokens=320):
    model = model or cfg.llm_model
    probe("chat/completions", model, cfg.llm_base_url)
    body = dict(
        model=model,
        messages=[dict(role="system", content=system), dict(role="user", content=user)],
        max_tokens=max_tokens,
        temperature=0,
    )
    return request("chat/completions", cfg.llm_base_url, cfg.llm_api_key.get_secret_value(), body)
