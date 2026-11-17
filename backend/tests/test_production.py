from decimal import Decimal

from fastapi.testclient import TestClient

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"
BAG_SIZE_KG = Decimal("45.359237")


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


def _seed_recipe(client: TestClient) -> tuple[dict, dict, dict]:
    maize = _create_ingredient(client, "Maíz lote")
    soy = _create_ingredient(client, "Soya lote")
    _purchase(client, maize["id"], "100", "10")
    _purchase(client, soy["id"], "100", "20")

    created = client.post(
        "/api/v1/recipes",
        json={
            "name": "Fórmula lote",
            "batch_basis_kg": "100",
            "target_batch_weight_kg": "100",
            "initial_lines": [
                {"ingredient_id": maize["id"], "quantity_kg": "60"},
                {"ingredient_id": soy["id"], "quantity_kg": "40"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    return maize, soy, created.json()


def _create_feed_product(client: TestClient) -> dict:
    response = client.post("/api/v1/production/feed-products", json={"name": "Concentrado Inicio"})
    assert response.status_code == 201, response.text
    return response.json()


def _batch_payload(recipe: dict, **overrides) -> dict:
    payload = {
        "produced_at": "2026-11-10T08:00:00-06:00",
        "feed_product_id": None,
        "recipe_version_id": recipe["active_version"]["id"],
        "actual_quantity_kg": "95",
        "manufacturing_overhead_total": "0",
        "idempotency_key": None,
        **overrides,
    }
    return payload


def test_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/production/batches").status_code == 401
    assert client.get("/api/v1/production/feed-products").status_code == 401
    assert client.post("/api/v1/production/batches", json={}).status_code == 401


def test_batch_cost_and_per_bag_cost(client: TestClient, admin_user) -> None:
    _login(client)
    maize, soy, recipe = _seed_recipe(client)
    product = _create_feed_product(client)

    response = client.post(
        "/api/v1/production/batches",
        json=_batch_payload(recipe, feed_product_id=product["id"]),
    )
    assert response.status_code == 201, response.text
    body = response.json()

    # Cantidad utilizada de cada ingrediente según la receta.
    lines = {line["ingredient_name_snapshot"]: line for line in body["lines"]}
    assert Decimal(str(lines["Maíz lote"]["quantity_kg"])) == Decimal("60")
    assert Decimal(str(lines["Soya lote"]["quantity_kg"])) == Decimal("40")
    assert Decimal(str(lines["Maíz lote"]["line_cost"])) == Decimal("600")
    assert Decimal(str(lines["Soya lote"]["line_cost"])) == Decimal("800")

    # Costos del lote (docs/06 §8).
    assert Decimal(str(body["ingredient_cost_total"])) == Decimal("1400")
    assert Decimal(str(body["total_cost"])) == Decimal("1400")
    expected_per_kg = (Decimal("1400") / Decimal("95")).quantize(Decimal("0.0001"))
    expected_per_bag = ((Decimal("1400") / Decimal("95")) * BAG_SIZE_KG).quantize(Decimal("0.0001"))
    assert Decimal(str(body["cost_per_kg"])) == expected_per_kg
    assert Decimal(str(body["cost_per_100lb_bag"])) == expected_per_bag
    assert Decimal(str(body["bag_size_kg"])) == BAG_SIZE_KG

    # El costo de cada ingrediente dentro del lote está visible.
    assert Decimal(str(lines["Maíz lote"]["share_percent"])) == Decimal("42.86")
    assert Decimal(str(lines["Soya lote"]["share_percent"])) == Decimal("57.14")

    # Inventario: ingredientes descontados y concentrado entrante.
    maize_detail = client.get(f"/api/v1/catalog/ingredients/{maize['id']}").json()
    soy_detail = client.get(f"/api/v1/catalog/ingredients/{soy['id']}").json()
    assert Decimal(str(maize_detail["current_stock_kg"])) == Decimal("40")
    assert Decimal(str(soy_detail["current_stock_kg"])) == Decimal("60")

    batches = client.get("/api/v1/production/batches").json()
    assert len(batches) == 1
    assert batches[0]["feed_product_name"] == "Concentrado Inicio"
    assert batches[0]["recipe_name"] == "Fórmula lote"


def test_batch_is_rejected_without_enough_stock(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz escaso")
    created = client.post(
        "/api/v1/recipes",
        json={
            "name": "Fórmula escasa",
            "batch_basis_kg": "100",
            "target_batch_weight_kg": "100",
            "initial_lines": [{"ingredient_id": maize["id"], "quantity_kg": "60"}],
        },
    )
    assert created.status_code == 201, created.text
    product = _create_feed_product(client)

    # Sin compras: inventario en cero.
    response = client.post(
        "/api/v1/production/batches",
        json=_batch_payload(created.json(), feed_product_id=product["id"]),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "insufficient_stock"

    detail = client.get(f"/api/v1/catalog/ingredients/{maize['id']}").json()
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("0")
    assert client.get("/api/v1/production/batches").json() == []


def test_batch_scales_ingredients_to_target_quantity(client: TestClient, admin_user) -> None:
    _login(client)
    maize, soy, recipe = _seed_recipe(client)
    # Duplicar el inventario para poder fabricar el doble.
    _purchase(client, maize["id"], "100", "10")
    _purchase(client, soy["id"], "100", "20")
    product = _create_feed_product(client)

    response = client.post(
        "/api/v1/production/batches",
        json=_batch_payload(
            recipe,
            feed_product_id=product["id"],
            target_quantity_kg="200",
            actual_quantity_kg="190",
        ),
    )
    assert response.status_code == 201, response.text
    body = response.json()

    lines = {line["ingredient_name_snapshot"]: line for line in body["lines"]}
    assert Decimal(str(lines["Maíz lote"]["quantity_kg"])) == Decimal("120")
    assert Decimal(str(lines["Soya lote"]["quantity_kg"])) == Decimal("80")
    assert Decimal(str(body["ingredient_cost_total"])) == Decimal("2800")

    maize_detail = client.get(f"/api/v1/catalog/ingredients/{maize['id']}").json()
    assert Decimal(str(maize_detail["current_stock_kg"])) == Decimal("80")


def test_batch_is_idempotent(client: TestClient, admin_user) -> None:
    _login(client)
    maize, soy, recipe = _seed_recipe(client)
    product = _create_feed_product(client)
    payload = _batch_payload(recipe, feed_product_id=product["id"], idempotency_key="lote-001")

    first = client.post("/api/v1/production/batches", json=payload)
    second = client.post("/api/v1/production/batches", json=payload)

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]

    assert len(client.get("/api/v1/production/batches").json()) == 1
    maize_detail = client.get(f"/api/v1/catalog/ingredients/{maize['id']}").json()
    assert Decimal(str(maize_detail["current_stock_kg"])) == Decimal("40")


def test_void_batch_restores_inventory(client: TestClient, admin_user) -> None:
    _login(client)
    maize, soy, recipe = _seed_recipe(client)
    product = _create_feed_product(client)

    created = client.post(
        "/api/v1/production/batches",
        json=_batch_payload(recipe, feed_product_id=product["id"]),
    )
    assert created.status_code == 201, created.text
    batch_id = created.json()["id"]

    voided = client.post(f"/api/v1/production/batches/{batch_id}/void")
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "voided"

    maize_detail = client.get(f"/api/v1/catalog/ingredients/{maize['id']}").json()
    soy_detail = client.get(f"/api/v1/catalog/ingredients/{soy['id']}").json()
    assert Decimal(str(maize_detail["current_stock_kg"])) == Decimal("100")
    assert Decimal(str(soy_detail["current_stock_kg"])) == Decimal("100")

    again = client.post(f"/api/v1/production/batches/{batch_id}/void")
    assert again.status_code == 409
