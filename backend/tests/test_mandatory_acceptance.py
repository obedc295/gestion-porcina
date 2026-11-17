"""
Pruebas obligatorias de aceptación de Fase 4 y 5.

Escenarios solicitados por el cliente (8 en total). Los valores esperados se
escriben a mano en cada prueba usando únicamente las reglas documentadas en
docs/06-BUSINESS-RULES.md:

- 1 lb = 0.45359237 kg; saco de 100 lb = 45.359237 kg (§1).
- Costo unitario de línea = total de línea / kg (§7).
- Costo de lote = Σ(cantidad × costo vigente) + overhead; costo/kg sobre
  cantidad real; costo por saco = costo/kg × 45.359237 (§8).
- Valoración de inventario: promedio ponderado móvil (D-006).

No se usan valores de libretas como reglas definitivas.
"""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.inventory import InventoryMovement

LB_TO_KG = Decimal("0.45359237")  # docs/06 §1
BAG_SIZE_KG = Decimal("45.359237")  # docs/06 §1
Q4 = Decimal("0.0001")

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200


def _create_ingredient(client: TestClient, name: str, **overrides) -> dict:
    payload = {"name": name, **overrides}
    response = client.post("/api/v1/catalog/ingredients", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _purchase(client: TestClient, lines: list[dict], date: str, **overrides) -> dict:
    response = client.post(
        "/api/v1/catalog/purchases",
        json={
            "purchase_date": date,
            "additional_cost": "0",
            "lines": lines,
            **overrides,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_recipe(client: TestClient, name: str, target: str, lines: list[dict]) -> dict:
    response = client.post(
        "/api/v1/recipes",
        json={
            "name": name,
            "batch_basis_kg": target,
            "target_batch_weight_kg": target,
            "initial_lines": lines,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_feed_product(client: TestClient, name: str) -> dict:
    response = client.post("/api/v1/production/feed-products", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _fabricate(client: TestClient, recipe: dict, product: dict, **overrides) -> dict:
    payload = {
        "produced_at": "2026-11-10T08:00:00-06:00",
        "feed_product_id": product["id"],
        "recipe_version_id": recipe["active_version"]["id"],
        "actual_quantity_kg": "980",
        "manufacturing_overhead_total": "150",
        **overrides,
    }
    response = client.post("/api/v1/production/batches", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _ingredient_detail(client: TestClient, ingredient_id: str) -> dict:
    response = client.get(f"/api/v1/catalog/ingredients/{ingredient_id}")
    assert response.status_code == 200
    return response.json()


def _feed_product_stock(feed_product_id: str) -> Decimal:
    """Stock de concentrado consultando directamente los movimientos."""
    with SessionLocal() as db:
        movements = db.scalars(
            select(InventoryMovement).where(InventoryMovement.feed_product_id == feed_product_id)
        ).all()
    stock = sum((m.quantity_kg for m in movements), Decimal("0"))
    return stock.quantize(Q4)


# ---------------------------------------------------------------------------
# 1. Crear ingredientes con unidades distintas.
# ---------------------------------------------------------------------------


def test_01_ingredientes_creados_y_comprados_en_unidades_distintas(
    client: TestClient, admin_user
) -> None:
    _login(client)

    # Catálogo con distintas categorías; la unidad interna siempre es kg
    # (docs/03: base_unit = kg; docs/06 §1: unidad interna de masa = kg).
    grano = _create_ingredient(client, "Maíz amarillo", category="Grano")
    proteina = _create_ingredient(client, "Harina de soya", category="Proteína")
    mineral = _create_ingredient(client, "Fosfato dicálcico", category="Mineral")
    aditivo = _create_ingredient(client, "Vitamina A", category="Aditivo")

    for ingredient in (grano, proteina, mineral, aditivo):
        assert ingredient["base_unit"] == "kg"
        assert Decimal(str(ingredient["current_stock_kg"])) == Decimal("0")
        assert Decimal(str(ingredient["unit_cost_hnl"])) == Decimal("0")

    # Unidades de entrada distintas por ingrediente: kg y lb (docs/06 §1).
    purchase = _purchase(
        client,
        [
            {
                "ingredient_id": grano["id"],
                "quantity_original": "500",
                "unit_original": "kg",
                "unit_price_original": "8",
            },
            {
                "ingredient_id": proteina["id"],
                "quantity_original": "100",
                "unit_original": "lb",
                "unit_price_original": "2",
            },
        ],
        date="2026-11-01",
    )

    lines = {line["ingredient_id"]: line for line in purchase["lines"]}
    assert lines[grano["id"]]["unit_original"] == "kg"
    assert Decimal(str(lines[grano["id"]]["quantity_kg"])) == Decimal("500")
    assert lines[proteina["id"]]["unit_original"] == "lb"
    # 100 lb × 0.45359237 = 45.359237 kg → almacenado a 4 decimales.
    assert Decimal(str(lines[proteina["id"]]["quantity_kg"])) == (
        Decimal("100") * LB_TO_KG
    ).quantize(Q4)

    # Ambos quedan normalizados en kg en el catálogo.
    assert Decimal(str(_ingredient_detail(client, grano["id"])["current_stock_kg"])) == Decimal(
        "500"
    )
    assert Decimal(str(_ingredient_detail(client, proteina["id"])["current_stock_kg"])) == (
        Decimal("100") * LB_TO_KG
    ).quantize(Q4)

    # Los ingredientes sin compra siguen en cero.
    assert Decimal(str(_ingredient_detail(client, mineral["id"])["current_stock_kg"])) == Decimal(
        "0"
    )


# ---------------------------------------------------------------------------
# 2. Registrar compras a diferentes precios.
# ---------------------------------------------------------------------------


def test_02_compras_a_diferentes_precios_y_promedio_ponderado(
    client: TestClient, admin_user
) -> None:
    _login(client)
    sorgo = _create_ingredient(client, "Sorgo rojo", category="Grano")

    # Compra 1: 100 kg a 12.0000 HNL/kg → valor 1200.
    _purchase(
        client,
        [
            {
                "ingredient_id": sorgo["id"],
                "quantity_original": "100",
                "unit_original": "kg",
                "unit_price_original": "12",
            }
        ],
        date="2026-11-01",
        reference="OC-1",
    )

    detail = _ingredient_detail(client, sorgo["id"])
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("100")
    assert Decimal(str(detail["unit_cost_hnl"])) == Decimal("12")

    # Compra 2: 100 kg a 14.0000 HNL/kg → valor 1400.
    # PPM = (100×12 + 100×14) / (100 + 100) = 2600 / 200 = 13.
    _purchase(
        client,
        [
            {
                "ingredient_id": sorgo["id"],
                "quantity_original": "100",
                "unit_original": "kg",
                "unit_price_original": "14",
            }
        ],
        date="2026-11-05",
        reference="OC-2",
    )

    detail = _ingredient_detail(client, sorgo["id"])
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("200")
    assert Decimal(str(detail["unit_cost_hnl"])) == Decimal("13")

    # El historial conserva cada precio original y su costo por kg.
    history = client.get(f"/api/v1/catalog/ingredients/{sorgo['id']}/price-history").json()
    assert len(history) == 2
    by_ref = {entry["reference"]: entry for entry in history}
    assert Decimal(str(by_ref["OC-1"]["unit_price_original"])) == Decimal("12")
    assert Decimal(str(by_ref["OC-1"]["landed_cost_per_kg"])) == Decimal("12")
    assert Decimal(str(by_ref["OC-2"]["unit_price_original"])) == Decimal("14")
    assert Decimal(str(by_ref["OC-2"]["landed_cost_per_kg"])) == Decimal("14")

    # Compra múltiple con precios distintos por línea.
    maiz = _create_ingredient(client, "Maíz compras", category="Grano")
    multi = _purchase(
        client,
        [
            {
                "ingredient_id": maiz["id"],
                "quantity_original": "100",
                "unit_original": "kg",
                "unit_price_original": "9",
            },
            {
                "ingredient_id": sorgo["id"],
                "quantity_original": "50",
                "unit_original": "kg",
                "unit_price_original": "15",
            },
        ],
        date="2026-11-08",
        reference="OC-3",
    )
    assert Decimal(str(multi["subtotal"])) == Decimal("1650")  # 100×9 + 50×15

    detail_sorgo = _ingredient_detail(client, sorgo["id"])
    # PPM del sorgo: (1200 + 1400 + 50×15) / (100 + 100 + 50) = 3350 / 250 = 13.4.
    assert Decimal(str(detail_sorgo["current_stock_kg"])) == Decimal("250")
    assert Decimal(str(detail_sorgo["unit_cost_hnl"])) == Decimal("13.4")


# ---------------------------------------------------------------------------
# 3. Verificar conversiones de unidades.
# ---------------------------------------------------------------------------


def test_03_conversiones_de_unidades(client: TestClient, admin_user) -> None:
    _login(client)

    # Libras → kg con el factor exacto documentado.
    harina = _create_ingredient(client, "Harina conversión", category="Proteína")
    purchase_lb = _purchase(
        client,
        [
            {
                "ingredient_id": harina["id"],
                "quantity_original": "100",
                "unit_original": "lb",
                "unit_price_original": "2",
            }
        ],
        date="2026-11-01",
    )
    line_lb = purchase_lb["lines"][0]

    expected_kg = (Decimal("100") * LB_TO_KG).quantize(Q4)  # 45.359237 → 45.3592
    assert expected_kg == Decimal("45.3592")
    assert Decimal(str(line_lb["quantity_kg"])) == expected_kg

    # El total se calcula en la unidad original: 100 lb × 2 = 200 HNL.
    assert Decimal(str(line_lb["line_total"])) == Decimal("200")
    # Costo por kg = 200 / 45.3592 = 4.4092488… → 4.4092 (§7).
    assert Decimal(str(line_lb["landed_cost_per_kg"])) == Decimal("4.4092")

    # Kilogramos sin conversión.
    maiz = _create_ingredient(client, "Maíz conversión", category="Grano")
    purchase_kg = _purchase(
        client,
        [
            {
                "ingredient_id": maiz["id"],
                "quantity_original": "50",
                "unit_original": "kg",
                "unit_price_original": "10",
            }
        ],
        date="2026-11-01",
    )
    line_kg = purchase_kg["lines"][0]
    assert Decimal(str(line_kg["quantity_kg"])) == Decimal("50")
    assert Decimal(str(line_kg["landed_cost_per_kg"])) == Decimal("10")

    # Inventario acumulado por ingrediente.
    assert Decimal(str(_ingredient_detail(client, harina["id"])["current_stock_kg"])) == (
        expected_kg
    )
    assert Decimal(str(_ingredient_detail(client, maiz["id"])["current_stock_kg"])) == Decimal("50")

    # Solo se aceptan las unidades de entrada documentadas: kg y lb (docs/06 §1).
    invalid = client.post(
        "/api/v1/catalog/purchases",
        json={
            "purchase_date": "2026-11-01",
            "additional_cost": "0",
            "lines": [
                {
                    "ingredient_id": maiz["id"],
                    "quantity_original": "1",
                    "unit_original": "saco",
                    "unit_price_original": "10",
                }
            ],
        },
    )
    assert invalid.status_code == 422


# ---------------------------------------------------------------------------
# 4. Crear una fórmula que sume exactamente 100 libras.
# ---------------------------------------------------------------------------


def test_04_formula_de_100_libras_sin_advertencia(client: TestClient, admin_user) -> None:
    _login(client)
    maiz = _create_ingredient(client, "Maíz fórmula", category="Grano")
    soya = _create_ingredient(client, "Soya fórmula", category="Proteína")

    # 100 lb = 45.359237 kg exactos; almacenado en NUMERIC(14,4) = 45.3592 kg.
    target_100lb_kg = (Decimal("100") * LB_TO_KG).quantize(Q4)
    assert target_100lb_kg == Decimal("45.3592")

    recipe = _create_recipe(
        client,
        "Fórmula 100 libras",
        str(target_100lb_kg),
        [
            {"ingredient_id": maiz["id"], "quantity_kg": "30"},
            {"ingredient_id": soya["id"], "quantity_kg": "15.3592"},
        ],
    )

    # Suma exacta: 30 + 15.3592 = 45.3592 kg = 100 lb.
    assert Decimal(str(recipe["lines_total_kg"])) == target_100lb_kg
    assert Decimal(str(recipe["weight_difference_kg"])) == Decimal("0")
    assert recipe["weight_warning"] is False
    assert recipe["active_version"]["weight_warning"] is False


# ---------------------------------------------------------------------------
# 5. Intentar guardar una fórmula que no cumpla el peso objetivo.
# ---------------------------------------------------------------------------


def test_05_formula_fuera_de_peso_objetivo_se_guarda_con_advertencia(
    client: TestClient, admin_user
) -> None:
    _login(client)
    maiz = _create_ingredient(client, "Maíz fuera de peso", category="Grano")
    soya = _create_ingredient(client, "Soya fuera de peso", category="Proteína")

    target_100lb_kg = (Decimal("100") * LB_TO_KG).quantize(Q4)  # 45.3592

    # 30 + 20 = 50 kg; excede 100 lb (45.3592 kg) en 4.6408 kg.
    response = client.post(
        "/api/v1/recipes",
        json={
            "name": "Fórmula fuera de peso",
            "batch_basis_kg": str(target_100lb_kg),
            "target_batch_weight_kg": str(target_100lb_kg),
            "initial_lines": [
                {"ingredient_id": maiz["id"], "quantity_kg": "30"},
                {"ingredient_id": soya["id"], "quantity_kg": "20"},
            ],
        },
    )

    # D-017: se guarda con advertencia; no se bloquea ni se ajustan cantidades.
    assert response.status_code == 201, response.text
    recipe = response.json()
    assert Decimal(str(recipe["lines_total_kg"])) == Decimal("50")
    assert Decimal(str(recipe["weight_difference_kg"])) == Decimal("4.6408")
    assert recipe["weight_warning"] is True
    assert recipe["active_version"]["weight_warning"] is True


# ---------------------------------------------------------------------------
# 6. Fabricar un lote.
# ---------------------------------------------------------------------------


def _seed_cost_scenario(client: TestClient) -> tuple[dict, dict, dict, dict, dict]:
    """Compra maíz/soya/premezcla y crea la fórmula de 1000 kg usada en 6–8."""
    maiz = _create_ingredient(client, "Maíz aceptación", category="Grano")
    soya = _create_ingredient(client, "Soya aceptación", category="Proteína")
    premezcla = _create_ingredient(client, "Premezcla aceptación", category="Aditivo")

    _purchase(
        client,
        [
            {
                "ingredient_id": maiz["id"],
                "quantity_original": "2000",
                "unit_original": "kg",
                "unit_price_original": "8",
            }
        ],
        date="2026-11-01",
    )
    _purchase(
        client,
        [
            {
                "ingredient_id": soya["id"],
                "quantity_original": "500",
                "unit_original": "kg",
                "unit_price_original": "30",
            }
        ],
        date="2026-11-01",
    )
    _purchase(
        client,
        [
            {
                "ingredient_id": premezcla["id"],
                "quantity_original": "200",
                "unit_original": "kg",
                "unit_price_original": "50",
            }
        ],
        date="2026-11-01",
    )

    recipe = _create_recipe(
        client,
        "Fórmula aceptación",
        "1000",
        [
            {"ingredient_id": maiz["id"], "quantity_kg": "700"},
            {"ingredient_id": soya["id"], "quantity_kg": "200"},
            {"ingredient_id": premezcla["id"], "quantity_kg": "100"},
        ],
    )
    product = _create_feed_product(client, "Concentrado aceptación")
    return maiz, soya, premezcla, recipe, product


def test_06_fabricar_lote(client: TestClient, admin_user) -> None:
    _login(client)
    maiz, soya, premezcla, recipe, product = _seed_cost_scenario(client)

    batch = _fabricate(client, recipe, product)

    assert batch["status"] == "posted"
    assert batch["batch_code"].startswith("L-")
    assert batch["recipe_name"] == "Fórmula aceptación"
    assert batch["feed_product_name"] == "Concentrado aceptación"
    assert Decimal(str(batch["actual_quantity_kg"])) == Decimal("980")
    assert Decimal(str(batch["target_quantity_kg"])) == Decimal("1000")

    # Inventario: ingredientes descontados según la receta.
    assert Decimal(str(_ingredient_detail(client, maiz["id"])["current_stock_kg"])) == Decimal(
        "1300"
    )  # 2000 − 700
    assert Decimal(str(_ingredient_detail(client, soya["id"])["current_stock_kg"])) == Decimal(
        "300"
    )  # 500 − 200
    assert Decimal(str(_ingredient_detail(client, premezcla["id"])["current_stock_kg"])) == Decimal(
        "100"
    )  # 200 − 100

    # Concentrado producido.
    assert _feed_product_stock(product["id"]) == Decimal("980")

    # Sacos de 100 lb: piso(980 / 45.359237) = piso(21.60…) = 21 (D-015).
    assert batch["bag_count"] == 21
    assert Decimal(str(batch["bag_size_kg"])) == BAG_SIZE_KG

    # Detalle del lote disponible con sus líneas.
    fetched = client.get(f"/api/v1/production/batches/{batch['id']}")
    assert fetched.status_code == 200
    assert len(fetched.json()["lines"]) == 3


# ---------------------------------------------------------------------------
# 7. Comparar manualmente el costo total con el resultado del sistema.
# ---------------------------------------------------------------------------


def test_07_costo_total_del_lote_comparado_manualmente(client: TestClient, admin_user) -> None:
    _login(client)
    _, _, _, recipe, product = _seed_cost_scenario(client)

    batch = _fabricate(client, recipe, product)

    # --- Cálculo manual (hecho a mano con docs/06 §7 y §8) ---
    # Líneas de la fórmula (sin escalado: objetivo 1000 kg = peso receta):
    #   maíz:      700 kg ×  8.0000 HNL/kg =  5600.0000
    #   soya:      200 kg × 30.0000 HNL/kg =  6000.0000
    #   premezcla: 100 kg × 50.0000 HNL/kg =  5000.0000
    # Σ ingredientes = 16600.0000
    # overhead explícito              =   150.0000
    # total                           = 16750.0000
    # costo/kg  = 16750 / 980        = 17.0918367… → 17.0918
    # costo/saco = (16750 / 980) × 45.359237 = 775.2726732… → 775.2727
    # participación: 5600/16750=33.43%, 6000/16750=35.82%, 5000/16750=29.85%
    expected_ingredient_total = Decimal("5600") + Decimal("6000") + Decimal("5000")
    expected_total = expected_ingredient_total + Decimal("150")
    expected_per_kg = (expected_total / Decimal("980")).quantize(Q4)
    expected_per_bag = ((expected_total / Decimal("980")) * BAG_SIZE_KG).quantize(Q4)

    assert expected_ingredient_total == Decimal("16600")
    assert expected_total == Decimal("16750")
    assert expected_per_kg == Decimal("17.0918")
    assert expected_per_bag == Decimal("775.2727")

    # --- Comparación con el resultado del sistema ---
    assert Decimal(str(batch["ingredient_cost_total"])) == expected_ingredient_total
    assert Decimal(str(batch["total_cost"])) == expected_total
    assert Decimal(str(batch["cost_per_kg"])) == expected_per_kg
    assert Decimal(str(batch["cost_per_100lb_bag"])) == expected_per_bag

    lines = {line["ingredient_name_snapshot"]: line for line in batch["lines"]}
    assert Decimal(str(lines["Maíz aceptación"]["line_cost"])) == Decimal("5600")
    assert Decimal(str(lines["Soya aceptación"]["line_cost"])) == Decimal("6000")
    assert Decimal(str(lines["Premezcla aceptación"]["line_cost"])) == Decimal("5000")
    assert Decimal(str(lines["Maíz aceptación"]["share_percent"])) == Decimal("33.43")
    assert Decimal(str(lines["Soya aceptación"]["share_percent"])) == Decimal("35.82")
    assert Decimal(str(lines["Premezcla aceptación"]["share_percent"])) == Decimal("29.85")


# ---------------------------------------------------------------------------
# 8. Cambiar el precio de un ingrediente: afecta lotes nuevos, no históricos.
# ---------------------------------------------------------------------------


def test_08_cambio_de_precio_sin_alterar_costos_historicos(client: TestClient, admin_user) -> None:
    _login(client)
    _, soya, _, recipe, product = _seed_cost_scenario(client)

    # Lote 1 con los precios vigentes de la primera compra (soya a 30).
    batch1 = _fabricate(client, recipe, product)
    assert Decimal(str(batch1["total_cost"])) == Decimal("16750")
    batch1_lines = {line["ingredient_id"]: line for line in batch1["lines"]}
    soya_snapshot_before = Decimal(str(batch1_lines[soya["id"]]["unit_cost_per_kg_snapshot"]))
    assert soya_snapshot_before == Decimal("30")

    # Cambio de precio: nueva compra de soya a 40.0000 HNL/kg.
    # Inventario de soya tras el lote 1: 300 kg con valor 300×30 = 9000.
    # PPM nuevo = (9000 + 500×40) / (300 + 500) = 29000 / 800 = 36.25.
    _purchase(
        client,
        [
            {
                "ingredient_id": soya["id"],
                "quantity_original": "500",
                "unit_original": "kg",
                "unit_price_original": "40",
            }
        ],
        date="2026-11-15",
        reference="OC-precio-nuevo",
    )

    detail = _ingredient_detail(client, soya["id"])
    assert Decimal(str(detail["current_stock_kg"])) == Decimal("800")
    assert Decimal(str(detail["unit_cost_hnl"])) == Decimal("36.25")

    # Lote 2 fabricado después del cambio: usa el precio nuevo.
    batch2 = _fabricate(
        client,
        recipe,
        product,
        produced_at="2026-11-20T08:00:00-06:00",
        actual_quantity_kg="1000",
        manufacturing_overhead_total="0",
    )
    batch2_lines = {line["ingredient_id"]: line for line in batch2["lines"]}
    assert Decimal(str(batch2_lines[soya["id"]]["unit_cost_per_kg_snapshot"])) == Decimal("36.25")

    # Cálculo manual del lote 2:
    #   maíz 700×8 = 5600; soya 200×36.25 = 7250; premezcla 100×50 = 5000
    #   total = 17850; costo/kg = 17850/1000 = 17.85
    #   costo/saco = 17.85 × 45.359237 = 809.66238045 → 809.6624
    assert Decimal(str(batch2["total_cost"])) == Decimal("17850")
    assert Decimal(str(batch2["cost_per_kg"])) == Decimal("17.85")
    assert Decimal(str(batch2["cost_per_100lb_bag"])) == Decimal("809.6624")

    # El lote histórico no cambió: mismo total y mismo snapshot de precios.
    batch1_fetched = client.get(f"/api/v1/production/batches/{batch1['id']}").json()
    assert Decimal(str(batch1_fetched["total_cost"])) == Decimal("16750")
    assert Decimal(str(batch1_fetched["cost_per_kg"])) == Decimal("17.0918")
    batch1_lines_after = {line["ingredient_id"]: line for line in batch1_fetched["lines"]}
    assert (
        Decimal(str(batch1_lines_after[soya["id"]]["unit_cost_per_kg_snapshot"]))
        == soya_snapshot_before
    )
    assert Decimal(str(batch1_lines_after[soya["id"]]["line_cost"])) == Decimal("6000")
