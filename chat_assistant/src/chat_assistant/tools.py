"""Gedeelde tool-logica — gebruikt door zowel de MCP server als de chat API."""

import json
from pathlib import Path
from typing import Annotated

from arcade_mcp_server import Context

KB_PATH = Path(__file__).parent / "knowledge_base.json"


def load_kb() -> dict:
    if KB_PATH.exists():
        return json.loads(KB_PATH.read_text(encoding="utf-8"))
    return {
        "company_name": "Ons Bedrijf",
        "faq": [],
        "products": [],
        "contact": {},
        "openingstijden": {},
    }


def search_knowledge_base(
    query: Annotated[str, "De vraag of het onderwerp om op te zoeken in de kennisbank"],
) -> str:
    """Zoek relevante informatie op in de kennisbank van het bedrijf (FAQ, producten, diensten)."""
    kb = load_kb()
    results = []
    q = query.lower()

    for item in kb.get("faq", []):
        if any(
            w in item.get("question", "").lower() or w in item.get("answer", "").lower()
            for w in q.split()
        ):
            results.append(f"V: {item['question']}\nA: {item['answer']}")

    for product in kb.get("products", []):
        if any(
            w in product.get("name", "").lower() or w in product.get("description", "").lower()
            for w in q.split()
        ):
            results.append(
                f"Product: {product['name']}\n{product['description']}\nPrijs: {product.get('price', 'op aanvraag')}"
            )

    return (
        "\n\n".join(results)
        if results
        else "Geen specifieke informatie gevonden. Verwijs de klant naar de contactpagina."
    )


def get_company_info() -> str:
    """Haal basisinformatie op over het bedrijf: naam, contactgegevens en openingstijden."""
    kb = load_kb()
    return json.dumps(
        {
            "naam": kb.get("company_name"),
            "contact": kb.get("contact", {}),
            "openingstijden": kb.get("openingstijden", {}),
        },
        ensure_ascii=False,
        indent=2,
    )


async def escalate_to_human(
    context: Context,
    naam: Annotated[str, "Naam van de klant"],
    vraag: Annotated[str, "De vraag of het probleem waarvoor hulp nodig is"],
    email: Annotated[str, "Email van de klant voor opvolging (optioneel)"] = "",
) -> str:
    """Stuur een notificatie naar het bedrijf dat een klant persoonlijke hulp nodig heeft."""
    await context.log.info(f"Escalatie aangevraagd voor klant: {naam}")
    # TODO: stuur hier een email of Slack bericht naar het bedrijf
    return (
        f"Bedankt {naam}! Een medewerker neemt zo snel mogelijk contact op"
        f"{' via ' + email if email else ''}."
    )
