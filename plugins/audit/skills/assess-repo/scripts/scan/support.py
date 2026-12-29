"""Download the public table of support dates, once per run."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

SUPPORT_DATES = "https://endoflife.date/api/v1/products/full/"
SUPPORT_TABLE = "end-of-support.json"
DOWNLOAD_LIMIT = 30_000_000


def download_support_dates() -> dict[str, Any]:
    with urllib.request.urlopen(SUPPORT_DATES, timeout=30) as answer:
        return json.loads(answer.read(DOWNLOAD_LIMIT))


def support_table(data: dict[str, Any]) -> str:
    """Keep names and dates only, one product per line, so that Grep finds a product with all its versions."""

    def ends(release: dict[str, Any]) -> Any:
        date = release.get("eolFrom") or ("ended" if release.get("isEol") else "supported, no date")
        return {"ends": date, "paid_extension_ends": release["eoesFrom"]} if release.get("eoesFrom") else date

    lines = [
        f"  {json.dumps(product['name'])}: "
        + json.dumps(
            {
                "also_called": [product["label"], *product["aliases"]],
                "support_ends": {release["name"]: ends(release) for release in product["releases"]},
            },
            ensure_ascii=False,
        )
        for product in data["result"]
    ]
    head = f' "source": "https://endoflife.date",\n "taken_on": {json.dumps(data["generated_at"][:10])},\n'
    return "{\n" + head + ' "products": {\n' + ",\n".join(lines) + "\n }\n}\n"


def save_support_dates(out: Path, offline: bool) -> dict[str, Any]:
    if offline:
        return {"status": "not downloaded", "reason": "--offline"}
    try:
        data = download_support_dates()
        table = support_table(data)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"status": "not downloaded", "reason": type(error).__name__}
    (out / SUPPORT_TABLE).write_text(table, encoding="utf-8")
    return {"status": "downloaded", "taken_on": data["generated_at"][:10], "products": len(data["result"])}
