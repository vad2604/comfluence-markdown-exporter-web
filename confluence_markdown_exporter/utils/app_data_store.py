import os
from pathlib import Path
from typing import List, Literal
from pydantic import BaseModel, SecretStr, AnyHttpUrl
from dotenv import load_dotenv

# Загружаем .env один раз при импорте
load_dotenv()

# === Вспомогательные функции ===
def _get_bool(env_var: str, default: bool = False) -> bool:
    val = os.getenv(env_var, "").strip().lower()
    return val in ("1", "true", "yes", "on")

def _get_int(env_var: str, default: int) -> int:
    val = os.getenv(env_var, "").strip()
    return int(val) if val.isdigit() else default

def _get_str(env_var: str, default: str = "") -> str:
    return os.getenv(env_var, default).strip()

def _get_path(env_var: str, default: str = ".") -> Path:
    return Path(_get_str(env_var, default))

# === Модели (только для структуры, без логики загрузки) ===

class ApiDetails(BaseModel):
    url: str  # оставляем str, чтобы избежать валидации AnyHttpUrl при пустом значении
    username: SecretStr
    api_token: SecretStr
    pat: SecretStr


class AuthConfig(BaseModel):
    confluence: ApiDetails
    jira: ApiDetails


class ExportConfig(BaseModel):
    output_path: Path
    page_href: Literal["absolute", "relative"]
    page_path: str
    attachment_href: Literal["absolute", "relative"]
    attachment_path: str
    attachment_export_all: bool
    page_breadcrumbs: bool
    filename_encoding: str
    filename_length: int
    include_document_title: bool


class ConnectionConfig(BaseModel):
    backoff_and_retry: bool
    backoff_factor: int
    max_backoff_seconds: int
    max_backoff_retries: int
    retry_status_codes: List[int]
    verify_ssl: bool


class ConfigModel(BaseModel):
    export: ExportConfig
    connection_config: ConnectionConfig
    auth: AuthConfig


def get_settings() -> ConfigModel:
    # === Auth ===
    confluence = ApiDetails(
        url=_get_str("CME_AUTH_CONFLUENCE_URL"),
        username=SecretStr(_get_str("CME_AUTH_CONFLUENCE_USERNAME")),
        api_token=SecretStr(_get_str("CME_AUTH_CONFLUENCE_API_TOKEN")),
        pat=SecretStr(_get_str("CME_AUTH_CONFLUENCE_PAT")),
    )
    jira = ApiDetails(
        url=_get_str("CME_AUTH_JIRA_URL"),
        username=SecretStr(_get_str("CME_AUTH_JIRA_USERNAME")),
        api_token=SecretStr(_get_str("CME_AUTH_JIRA_API_TOKEN")),
        pat=SecretStr(_get_str("CME_AUTH_JIRA_PAT")),
    )

    # === Export ===
    export = ExportConfig(
        output_path=_get_path("CME_EXPORT_OUTPUT_PATH", "."),
        page_href=_get_str("CME_EXPORT_PAGE_HREF", "relative"),  # type: ignore
        page_path=_get_str(
            "CME_EXPORT_PAGE_PATH",
            "{space_name}/{homepage_title}/{ancestor_titles}/{page_title}.md"
        ),
        attachment_href=_get_str("CME_EXPORT_ATTACHMENT_HREF", "relative"),  # type: ignore
        attachment_path=_get_str(
            "CME_EXPORT_ATTACHMENT_PATH",
            "{space_name}/attachments/{attachment_file_id}{attachment_extension}"
        ),
        attachment_export_all=_get_bool("CME_EXPORT_ATTACHMENT_EXPORT_ALL", False),
        page_breadcrumbs=_get_bool("CME_EXPORT_PAGE_BREADCRUMBS", True),
        filename_encoding=_get_str(
            "CME_EXPORT_FILENAME_ENCODING",
            '"<":"_",">":"_",":":"_","\\\\":"_","/":"_","|":"_","?":"_","*":"_","\\u0000":"_","[":"_","]":"_"'
        ),
        filename_length=_get_int("CME_EXPORT_FILENAME_LENGTH", 255),
        include_document_title=_get_bool("CME_EXPORT_INCLUDE_DOCUMENT_TITLE", True),
    )

    # === Connection ===
    conn = ConnectionConfig(
        backoff_and_retry=_get_bool("CME_CONN_BACKOFF_AND_RETRY", True),
        backoff_factor=_get_int("CME_CONN_BACKOFF_FACTOR", 2),
        max_backoff_seconds=_get_int("CME_CONN_MAX_BACKOFF_SECONDS", 60),
        max_backoff_retries=_get_int("CME_CONN_MAX_BACKOFF_RETRIES", 5),
        retry_status_codes=[413, 429, 502, 503, 504],  # можно вынести в env, если нужно
        verify_ssl=_get_bool("CME_CONN_VERIFY_SSL", True),
    )

    return ConfigModel(
        export=export,
        connection_config=conn,
        auth=AuthConfig(confluence=confluence, jira=jira),
    )