from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# Импорты из вашего пакета
from confluence_markdown_exporter import __version__
from confluence_markdown_exporter.utils.app_data_store import get_settings
from confluence_markdown_exporter.utils.type_converter import str_to_bool
from confluence_markdown_exporter.confluence import Page

app = FastAPI(
    title="Confluence Markdown Exporter API",
    description="Export Confluence pages to Markdown via API",
    version=__version__,
)
settings = get_settings()  # конфиг загружается один раз при старте

DEBUG: bool = str_to_bool(os.getenv("DEBUG", "False"))




@app.get("/export/page-text", summary="Export a single Confluence page as Markdown text")
def export_page_as_text(page_input: str):
    """
    Принимает ID страницы (число) или URL.
    Возвращает содержимое страницы в формате Markdown как plain text.
    """
    if page_input.isdigit():
        page = Page.from_id(int(page_input))
    else:
        page = Page.from_url(page_input)

    if page.title == "Page not accessible":
        raise HTTPException(status_code=404, detail="Page not accessible or not found")

    return page.markdown


# === (Опционально) другие эндпоинты для массового экспорта на диск ===

class PagesExportRequest(BaseModel):
    pages: List[str]
    output_path: Optional[str] = None


@app.post("/export/pages", include_in_schema=False)  # скрыт, если не нужен
def export_pages_to_disk(request: PagesExportRequest):
    output_path = Path(request.output_path) if request.output_path else None

    for page_input in request.pages:
        page = Page.from_id(int(page_input)) if page_input.isdigit() else Page.from_url(page_input)
        page.export()
    return {"status": "success", "exported": len(request.pages)}


@app.get("/version")
def get_version():
    return {"version": __version__}

def main():
    uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    main()