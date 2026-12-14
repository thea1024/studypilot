import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import chat, evaluation, library, retrieval
from app.models.db import init
from app.providers.compatible import ProviderError


@asynccontextmanager
async def lifespan(app):
    init()
    from app.services.seed import seed

    seed()
    yield


app = FastAPI(title="StudyPilot · 知航", version="1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and not re.fullmatch(r"http://(127\.0\.0\.1|localhost):(5173|8000|5174|8001)", origin):
        return JSONResponse({"detail": "仅允许本地工作台访问"}, 403)
    if request.headers.get("transfer-encoding"):
        return JSONResponse({"detail": "需要明确请求长度"}, 411)
    if request.method in ("POST", "PUT", "PATCH") and int(request.headers.get("content-length") or 0) > (
        33 * 1024**2 if request.url.path.endswith("/documents") else 128 * 1024
    ):
        return JSONResponse({"detail": "请求体超过限制"}, 413)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    return result


@app.exception_handler(ProviderError)
def failed(request, exc):
    return JSONResponse({"detail": str(exc)}, 502)


@app.exception_handler(RequestValidationError)
def invalid(request, exc):
    return JSONResponse({"detail": "请检查输入、文件类型和实验参数。"}, 422)


app.include_router(library.router, prefix="/api")
app.include_router(retrieval.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(evaluation.router, prefix="/api")
