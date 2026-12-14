from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / ".cache"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", env_ignore_empty=True)
    data_dir: Path = ROOT / "data"
    seed_demo: bool = True
    ocr: bool = True
    embedding_provider: Literal["auto", "bge", "hash", "compatible"] = "auto"
    embedding_api_key: SecretStr = SecretStr("")
    embedding_base_url: str = ""
    embedding_model: str = ""
    embedding_revision: str = "1"
    llm_provider: Literal["extract", "compatible"] = "extract"
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = "http://127.0.0.1:8081/v1"
    llm_model: str = ""
    eval_model: str = ""
    rerank_model: str = ""
    allow_remote: bool = False
    timeout_seconds: float = Field(45, ge=1, le=180)
    eval_max_requests: int = Field(100, ge=0)
    input_usd_per_million: float | None = None
    output_usd_per_million: float | None = None
    embedding_usd_per_million: float | None = None

    @property
    def data(self):
        return (ROOT / self.data_dir).resolve()

    @property
    def encoder(self):
        if self.embedding_provider == "auto":
            return "bge" if (CACHE / "bge/model.onnx").is_file() else "hash"
        return self.embedding_provider


cfg = Settings()
MAX_BYTES = 32 * 1024**2
