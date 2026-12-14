from contextlib import contextmanager
from time import perf_counter

from app.providers.compatible import ProviderError


class Trace:
    def __init__(self):
        self.stages = []

    @contextmanager
    def step(self, name, inputs, params=None, model=None, skip=False):
        item = dict(
            name=name,
            input=inputs,
            params=params or {},
            model=model,
            status="skipped" if skip else "ok",
            output=None,
            usage=None,
            error=None,
        )
        self.stages.append(item)
        start = perf_counter()
        try:
            yield item
        except Exception as exc:
            item.update(
                status="error", error=str(exc) if isinstance(exc, ProviderError) else "该阶段未完成"
            )
            raise
        finally:
            item["ms"] = round(1000 * (perf_counter() - start), 3)
