"""Puts an approved company into HubSpot. Used only if HUBSPOT_TOKEN is set, so the open demo never touches a real CRM.

It looks for the company first. If it is already there, it is updated and not added a second time.
"""
import httpx

API = "https://api.hubapi.com/crm/v3/objects/companies"


def as_text(content: dict) -> str:
    facts = "\n".join(f"[{i}] {f['claim']}: \"{f['sentence']}\" (https://{f['url']})" for i, f in enumerate(content["facts"], 1))
    return f"Found by Footnote, approved by a person.\n\nProof\n{facts}\n\nDraft email: {content['subject']}\n{content['body']}"


def save_to_hubspot(shop: str, content: dict, token: str, client: httpx.Client | None = None) -> str:
    client = client or httpx.Client(timeout=20)
    head = {"Authorization": f"Bearer {token}"}
    found = client.post(f"{API}/search", headers=head, json={"filterGroups": [{"filters": [{"propertyName": "domain", "operator": "EQ", "value": shop}]}], "limit": 1})
    found.raise_for_status()
    data = {"properties": {"name": content["name"], "domain": shop, "description": as_text(content)}}
    if there := found.json()["results"]:
        client.patch(f"{API}/{there[0]['id']}", headers=head, json=data).raise_for_status()
        return "updated"
    client.post(API, headers=head, json=data).raise_for_status()
    return "added"
