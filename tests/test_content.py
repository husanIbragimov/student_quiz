import pytest

from src.apps.content.defaults import DEFAULT_PAGES
from src.apps.content.models import ContentKind
from tests.conftest import question

PAGE = {
    "kind": "guide",
    "position": 1,
    "title": {"uz": "Sarlavha", "ru": "Заголовок", "en": "Title"},
    "body": {"uz": "Matn", "ru": "Текст", "en": "Text"},
}


async def test_page_is_shown_in_user_language(api, admin, stranger):
    assert (await api("POST", "/admin/content", PAGE, admin)).status_code == 201
    for language, title in (("uz", "Sarlavha"), ("ru", "Заголовок")):
        await api("PATCH", "/users/me", {"language": language}, stranger)
        pages = (await api("GET", "/content/guide", as_user=stranger)).json()
        assert [(p["title"], p["body"]) for p in pages] == [(title, PAGE["body"][language])]
    assert (await api("GET", "/content/terms")).json() == []
    assert (await api("GET", "/content/nothing")).status_code == 422


async def test_order_update_delete(api, admin):
    first = (await api("POST", "/admin/content", PAGE | {"position": 2}, admin)).json()
    second = (await api("POST", "/admin/content", PAGE | {"position": 1}, admin)).json()
    ids = [p["id"] for p in (await api("GET", "/content/guide")).json()]
    assert ids == [second["id"], first["id"]]

    changed = {"title": PAGE["title"] | {"uz": "Yangi"}}
    path = f"/admin/content/{first['id']}"
    assert (await api("PATCH", path, changed, admin)).json()["title"]["uz"] == "Yangi"
    assert (await api("DELETE", path, as_user=admin)).status_code == 204
    assert (await api("PATCH", path, changed, admin)).status_code == 404
    assert len((await api("GET", "/admin/content", as_user=admin)).json()) == 1


@pytest.mark.parametrize("title", [{"uz": "a", "ru": "b"}, {"uz": " ", "ru": "b", "en": "c"}])
async def test_every_language_is_required(api, admin, title):
    response = await api("POST", "/admin/content", PAGE | {"title": title}, admin)
    assert response.status_code == 422


async def test_admin_only(api):
    for method, path, body in [
        ("GET", "/admin/content", None),
        ("POST", "/admin/content", PAGE),
        ("PATCH", "/admin/content/1", {}),
        ("DELETE", "/admin/content/1", None),
        ("GET", "/admin/quizzes", None),
        ("PATCH", "/admin/quizzes/1", {"is_hidden": True}),
    ]:
        assert (await api(method, path, body)).status_code == 403, path


async def test_admin_hides_a_quiz(api, admin, stranger, make_quiz):
    quiz = await make_quiz([question()])
    await api("POST", f"/quizzes/{quiz['id']}/publish")
    path, url = f"/admin/quizzes/{quiz['id']}", f"/quizzes/by-code/{quiz['code']}"

    found = (await api("GET", "/admin/quizzes?search=MATEM", as_user=admin)).json()
    assert [q["id"] for q in found["items"]] == [quiz["id"]]
    assert (await api("PATCH", path, {"is_hidden": True}, admin)).status_code == 200
    assert (await api("GET", url, as_user=stranger)).status_code == 404
    await api("PATCH", path, {"is_hidden": False}, admin)
    assert (await api("GET", url, as_user=stranger)).status_code == 200
    assert (await api("PATCH", "/admin/quizzes/999", {"is_hidden": True}, admin)).status_code == 404


def test_default_pages_are_complete():
    assert {page["kind"] for page in DEFAULT_PAGES} == set(ContentKind)
    for page in DEFAULT_PAGES:
        for field in ("title", "body"):
            assert set(page[field]) == {"uz", "ru", "en"}
            assert all(text.strip() for text in page[field].values())
