from decimal import Decimal

from fastapi.testclient import TestClient

LB_TO_KG = Decimal("0.45359237")

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200


def _create_ingredient(client: TestClient, name: str, **overrides) -> dict:
    payload = {"name": name, "category": "Grano", **overrides}
    response = client.post("/api/v1/catalog/ingredients", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_purchase(client: TestClient, lines: list[dict], **overrides) -> dict:
    payload = {
        "purchase_date": "2026-11-01",
        "additional_cost": "0",
        "lines": lines,
        **overrides,
    }
    return client.post("/api/v1/catalog/purchases", json=payload)


def test_catalog_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/catalog/ingredients").status_code == 401
    assert client.get("/api/v1/catalog/purchases").status_code == 401
    assert client.post("/api/v1/catalog/ingredients", json={"name": "X"}).status_code == 401


def test_register_ingredient_and_see_zero_stock(client: TestClient, admin_user) -> None:
    _login(client)
    created = _create_ingredient(client, "Maíz amarillo")

    assert created["base_unit"] == "kg"
    assert Decimal(str(created["current_stock_kg"])) == Decimal("0")
    assert Decimal(str(created["unit_cost_hnl"])) == Decimal("0")

    listed = client.get("/api/v1/catalog/ingredients").json()
    assert any(item["name"] == "Maíz amarillo" for item in listed)

    duplicate = client.post("/api/v1/catalog/ingredients", json={"name": "maíz amarillo"})
    assert duplicate.status_code == 409


def test_purchase_in_kilograms_stores_quantity_and_landed_cost(
    client: TestClient, admin_user
) -> None:
    _login(client)
    ingredient = _create_ingredient(client, "Sorgo")

    response = _create_purchase(
        client,
        [
            {
                "ingredient_id": ingredient["id"],
                "quantity_original": "100",
                "unit_original": "kg",
                "unit_price_original": "10",
            }
        ],
        additional_cost="100",
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["status"] == "posted"
    assert Decimal(str(body["subtotal"])) == Decimal("1000")
    assert Decimal(str(body["total_cost"])) == Decimal("1100")

    line = body["lines"][0]
    assert Decimal(str(line["quantity_kg"])) == Decimal("100")
    # D-005 (propuesta): adicional proporcional al valor de la línea.
    assert Decimal(str(line["landed_cost_per_kg"])) == Decimal("11")

    detail = client.get(f"/api/v1/catalog/ingredients/{ingredient['id']}").json()
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("100")
    assert Decimal(str(detail["unit_cost_hnl"])) == Decimal("11")


def test_purchase_in_pounds_converts_with_exact_factor(client: TestClient, admin_user) -> None:
    _login(client)
    ingredient = _create_ingredient(client, "Harina de soya")

    response = _create_purchase(
        client,
        [
            {
                "ingredient_id": ingredient["id"],
                "quantity_original": "100",
                "unit_original": "lb",
                "unit_price_original": "2",
            }
        ],
    )
    assert response.status_code == 201, response.text
    line = response.json()["lines"][0]

    expected_kg = (Decimal("100") * LB_TO_KG).quantize(Decimal("0.0001"))
    assert Decimal(str(line["quantity_kg"])) == expected_kg
    assert Decimal(str(line["line_total"])) == Decimal("200")

    detail = client.get(f"/api/v1/catalog/ingredients/{ingredient['id']}").json()
    assert Decimal(str(detail["current_stock_kg"])) == expected_kg


def test_additional_cost_is_split_proportionally_by_line_value(
    client: TestClient, admin_user
) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz")
    soy = _create_ingredient(client, "Soya")

    response = _create_purchase(
        client,
        [
            {
                "ingredient_id": maize["id"],
                "quantity_original": "100",
                "unit_original": "kg",
                "unit_price_original": "10",
            },
            {
                "ingredient_id": soy["id"],
                "quantity_original": "50",
                "unit_original": "kg",
                "unit_price_original": "30",
            },
        ],
        additional_cost="400",
    )
    assert response.status_code == 201, response.text
    lines = {line["ingredient_name"]: line for line in response.json()["lines"]}

    # Valor 1000 y 1500 sobre subtotal 2500 → 160 y 240 de adicional.
    assert Decimal(str(lines["Maíz"]["landed_cost_per_kg"])) == Decimal("11.6")
    assert Decimal(str(lines["Soya"]["landed_cost_per_kg"])) == Decimal("34.8")


def test_price_history_shows_purchases_in_order(client: TestClient, admin_user) -> None:
    _login(client)
    ingredient = _create_ingredient(client, "Trigo")

    first = _create_purchase(
        client,
        [
            {
                "ingredient_id": ingredient["id"],
                "quantity_original": "10",
                "unit_original": "kg",
                "unit_price_original": "5",
            }
        ],
        purchase_date="2026-10-01",
    )
    assert first.status_code == 201
    second = _create_purchase(
        client,
        [
            {
                "ingredient_id": ingredient["id"],
                "quantity_original": "20",
                "unit_original": "kg",
                "unit_price_original": "7",
            }
        ],
        purchase_date="2026-11-01",
    )
    assert second.status_code == 201

    history = client.get(f"/api/v1/catalog/ingredients/{ingredient['id']}/price-history").json()
    assert len(history) == 2
    assert history[0]["purchase_date"] == "2026-11-01"
    assert Decimal(str(history[0]["unit_price_original"])) == Decimal("7")
    assert history[1]["purchase_date"] == "2026-10-01"
    assert Decimal(str(history[1]["unit_price_original"])) == Decimal("5")


def test_purchase_is_idempotent(client: TestClient, admin_user) -> None:
    _login(client)
    ingredient = _create_ingredient(client, "Cebada")
    payload_lines = [
        {
            "ingredient_id": ingredient["id"],
            "quantity_original": "50",
            "unit_original": "kg",
            "unit_price_original": "4",
        }
    ]

    first = _create_purchase(client, payload_lines, idempotency_key="comp-001")
    second = _create_purchase(client, payload_lines, idempotency_key="comp-001")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    detail = client.get(f"/api/v1/catalog/ingredients/{ingredient['id']}").json()
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("50")

    purchases = client.get("/api/v1/catalog/purchases").json()
    assert len(purchases) == 1


def test_void_purchase_reverses_inventory(client: TestClient, admin_user) -> None:
    _login(client)
    ingredient = _create_ingredient(client, "Arroz")
    created = _create_purchase(
        client,
        [
            {
                "ingredient_id": ingredient["id"],
                "quantity_original": "30",
                "unit_original": "kg",
                "unit_price_original": "6",
            }
        ],
    )
    assert created.status_code == 201
    purchase_id = created.json()["id"]

    voided = client.post(f"/api/v1/catalog/purchases/{purchase_id}/void")
    assert voided.status_code == 200
    assert voided.json()["status"] == "voided"

    detail = client.get(f"/api/v1/catalog/ingredients/{ingredient['id']}").json()
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("0")

    again = client.post(f"/api/v1/catalog/purchases/{purchase_id}/void")
    assert again.status_code == 409

    listed = client.get("/api/v1/catalog/purchases").json()
    assert listed[0]["status"] == "voided"
