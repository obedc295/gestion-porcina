from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200


def _create_ingredient(client: TestClient, name: str) -> dict:
    response = client.post("/api/v1/catalog/ingredients", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _purchase(client: TestClient, ingredient_id: str, quantity: str, price: str) -> None:
    response = client.post(
        "/api/v1/catalog/purchases",
        json={
            "purchase_date": "2026-11-01",
            "additional_cost": "0",
            "lines": [
                {
                    "ingredient_id": ingredient_id,
                    "quantity_original": quantity,
                    "unit_original": "kg",
                    "unit_price_original": price,
                }
            ],
        },
    )
    assert response.status_code == 201, response.text


def _recipe_payload(lines: list[dict], **overrides) -> dict:
    payload = {
        "name": "Fórmula Inicio",
        "description": "Prueba",
        "batch_basis_kg": "100",
        "target_batch_weight_kg": "100",
        "initial_lines": lines,
        **overrides,
    }
    return payload


def test_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/recipes").status_code == 401
    assert client.post("/api/v1/recipes", json={}).status_code == 401


def test_create_recipe_with_matching_weight_has_no_warning(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz receta")
    soy = _create_ingredient(client, "Soya receta")

    response = client.post(
        "/api/v1/recipes",
        json=_recipe_payload(
            [
                {"ingredient_id": maize["id"], "quantity_kg": "60"},
                {"ingredient_id": soy["id"], "quantity_kg": "40"},
            ]
        ),
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert Decimal(str(body["lines_total_kg"])) == Decimal("100")
    assert Decimal(str(body["weight_difference_kg"])) == Decimal("0")
    assert body["weight_warning"] is False
    assert body["active_version"]["version_number"] == 1
    assert len(body["active_version"]["lines"]) == 2


def test_recipe_weight_mismatch_generates_warning_but_is_saved(
    client: TestClient, admin_user
) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz aviso")

    response = client.post(
        "/api/v1/recipes",
        json=_recipe_payload([{"ingredient_id": maize["id"], "quantity_kg": "90"}]),
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["weight_warning"] is True
    assert Decimal(str(body["weight_difference_kg"])) == Decimal("-10")


def test_duplicate_ingredient_in_recipe_is_rejected(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz dup")

    response = client.post(
        "/api/v1/recipes",
        json=_recipe_payload(
            [
                {"ingredient_id": maize["id"], "quantity_kg": "50"},
                {"ingredient_id": maize["id"], "quantity_kg": "50"},
            ]
        ),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "duplicate_recipe_ingredient"


def test_new_version_preserves_previous_history(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz histórico")
    soy = _create_ingredient(client, "Soya histórica")

    created = client.post(
        "/api/v1/recipes",
        json=_recipe_payload(
            [
                {"ingredient_id": maize["id"], "quantity_kg": "70"},
                {"ingredient_id": soy["id"], "quantity_kg": "30"},
            ],
            name="Fórmula versionada",
        ),
    )
    assert created.status_code == 201, created.text
    recipe_id = created.json()["id"]

    next_day = (date.today() + timedelta(days=1)).isoformat()
    new_version = client.post(
        f"/api/v1/recipes/{recipe_id}/versions",
        json={
            "valid_from": next_day,
            "activate": True,
            "notes": "Ajuste de fórmula",
            "lines": [
                {"ingredient_id": maize["id"], "quantity_kg": "60"},
                {"ingredient_id": soy["id"], "quantity_kg": "40"},
            ],
        },
    )
    assert new_version.status_code == 201, new_version.text
    assert new_version.json()["version_number"] == 2
    assert new_version.json()["status"] == "active"

    versions = client.get(f"/api/v1/recipes/{recipe_id}/versions").json()
    assert [version["version_number"] for version in versions] == [2, 1]

    archived = next(v for v in versions if v["version_number"] == 1)
    assert archived["status"] == "archived"
    assert archived["valid_to"] == next_day
    # La versión anterior conserva sus líneas originales.
    assert Decimal(str(archived["lines"][0]["quantity_kg"])) == Decimal("70")
    assert Decimal(str(archived["lines"][1]["quantity_kg"])) == Decimal("30")

    active = client.get(f"/api/v1/recipes/{recipe_id}").json()["active_version"]
    assert active["version_number"] == 2
    assert Decimal(str(active["lines"][0]["quantity_kg"])) == Decimal("60")


def test_cost_estimate_shows_cost_per_ingredient(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz costo")
    soy = _create_ingredient(client, "Soya costo")
    _purchase(client, maize["id"], "100", "10")
    _purchase(client, soy["id"], "100", "20")

    created = client.post(
        "/api/v1/recipes",
        json=_recipe_payload(
            [
                {"ingredient_id": maize["id"], "quantity_kg": "60"},
                {"ingredient_id": soy["id"], "quantity_kg": "40"},
            ]
        ),
    )
    recipe_id = created.json()["id"]
    version_id = created.json()["active_version"]["id"]

    estimate = client.get(f"/api/v1/recipes/{recipe_id}/versions/{version_id}/cost-estimate").json()

    by_name = {line["ingredient_name"]: line for line in estimate["lines"]}
    assert Decimal(str(by_name["Maíz costo"]["line_cost"])) == Decimal("600.0000")
    assert Decimal(str(by_name["Soya costo"]["line_cost"])) == Decimal("800.0000")
    assert Decimal(str(estimate["ingredient_cost_total"])) == Decimal("1400.0000")
    assert Decimal(str(by_name["Maíz costo"]["share_percent"])) == Decimal("42.86")
    assert Decimal(str(by_name["Soya costo"]["share_percent"])) == Decimal("57.14")
