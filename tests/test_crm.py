import json

import httpx

from app.crm import save_to_hubspot

CONTENT = {"name": "Tinleaf Tea", "subject": "s", "body": "b", "facts": [{"claim": "c", "sentence": "Our inbox is full.", "url": "u"}]}


def hubspot(there):
    calls = []

    def answer(request):
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"results": there})
        assert "Our inbox is full." in json.loads(request.content)["properties"]["description"]
        return httpx.Response(200, json={"id": "9"})
    return httpx.Client(transport=httpx.MockTransport(answer)), calls


def test_a_new_company_is_added_and_a_known_one_updated():
    client, calls = hubspot([])
    assert save_to_hubspot("tinleaf.example", CONTENT, "t", client) == "added" and calls[-1][0] == "POST"
    client, calls = hubspot([{"id": "7"}])
    assert save_to_hubspot("tinleaf.example", CONTENT, "t", client) == "updated" and calls[-1] == ("PATCH", "/crm/v3/objects/companies/7")
