import pytest

from tests.test_api import admin, client  # noqa: F401


@pytest.mark.parametrize("q", ["show all reseacher name in directory", "show all researchers", "list everyone",
                               "xyzzy nonsense words", "%_' OR 1=1 --"])
def test_generic_or_odd_queries_never_error(client, q):  # noqa: F811
    r = client.post("/api/search", json={"q": q}, headers=admin(client))
    assert r.status_code == 200, r.text


def test_generic_query_lists_everyone(client):  # noqa: F811
    h = admin(client)
    everyone = client.post("/api/search", json={"q": ""}, headers=h).json()["total"]
    assert everyone > 0
    for q in ("show all reseacher name in directory", "show everyone", "list all researchers"):
        assert client.post("/api/search", json={"q": q}, headers=h).json()["total"] == everyone
