from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.conftest import sign_up

V1 = "/api/v1"


def add(client: TestClient, slug: str, **extra):
    return client.post(f"{V1}/cards", json={"card_slug": slug, **extra})


def test_search_matches_bank_name_and_network(user_client: TestClient):
    items = user_client.get(f"{V1}/cards/catalog", params={"q": "aurora gold"}).json()["items"]
    assert [i["slug"] for i in items] == ["aurora-voyager-gold-visa"]
    assert items[0]["is_demo"] and items[0]["verification"]["state"] == "VERIFIED"
    only_dune = user_client.get(f"{V1}/cards/catalog", params={"issuer": "DUNE"}).json()["items"]
    assert [i["name"] for i in only_dune] == ["DineOut"]
    assert user_client.get(f"{V1}/cards/catalog", params={"q": "100%_"}).json()["items"] == []


def test_real_cards_have_no_invented_rates(user_client: TestClient):
    items = user_client.get(f"{V1}/cards/catalog").json()["items"]
    real = [i for i in items if not i["is_demo"]]
    assert real and all(i["verification"]["state"] == "NOT_VERIFIED" for i in real)
    details = user_client.get(f"{V1}/cards/catalog/{real[0]['slug']}").json()
    assert details["terms"] is None and details["official_product_url"].startswith("https://")


def test_details_quote_the_source(user_client: TestClient):
    card = user_client.get(f"{V1}/cards/catalog/aurora-voyager-gold-visa").json()
    base = card["terms"]["earning"][0]
    assert base["rate"] == "5 points per ₹200"
    assert "5 reward points per ₹200" in base["source"]["quote"]
    bonus = card["terms"]["earning"][1]
    assert bonus["cap"] == "5,000 points per calendar month"
    assert bonus["conditions"] == ["at StyleStreet (demo), GadgetHub (demo) or SkyTrip (demo)"]
    assert [h["version_number"] for h in card["history"]] == [2, 1]
    assert card["history"][1]["valid_to"] == "2026-07-01"


def test_add_edit_remove_card(user_client: TestClient):
    created = add(user_client, "boreal-clickmax-visa", statement_day=12)
    assert created.status_code == 201
    card_id = created.json()["id"]
    assert add(user_client, "boreal-clickmax-visa").status_code == 409
    assert user_client.get(f"{V1}/users/me").json()["onboarded"] is True

    changed = user_client.patch(f"{V1}/cards/{card_id}", json={"nickname": "Online card"}).json()
    assert (changed["nickname"], changed["statement_day"]) == ("Online card", 12)
    assert user_client.delete(f"{V1}/cards/{card_id}").status_code == 204
    assert user_client.get(f"{V1}/cards").json() == []
    assert user_client.delete(f"{V1}/cards/{card_id}").status_code == 404
    assert add(user_client, "boreal-clickmax-visa").status_code == 201


def test_card_numbers_are_refused(user_client: TestClient):
    response = add(user_client, "boreal-clickmax-visa", nickname="4111 1111 1111 1111")
    assert response.status_code == 422
    assert "4111" not in response.text
    assert add(user_client, "boreal-clickmax-visa", card_number="1").status_code == 422
    assert add(user_client, "no-such-card").status_code == 404


def test_users_cannot_touch_each_others_cards(new_client: Callable[[], TestClient]):
    first, second = sign_up(new_client(), "one@example.com"), sign_up(new_client(), "two@example.com")
    card_id = add(first, "boreal-clickmax-visa").json()["id"]
    assert second.get(f"{V1}/cards/{card_id}/details").status_code == 404
    assert second.patch(f"{V1}/cards/{card_id}", json={"nickname": "x"}).status_code == 404
    assert second.delete(f"{V1}/cards/{card_id}").status_code == 404
    assert len(first.get(f"{V1}/cards").json()) == 1


def test_merchants_and_categories(user_client: TestClient, client: TestClient):
    found = user_client.get(f"{V1}/merchants", params={"q": "mmt"}).json()
    assert [m["slug"] for m in found] == ["makemytrip"]
    keys = [c["key"] for c in user_client.get(f"{V1}/categories").json()]
    assert keys[0] == "SMARTPHONES" and keys[-1] == "OTHER"


def test_catalogue_needs_login(client: TestClient):
    assert client.get(f"{V1}/cards/catalog").status_code == 401
    assert client.get(f"{V1}/merchants").status_code == 401
