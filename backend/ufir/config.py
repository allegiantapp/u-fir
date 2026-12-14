"""Runtime settings, read from environment variables or the repo-root `.env` file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="UFIR_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = REPO_ROOT / "data"
    db_path: Path = REPO_ROOT / "data" / "ufir.db"

    # Which model backend powers AI features.
    #   offline - no model at all; rule-based and template fallbacks (free, the default)
    #   claude  - Anthropic API (paid; also requires paid_api_approved)
    #   local   - self-hosted model behind an OpenAI-compatible endpoint (Ollama / vLLM)
    llm_provider: Literal["offline", "claude", "local"] = "offline"

    # Spending guard: the Claude provider refuses every call unless the project owner
    # has explicitly set UFIR_PAID_API_APPROVED=true for a run.
    paid_api_approved: bool = False

    # Hard ceiling on what the Claude provider may spend in total on this computer (US dollars),
    # counted from the token usage it logs after every call. Once reached, every further call is
    # refused until the owner raises the limit.
    spend_limit_usd: float = 1.0

    # The Anthropic key may sit in .env (never committed). Without it the Anthropic library uses
    # its own sign-in (`ant auth login`) or the ANTHROPIC_API_KEY environment variable.
    anthropic_api_key: str | None = Field(default=None, validation_alias=AliasChoices("ANTHROPIC_API_KEY",
                                                                                     "UFIR_ANTHROPIC_API_KEY"))

    model_bulk: str = "claude-haiku-5-5"
    model_reasoning: str = "claude-opus-5-5"
    # The Assistant only. Kept apart from model_reasoning so that changing it never touches the
    # cached handwriting reads, whose cache key includes the model.
    model_chat: str = "claude-sonnet-5-5"

    local_base_url: str = "http://localhost:11434/v1"
    local_model: str = "qwen3:4b"

    jwt_secret: str = "ufir-demo-only-secret-change-me-before-any-pilot"

    # The department's test register (TESTDATA.xlsx, or the zip it came in). Found automatically in
    # DatSets/ when not set.
    dept_source: Path | None = None
    synthetic_seed: int = 20261021

    @property
    def reference_dir(self) -> Path:
        return self.data_dir / "reference"

    @property
    def synthetic_dir(self) -> Path:
        return self.data_dir / "synthetic"

    @property
    def export_dir(self) -> Path:
        """What the department would hand over. The only synthetic input the pipeline reads."""
        return self.synthetic_dir / "export"

    @property
    def answer_key_dir(self) -> Path:
        """Ground truth for evaluation. Read only by `ufir.evals`, never by the pipeline."""
        return self.synthetic_dir / "answer_key"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def eval_dir(self) -> Path:
        return self.data_dir / "eval"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"


@lru_cache
def get_settings() -> Settings:
    return Settings()
