from functools import lru_cache
from hashlib import blake2b, sha256

import numpy as np

from app.core.config import CACHE, cfg
from app.providers.compatible import ProviderError, probe, request
from app.rag.chunking import terms, tokenizer


def identity():
    if cfg.encoder == "bge":
        return "bge-small-zh-v1.5@75c43b0/cls-mean-v1"
    if cfg.encoder == "hash":
        return "dev-hash@1"
    base = sha256(cfg.embedding_base_url.encode()).hexdigest()[:12]
    return f"{cfg.embedding_model}@{cfg.embedding_revision}/{base}"


@lru_cache(1)
def session():
    import onnxruntime as rt

    rt.disable_telemetry_events()
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    return rt.InferenceSession(str(CACHE / "bge/model.onnx"), opts, providers=["CPUExecutionProvider"])


def local(texts):
    if not tokenizer():
        raise ProviderError("缺少 BGE 文件，请运行 make models")
    # Long experiments use mean aggregation over 510-token segments.
    segments = []
    owners = []
    for idx, text in enumerate(texts):
        ids = tokenizer().encode(text, add_special_tokens=False).ids
        for i in range(0, max(1, len(ids)), 510):
            segments.append([101] + ids[i : i + 510] + [102])
            owners.append(idx)
    results = np.zeros((len(texts), 512), dtype=np.float32)
    for i in range(0, len(segments), 10):
        group = segments[i : i + 10]
        matrix = np.zeros((len(group), max(map(len, group))), dtype=np.int64)
        for k, seq in enumerate(group):
            matrix[k, : len(seq)] = seq
        vectors = session().run(
            None,
            dict(
                input_ids=matrix,
                attention_mask=(matrix != 0).astype(np.int64),
                token_type_ids=np.zeros_like(matrix),
            ),
        )[0][:, 0, :]
        for k, v in enumerate(vectors):
            results[owners[i + k]] += v
    return results


def encode(texts):
    usage = None
    if cfg.encoder == "bge":
        vectors = local(texts)
    elif cfg.encoder == "hash":
        vectors = np.zeros((len(texts), 1024), dtype=np.float32)
        for row, text in zip(vectors, texts):
            for word in terms(text) or [text]:
                row[int.from_bytes(blake2b(word.encode(), digest_size=4).digest()) % 1024] += 1
    else:
        dim = probe("embeddings", cfg.embedding_model, cfg.embedding_base_url)
        values, usage = request(
            "embeddings",
            cfg.embedding_base_url,
            cfg.embedding_api_key.get_secret_value(),
            dict(model=cfg.embedding_model, input=texts),
        )
        try:
            vectors = np.array(values, dtype=np.float32)
        except ValueError:
            raise ProviderError("向量格式异常") from None
        if vectors.shape != (len(texts), dim):
            raise ProviderError("向量维度不一致，请重建索引")
    norm = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.isfinite(vectors).all() or not norm.all():
        raise ProviderError("向量无效")
    return vectors / norm, usage
