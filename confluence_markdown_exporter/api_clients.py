import logging
import os
from functools import lru_cache
from typing import Any

import questionary
import requests
from atlassian import Confluence as ConfluenceApiSdk
from atlassian import Jira as JiraApiSdk
from questionary import Style

from confluence_markdown_exporter.utils.app_data_store import ApiDetails
from confluence_markdown_exporter.utils.app_data_store import get_settings
from confluence_markdown_exporter.utils.config_interactive import main_config_menu_loop
from confluence_markdown_exporter.utils.type_converter import str_to_bool

DEBUG: bool = str_to_bool(os.getenv("DEBUG", "False"))

logger = logging.getLogger(__name__)

_confluence_instance = None

def get_confluence() -> ConfluenceApiSdk:
    global _confluence_instance
    if _confluence_instance is None:
        _confluence_instance = get_confluence_instance()
    return _confluence_instance

def response_hook(
    response: requests.Response, *_args: object, **_kwargs: object
) -> requests.Response:
    """Log response headers when requests fail."""
    if not response.ok:
        logger.warning(
            f"Request to {response.url} failed with status {response.status_code}"
            f"Response headers: {dict(response.headers)}"
        )
    return response


class ApiClientFactory:
    """Factory for creating authenticated Confluence and Jira API clients with retry config."""

    def __init__(self, connection_config: dict[str, Any]) -> None:
        self.connection_config = connection_config

    def create_confluence(self, auth: ApiDetails) -> ConfluenceApiSdk:
        try:
            auth_kwargs = {}
            if auth.pat.get_secret_value():
                auth_kwargs["token"] = auth.pat.get_secret_value()
            else:
                auth_kwargs["username"] = auth.username.get_secret_value()
                auth_kwargs["password"] = auth.api_token.get_secret_value()

            instance = ConfluenceApiSdk(
                url=str(auth.url),
                verify_ssl=False,
                **auth_kwargs,
            )
            instance.get_all_spaces(limit=1)
            return instance

        except Exception as e:
            msg = f"Confluence connection failed: {e}"
            raise ConnectionError(msg) from e

    def create_jira(self, auth: ApiDetails) -> JiraApiSdk:
        try:
            instance = JiraApiSdk(
                url=str(auth.url),
                username=auth.username.get_secret_value() if auth.api_token else None,
                password=auth.api_token.get_secret_value() if auth.api_token else None,
                token=auth.pat.get_secret_value() if auth.pat else None,
                **self.connection_config,
            )
            instance.get_all_projects()
        except Exception as e:
            msg = f"Jira connection failed: {e}"
            raise ConnectionError(msg) from e
        return instance


def get_confluence_instance() -> ConfluenceApiSdk:
    settings = get_settings()
    auth = settings.auth
    connection_config = settings.connection_config

    if not auth.confluence.url:
        raise ValueError("Confluence URL is not configured. Please set CME_AUTH_CONFLUENCE_URL in .env")

    try:
        confluence = ApiClientFactory(connection_config).create_confluence(auth.confluence)
        return confluence
    except ConnectionError as e:
        raise RuntimeError(
            "Failed to connect to Confluence. Please check your .env configuration: "
            "CME_AUTH_CONFLUENCE_URL, CME_AUTH_CONFLUENCE_USERNAME, CME_AUTH_CONFLUENCE_API_TOKEN"
        ) from e

@lru_cache(maxsize=1)
def get_jira_instance() -> JiraApiSdk:
    """Get authenticated Jira API client using current settings with required authentication."""
    settings = get_settings()
    auth = settings.auth
    connection_config = settings.connection_config.model_dump()

    while True:
        try:
            jira = ApiClientFactory(connection_config).create_jira(auth.jira)
            break
        except ConnectionError:
            # Ask if user wants to use Confluence credentials for Jira
            use_confluence = questionary.confirm(
                "Jira connection failed. Use the same authentication as for Confluence?",
                default=False,
                style=Style([("question", "fg:yellow")]),
            ).ask()
            if use_confluence:
                settings = get_settings()
                auth = settings.auth
                continue

            questionary.print(
                "Redirecting to Jira authentication config...",
                style="fg:red bold",
            )
            main_config_menu_loop("auth.jira")
            settings = get_settings()
            auth = settings.auth

    if DEBUG:
        jira.session.hooks["response"] = [response_hook]

    return jira
