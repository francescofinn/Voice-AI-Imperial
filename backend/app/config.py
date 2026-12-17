from pathlib import Path

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime environment overrides backend/.env. Provider settings are optional."""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        env_prefix="POLICY_DESK_",
        extra="ignore",
        hide_input_in_errors=True,
    )

    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    operator_token: SecretStr | None = Field(default=None, min_length=32)
    answer_database_url: SecretStr | None = Field(default=None, min_length=1)
    registry_database_url: SecretStr | None = Field(default=None, min_length=1)
    source_library_database_url: SecretStr | None = Field(default=None, min_length=1)
    pilot_library_token: SecretStr | None = Field(default=None, min_length=32)
    supabase_url: AnyHttpUrl | None = None
    supabase_publishable_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    answer_model: str | None = None
    embedding_model: str | None = None
    cloudflare_account_id: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{32}$")
    cloudflare_api_token: SecretStr | None = Field(default=None, min_length=1)
    transcription_model: str = Field(
        default="@cf/openai/whisper-large-v3-turbo", pattern=r"^@cf/[a-z0-9-]+/[a-z0-9.-]+$"
    )
    realtime_model: str | None = None
