import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from src.core.config import settings
from src.core.redis import redis_client
from tests.conftest import auth_header

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


@pytest.fixture
def create(client, admin):
    async def make(name: str, **extra) -> dict:
        response = await client.post(
            "/category/create", json={"name": name, **extra}, headers=auth_header(admin)
        )
        assert response.status_code == 201, response.text
        return response.json()

    return make


async def test_crud(client, admin, create):
    headers = auth_header(admin)
    category = await create("Katta bo‘lim")
    assert category["slug"] == "katta-bolim"
    url = f"/category/{category['id']}"

    assert (await client.get(url)).json()["name"] == "Katta bo‘lim"
    response = await client.patch(url, json={"name": "Yangi"}, headers=headers)
    assert (response.json()["name"], response.json()["slug"]) == ("Yangi", "katta-bolim")
    # The cached answer was cleared by the update.
    assert (await client.get(url)).json()["name"] == "Yangi"

    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url)).status_code == 404


async def test_write_is_admin_only(client, user):
    assert (await client.post("/category/create", json={"name": "A"})).status_code == 401
    response = await client.post("/category/create", json={"name": "A"}, headers=auth_header(user))
    assert response.status_code == 403


async def test_list_pages_and_search(client, create):
    for name in ["Apple", "Banana", "Cherry 100%"]:
        await create(name)
    page = (await client.get("/category/list?page=2&size=2")).json()
    assert (page["total"], [c["name"] for c in page["items"]]) == (3, ["Cherry 100%"])
    found = (await client.get("/category/list", params={"search": "AN"})).json()
    assert [c["name"] for c in found["items"]] == ["Banana"]
    # "%" is searched as text, not as a wildcard.
    found = (await client.get("/category/list", params={"search": "%"})).json()
    assert found["total"] == 1


async def test_duplicate_slug(client, admin, create):
    await create("Apple")
    response = await client.post(
        "/category/create", json={"name": "apple"}, headers=auth_header(admin)
    )
    assert (response.status_code, response.json()["code"]) == (409, "slug_taken")


async def test_unknown_parent(client, admin):
    body = {"name": "A", "parent_id": 99}
    response = await client.post("/category/create", json=body, headers=auth_header(admin))
    assert (response.status_code, response.json()["code"]) == (404, "parent_not_found")


async def test_tree_and_cycle(client, admin, create):
    root = await create("Root")
    child = await create("Child", parent_id=root["id"])
    leaf = await create("Leaf", parent_id=child["id"])

    tree = (await client.get("/category/tree")).json()["items"]
    assert tree[0]["children"][0]["children"][0]["name"] == "Leaf"

    headers, url = auth_header(admin), f"/category/{root['id']}"
    for parent in (root, leaf):
        response = await client.patch(url, json={"parent_id": parent["id"]}, headers=headers)
        assert response.json()["code"] == "category_cycle"

    response = await client.delete(url, headers=headers)
    assert (response.status_code, response.json()["code"]) == (409, "category_has_children")

    response = await client.patch(
        f"/category/{leaf['id']}", json={"parent_id": None}, headers=headers
    )
    assert response.json()["parent_id"] is None


async def test_no_n_plus_one_and_cache(client, create, queries):
    root = await create("Root")
    for i in range(5):
        await create(f"Child {i}", parent_id=root["id"])
    queries.clear()
    response = await client.get(f"/category/{root['id']}")
    assert len(response.json()["children"]) == 5
    assert len(queries) == 2

    queries.clear()
    await client.get(f"/category/{root['id']}")
    assert queries == []


async def test_works_without_redis(client, create, monkeypatch):
    await create("Apple")

    async def fail(*args, **kwargs):
        raise RedisConnectionError

    monkeypatch.setattr(redis_client, "get", fail)
    assert (await client.get("/category/list")).json()["total"] == 1


async def test_image(client, admin, create):
    headers = auth_header(admin)
    category = await create("Apple")
    url = f"/category/{category['id']}/image"

    for _ in range(2):  # the second upload replaces the first file
        response = await client.put(url, files={"file": ("a.png", PNG)}, headers=headers)
        assert response.json()["image_url"].endswith(".png")
    assert len(list((settings.MEDIA_DIR / "categories").iterdir())) == 1

    bad = await client.put(url, files={"file": ("a.png", b"<script>")}, headers=headers)
    assert (bad.status_code, bad.json()["code"]) == (422, "invalid_file")

    await client.delete(f"/category/{category['id']}", headers=headers)
    assert list((settings.MEDIA_DIR / "categories").iterdir()) == []
