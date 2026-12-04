"""Pruebas del módulo de reportes (Fase 8).

Cubre los criterios obligatorios:
- comparación manual de reportes contra los registros originales;
- verificación de filtros (fecha, cerdo, etapa, categoría);
- verificación de sumas y totales conciliables;
- períodos sin datos;
- reflejo de cambios en los registros (anulación/edición);
- separación estricta entre datos reales, estimados e incompletos.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi.testclient import TestClient
from test_expenses import _create_category, _expense_payload
from test_feeding import (
    _create_animal,
    _create_feed_product,
    _login,
    _record_payload,
    _setup_program,
    _today,
)

from app.core.database import SessionLocal
from app.models.feeding_record import FeedingRecordAnimal

ZERO = Decimal("0")
BAG_SIZE_KG = Decimal("45.359237")

REPORT_ENDPOINTS = [
    "/api/v1/reports/consumption/daily",
    "/api/v1/reports/consumption/by-animal",
    "/api/v1/reports/consumption/by-stage",
    "/api/v1/reports/consumption/group",
    "/api/v1/reports/production/cost-per-bag",
    "/api/v1/reports/production/ingredient-costs",
    "/api/v1/reports/feeding/cost-by-animal",
    "/api/v1/reports/feeding/cost-by-stage",
    "/api/v1/reports/animal-costs",
    "/api/v1/reports/expenses/by-category",
    "/api/v1/reports/comparison",
    "/api/v1/reports/history",
]


def _dec(value) -> Decimal:
    return Decimal(str(value))


def _create_purchase(
    client: TestClient, ingredient_id: str, quantity: str, price: str, purchase_date: date
) -> dict:
    response = client.post(
        "/api/v1/catalog/purchases",
        json={
            "purchase_date": purchase_date.isoformat(),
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
    return response.json()


def _create_ingredient(client: TestClient, name: str) -> dict:
    response = client.post("/api/v1/catalog/ingredients", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _stage_id(program: dict, name: str) -> str:
    stage = next(stage for stage in program["stages"] if stage["name"] == name)
    return stage["id"]


# ---------------------------------------------------------------------------
# Escenario base compartido: 2 cerdos, 2 días de consumo y 4 gastos.
# ---------------------------------------------------------------------------


def _feed_scenario(client: TestClient) -> dict:
    """Registra datos ficticios y devuelve identificadores y fechas.

    Cálculos manuales esperados (documentados en cada prueba):
    - D-2: 30 entregados − 3 sobrante = 27 kg → 13.5 kg por cerdo (A y B).
    - D-1: 10 entregados − 0 sobrante = 10 kg → solo cerdo A.
    - Consumo total: 37 kg × 12.5 HNL/kg = 462.5 HNL.
    """
    _login(client)
    program = _setup_program(client)
    product = _create_feed_product(client)  # stock 10000 kg @ 12.5 HNL/kg

    day1 = _today() - timedelta(days=2)
    day2 = _today() - timedelta(days=1)

    # A: 40 días hoy → 38 en D-2 → Fase II [28, 42).
    pig_a = _create_animal(client, "REP-A", _today() - timedelta(days=40))
    # B: 10 días hoy → 8 en D-2 → Fase I [7, 28).
    pig_b = _create_animal(client, "REP-B", _today() - timedelta(days=10))

    record1 = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day1,
            product["id"],
            [{"animal_id": pig_a["id"]}, {"animal_id": pig_b["id"]}],
            delivered="30",
            leftover="3",
        ),
    )
    assert record1.status_code == 201, record1.text

    record2 = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day2,
            product["id"],
            [{"animal_id": pig_a["id"]}],
            delivered="10",
            leftover="0",
        ),
    )
    assert record2.status_code == 201, record2.text

    direct = _create_category(client, "Medicina directa", "direct_animal")
    shared = _create_category(client, "Personal de granja", "shared_farm")
    inventory = _create_category(client, "Almacén", "inventory_related")
    overhead = _create_category(client, "Mantenimiento", "production_overhead")

    for payload in (
        _expense_payload(day1, direct["id"], "Vacuna REP-A", "50", animal_id=pig_a["id"]),
        _expense_payload(day1, shared["id"], "Personal del galpón", "100"),
        _expense_payload(day1, inventory["id"], "Jabón del almacén", "40"),
        _expense_payload(day1, overhead["id"], "Gasolina del generador", "20"),
    ):
        created = client.post("/api/v1/expenses", json=payload)
        assert created.status_code == 201, created.text

    return {
        "program": program,
        "product": product,
        "day1": day1,
        "day2": day2,
        "pig_a": pig_a,
        "pig_b": pig_b,
        "categories": {
            "direct": direct,
            "shared": shared,
            "inventory": inventory,
            "overhead": overhead,
        },
        "record1": record1.json(),
        "record2": record2.json(),
    }


# ---------------------------------------------------------------------------
# Autenticación y validación
# ---------------------------------------------------------------------------


def test_reports_endpoints_require_authentication(client: TestClient) -> None:
    for path in REPORT_ENDPOINTS:
        response = client.get(path)
        assert response.status_code == 401, f"{path}: {response.status_code}"


def test_invalid_period_is_rejected(client: TestClient, admin_user) -> None:
    _login(client)
    response = client.get(
        "/api/v1/reports/consumption/daily?from_date=2026-01-10&to_date=2026-01-01"
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_period"


# ---------------------------------------------------------------------------
# 1. Comparación manual de reportes contra los registros originales
# ---------------------------------------------------------------------------


def test_consumption_reports_match_source_records(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    # --- Registros originales (fuente de verdad) ---
    record1 = scenario["record1"]
    record2 = scenario["record2"]
    assert _dec(record1["quantity_consumed_kg"]) == Decimal("27")
    assert _dec(record2["quantity_consumed_kg"]) == Decimal("10")
    shares1 = {a["animal_code"]: a for a in record1["animals"]}
    # Reparto igualitario D-021: 30/2 = 15 entregado, 3/2 = 1.5 sobrante.
    assert _dec(shares1["REP-A"]["delivered_share_kg"]) == Decimal("15")
    assert _dec(shares1["REP-A"]["consumed_share_kg"]) == Decimal("13.5")

    # --- Consumo diario ---
    daily = client.get(f"/api/v1/reports/consumption/daily?{period}")
    assert daily.status_code == 200, daily.text
    daily_body = daily.json()
    assert [row["feeding_date"] for row in daily_body["items"]] == [
        day1.isoformat(),
        day2.isoformat(),
    ]
    day1_row, day2_row = daily_body["items"]
    assert _dec(day1_row["delivered_kg"]) == Decimal("30")
    assert _dec(day1_row["leftover_kg"]) == Decimal("3")
    assert _dec(day1_row["consumed_kg"]) == Decimal("27")
    assert _dec(day1_row["cost_hnl"]) == Decimal("27") * Decimal("12.5")  # 337.5
    assert _dec(day2_row["delivered_kg"]) == Decimal("10")
    assert _dec(day2_row["consumed_kg"]) == Decimal("10")
    assert _dec(day2_row["cost_hnl"]) == Decimal("125")
    # Suma manual: 30+10 = 40 entregado; 3+0 = 3 sobrante; 27+10 = 37 consumido.
    totals = daily_body["totals"]
    assert _dec(totals["delivered_kg"]) == Decimal("40")
    assert _dec(totals["leftover_kg"]) == Decimal("3")
    assert _dec(totals["consumed_kg"]) == Decimal("37")
    assert _dec(totals["cost_hnl"]) == Decimal("462.5")

    # --- Consumo por cerdo ---
    by_animal = client.get(f"/api/v1/reports/consumption/by-animal?{period}").json()
    rows = {row["animal_code"]: row for row in by_animal["items"]}
    # A: 15 (D-2) + 10 (D-1) = 25 entregado; 13.5 + 10 = 23.5 consumido.
    assert _dec(rows["REP-A"]["delivered_kg"]) == Decimal("25")
    assert _dec(rows["REP-A"]["consumed_kg"]) == Decimal("23.5")
    assert _dec(rows["REP-A"]["cost_hnl"]) == Decimal("23.5") * Decimal("12.5")  # 293.75
    assert rows["REP-A"]["feeding_days"] == 2
    # B: solo D-2.
    assert _dec(rows["REP-B"]["delivered_kg"]) == Decimal("15")
    assert _dec(rows["REP-B"]["consumed_kg"]) == Decimal("13.5")
    assert _dec(rows["REP-B"]["cost_hnl"]) == Decimal("168.75")
    assert rows["REP-B"]["feeding_days"] == 1
    assert _dec(by_animal["totals"]["consumed_kg"]) == Decimal("37")

    # --- Consumo por etapa ---
    by_stage = client.get(f"/api/v1/reports/consumption/by-stage?{period}").json()
    stage_rows = {row["stage_name"]: row for row in by_stage["items"]}
    # A está en Fase II (38 días en D-2); B en Fase I (8 días en D-2).
    assert _dec(stage_rows["Fase II"]["consumed_kg"]) == Decimal("23.5")
    assert _dec(stage_rows["Fase II"]["cost_hnl"]) == Decimal("293.75")
    assert stage_rows["Fase II"]["animal_count"] == 1
    assert _dec(stage_rows["Fase I"]["consumed_kg"]) == Decimal("13.5")
    assert _dec(stage_rows["Fase I"]["cost_hnl"]) == Decimal("168.75")

    # --- Consumo del grupo ---
    group = client.get(f"/api/v1/reports/consumption/group?{period}").json()
    group_totals = group["totals"]
    assert _dec(group_totals["delivered_kg"]) == Decimal("40")
    assert _dec(group_totals["leftover_kg"]) == Decimal("3")
    assert _dec(group_totals["consumed_kg"]) == Decimal("37")
    assert _dec(group_totals["cost_hnl"]) == Decimal("462.5")
    assert group_totals["record_count"] == 2
    assert group_totals["animal_count"] == 2
    assert group_totals["feeding_day_count"] == 2

    # Conciliación cruzada: por cerdo = por etapa = diario = grupo.
    assert _dec(by_animal["totals"]["consumed_kg"]) == _dec(group_totals["consumed_kg"])
    assert _dec(by_stage["totals"]["consumed_kg"]) == _dec(group_totals["consumed_kg"])
    assert _dec(daily_body["totals"]["consumed_kg"]) == _dec(group_totals["consumed_kg"])
    assert _dec(by_animal["totals"]["cost_hnl"]) == _dec(group_totals["cost_hnl"])
    assert _dec(by_stage["totals"]["cost_hnl"]) == _dec(group_totals["cost_hnl"])


def test_feeding_cost_reports_match_source_records(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    cost_by_animal = client.get(f"/api/v1/reports/feeding/cost-by-animal?{period}").json()
    rows = {row["animal_code"]: row for row in cost_by_animal["items"]}
    # Costo = Σ(consumo_asignado × 12.5) congelado por asignación.
    assert _dec(rows["REP-A"]["cost_hnl"]) == Decimal("293.75")
    assert _dec(rows["REP-B"]["cost_hnl"]) == Decimal("168.75")
    assert _dec(cost_by_animal["totals"]["cost_hnl"]) == Decimal("462.5")

    cost_by_stage = client.get(f"/api/v1/reports/feeding/cost-by-stage?{period}").json()
    stage_rows = {row["stage_name"]: row for row in cost_by_stage["items"]}
    assert _dec(stage_rows["Fase II"]["cost_hnl"]) == Decimal("293.75")
    assert _dec(stage_rows["Fase I"]["cost_hnl"]) == Decimal("168.75")
    assert _dec(cost_by_stage["totals"]["cost_hnl"]) == Decimal("462.5")

    # Conciliación con el resumen de alimentación original.
    summary = client.get(f"/api/v1/feeding/summary?{period}").json()
    assert _dec(summary["group_total_cost_hnl"]) == _dec(cost_by_animal["totals"]["cost_hnl"])
    assert _dec(summary["group_total_kg"]) == Decimal("37")


def test_production_reports_match_source_records(client: TestClient, admin_user) -> None:
    _login(client)
    # Ingredientes y compra ficticia: 100 kg maíz @ 10 y 100 kg soya @ 20.
    maize = _create_ingredient(client, "Maíz reporte")
    soy = _create_ingredient(client, "Soya reporte")
    purchase_day = date(2026, 11, 1)
    _create_purchase(client, maize["id"], "100", "10", purchase_day)
    _create_purchase(client, soy["id"], "100", "20", purchase_day)

    created_recipe = client.post(
        "/api/v1/recipes",
        json={
            "name": "Fórmula reporte",
            "batch_basis_kg": "100",
            "target_batch_weight_kg": "100",
            "initial_lines": [
                {"ingredient_id": maize["id"], "quantity_kg": "60"},
                {"ingredient_id": soy["id"], "quantity_kg": "40"},
            ],
        },
    )
    assert created_recipe.status_code == 201, created_recipe.text
    recipe = created_recipe.json()

    product = client.post(
        "/api/v1/production/feed-products", json={"name": "Concentrado reporte"}
    ).json()
    batch_response = client.post(
        "/api/v1/production/batches",
        json={
            "produced_at": "2026-11-10T08:00:00-06:00",
            "feed_product_id": product["id"],
            "recipe_version_id": recipe["active_version"]["id"],
            "actual_quantity_kg": "95",
            "manufacturing_overhead_total": "0",
            "idempotency_key": None,
        },
    )
    assert batch_response.status_code == 201, batch_response.text
    batch = batch_response.json()

    # Registro original del lote.
    assert _dec(batch["ingredient_cost_total"]) == Decimal("1400")  # 60×10 + 40×20
    expected_per_kg = (Decimal("1400") / Decimal("95")).quantize(Decimal("0.0001"))
    expected_per_bag = ((Decimal("1400") / Decimal("95")) * BAG_SIZE_KG).quantize(Decimal("0.0001"))
    assert _dec(batch["cost_per_kg"]) == expected_per_kg
    assert _dec(batch["cost_per_100lb_bag"]) == expected_per_bag

    # Reporte por saco de 100 lb: mismo lote, mismos snapshots.
    period = "from_date=2026-11-10&to_date=2026-11-10"
    per_bag = client.get(f"/api/v1/reports/production/cost-per-bag?{period}")
    assert per_bag.status_code == 200, per_bag.text
    per_bag_body = per_bag.json()
    assert len(per_bag_body["items"]) == 1
    row = per_bag_body["items"][0]
    assert row["batch_code"] == batch["batch_code"]
    assert _dec(row["actual_quantity_kg"]) == Decimal("95")
    assert _dec(row["ingredient_cost_hnl"]) == Decimal("1400")
    assert _dec(row["total_cost_hnl"]) == Decimal("1400")
    assert _dec(row["cost_per_kg"]) == expected_per_kg
    assert _dec(row["cost_per_100lb_bag"]) == expected_per_bag
    # Promedio ponderado calculado: 1400 / 95 × 45.359237.
    assert _dec(per_bag_body["totals"]["weighted_avg_cost_per_100lb_bag_hnl"]) == expected_per_bag
    assert per_bag_body["totals"]["batch_count"] == 1

    # Costo de ingredientes: Σ líneas = costo de ingredientes del lote.
    ingredient_costs = client.get(f"/api/v1/reports/production/ingredient-costs?{period}").json()
    ing_rows = {row["ingredient_name"]: row for row in ingredient_costs["items"]}
    assert _dec(ing_rows["Maíz reporte"]["quantity_kg"]) == Decimal("60")
    assert _dec(ing_rows["Maíz reporte"]["cost_hnl"]) == Decimal("600")
    assert _dec(ing_rows["Maíz reporte"]["avg_unit_cost_hnl_per_kg"]) == Decimal("10")
    assert _dec(ing_rows["Soya reporte"]["quantity_kg"]) == Decimal("40")
    assert _dec(ing_rows["Soya reporte"]["cost_hnl"]) == Decimal("800")
    assert _dec(ing_rows["Soya reporte"]["avg_unit_cost_hnl_per_kg"]) == Decimal("20")
    assert _dec(ingredient_costs["totals"]["cost_hnl"]) == _dec(batch["ingredient_cost_total"])
    assert _dec(ingredient_costs["totals"]["quantity_kg"]) == Decimal("100")
    assert ingredient_costs["totals"]["batch_count"] == 1

    # Filtro de fecha por día de fabricación (zona horaria de la granja).
    outside = client.get(
        "/api/v1/reports/production/cost-per-bag?from_date=2026-11-11&to_date=2026-11-12"
    ).json()
    assert outside["items"] == []
    assert outside["totals"]["batch_count"] == 0


def test_expenses_by_category_matches_source_records(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    categories = scenario["categories"]

    report = client.get(
        f"/api/v1/reports/expenses/by-category?from_date={day1.isoformat()}"
        f"&to_date={day2.isoformat()}"
    )
    assert report.status_code == 200, report.text
    body = report.json()

    rows = {row["category_name"]: row for row in body["items"]}
    assert _dec(rows["Medicina directa"]["total_hnl"]) == Decimal("50")
    assert rows["Medicina directa"]["expense_count"] == 1
    assert rows["Medicina directa"]["cost_behavior"] == "direct_animal"
    assert _dec(rows["Personal de granja"]["total_hnl"]) == Decimal("100")
    assert _dec(rows["Almacén"]["total_hnl"]) == Decimal("40")
    assert _dec(rows["Mantenimiento"]["total_hnl"]) == Decimal("20")

    # Suma manual: 50 + 100 + 40 + 20 = 210.
    assert _dec(body["totals"]["total_hnl"]) == Decimal("210")
    assert body["totals"]["expense_count"] == 4

    # Suma por mes coincide con el total (mismo conjunto de registros).
    month_key = day1.strftime("%Y-%m")
    assert [row["month"] for row in body["by_month"]] == [month_key]
    assert _dec(body["by_month"][0]["total_hnl"]) == Decimal("210")

    # Conciliación contra el listado original de gastos vigentes.
    listing = client.get(
        f"/api/v1/expenses?from_date={day1.isoformat()}&to_date={day2.isoformat()}"
        f"&status=posted&page_size=100"
    ).json()
    listing_total = sum(_dec(item["amount"]) for item in listing["items"])
    assert listing_total == _dec(body["totals"]["total_hnl"])

    # Filtro por categoría.
    filtered = client.get(
        f"/api/v1/reports/expenses/by-category?category_id={categories['shared']['id']}"
    ).json()
    assert filtered["totals"]["expense_count"] == 1
    assert _dec(filtered["totals"]["total_hnl"]) == Decimal("100")
    assert len(filtered["items"]) == 1


# ---------------------------------------------------------------------------
# 2. Verificación de filtros
# ---------------------------------------------------------------------------


def test_consumption_report_filters(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    pig_a = scenario["pig_a"]
    program = scenario["program"]
    stage_i = _stage_id(program, "Fase I")
    stage_ii = _stage_id(program, "Fase II")

    # Filtro de fecha: solo D-1 (10 kg, REP-A).
    only_day2 = client.get(
        f"/api/v1/reports/consumption/daily?from_date={day2.isoformat()}&to_date={day2.isoformat()}"
    ).json()
    assert len(only_day2["items"]) == 1
    assert _dec(only_day2["totals"]["consumed_kg"]) == Decimal("10")

    # Filtro por cerdo: REP-A consume 23.5 kg en el período completo.
    animal_filter = client.get(
        f"/api/v1/reports/consumption/by-animal?animal_id={pig_a['id']}"
        f"&from_date={day1.isoformat()}&to_date={day2.isoformat()}"
    ).json()
    assert len(animal_filter["items"]) == 1
    assert animal_filter["items"][0]["animal_code"] == "REP-A"
    assert _dec(animal_filter["totals"]["consumed_kg"]) == Decimal("23.5")

    # Filtro por cerdo en el consumo diario: D-2 solo la parte de REP-A (13.5).
    daily_animal = client.get(
        f"/api/v1/reports/consumption/daily?animal_id={pig_a['id']}"
        f"&from_date={day1.isoformat()}&to_date={day1.isoformat()}"
    ).json()
    assert _dec(daily_animal["totals"]["consumed_kg"]) == Decimal("13.5")
    assert _dec(daily_animal["totals"]["delivered_kg"]) == Decimal("15")

    # Filtro por etapa: Fase I solo REP-B (13.5); Fase II solo REP-A (23.5).
    stage_filter = client.get(
        f"/api/v1/reports/consumption/by-stage?stage_id={stage_i}"
        f"&from_date={day1.isoformat()}&to_date={day2.isoformat()}"
    ).json()
    assert len(stage_filter["items"]) == 1
    assert stage_filter["items"][0]["stage_name"] == "Fase I"
    assert _dec(stage_filter["totals"]["consumed_kg"]) == Decimal("13.5")

    stage_filter_ii = client.get(
        f"/api/v1/reports/consumption/group?stage_id={stage_ii}"
        f"&from_date={day1.isoformat()}&to_date={day2.isoformat()}"
    ).json()
    assert _dec(stage_filter_ii["totals"]["consumed_kg"]) == Decimal("23.5")
    assert stage_filter_ii["totals"]["animal_count"] == 1

    # Filtro combinado cerdo + etapa: REP-A en Fase I no tiene consumo.
    combined = client.get(
        f"/api/v1/reports/consumption/by-animal?animal_id={pig_a['id']}&stage_id={stage_i}"
    ).json()
    assert combined["items"] == []
    assert _dec(combined["totals"]["consumed_kg"]) == ZERO


def test_history_report_filters(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    pig_a = scenario["pig_a"]
    direct_category = scenario["categories"]["direct"]

    ingredient = _create_ingredient(client, "Historial ingrediente")
    _create_purchase(client, ingredient["id"], "50", "8", day1)

    # Historial completo: 2 alimentaciones + 1 compra + 4 gastos = 7.
    full = client.get(
        f"/api/v1/reports/history?from_date={day1.isoformat()}&to_date={day2.isoformat()}"
        f"&page_size=100"
    )
    assert full.status_code == 200, full.text
    full_body = full.json()
    assert full_body["total"] == 7
    assert full_body["totals"]["feeding"]["count"] == 2
    assert _dec(full_body["totals"]["feeding"]["amount_hnl"]) == Decimal("462.5")
    assert full_body["totals"]["purchase"]["count"] == 1
    assert _dec(full_body["totals"]["purchase"]["amount_hnl"]) == Decimal("400")  # 50 × 8
    assert full_body["totals"]["expense"]["count"] == 4
    assert _dec(full_body["totals"]["expense"]["amount_hnl"]) == Decimal("210")

    # Orden descendente por fecha.
    dates = [entry["entry_date"] for entry in full_body["items"]]
    assert dates == sorted(dates, reverse=True)

    # Filtro por tipo.
    feeding_only = client.get(
        f"/api/v1/reports/history?entry_type=feeding&from_date={day1.isoformat()}"
        f"&to_date={day2.isoformat()}"
    ).json()
    assert feeding_only["total"] == 2
    assert {entry["entry_type"] for entry in feeding_only["items"]} == {"feeding"}

    purchase_only = client.get("/api/v1/reports/history?entry_type=purchase").json()
    assert purchase_only["total"] == 1

    expense_only = client.get(
        f"/api/v1/reports/history?entry_type=expense&from_date={day1.isoformat()}"
    ).json()
    assert expense_only["total"] == 4

    # Filtro por cerdo: excluye compras; alimentación con REP-A (2) +
    # gastos que lo afectan (directo 1 + su porción shared 1) = 4.
    animal_filtered = client.get(
        f"/api/v1/reports/history?animal_id={pig_a['id']}&from_date={day1.isoformat()}"
        f"&to_date={day2.isoformat()}&page_size=100"
    ).json()
    assert animal_filtered["total"] == 4
    assert "purchase" not in {entry["entry_type"] for entry in animal_filtered["items"]}
    assert animal_filtered["totals"]["purchase"]["count"] == 0

    # Filtro por categoría: solo gastos de esa categoría.
    category_filtered = client.get(
        f"/api/v1/reports/history?category_id={direct_category['id']}"
    ).json()
    assert category_filtered["total"] == 1
    assert category_filtered["items"][0]["entry_type"] == "expense"
    assert _dec(category_filtered["items"][0]["amount_hnl"]) == Decimal("50")

    # Paginación.
    page1 = client.get(
        f"/api/v1/reports/history?from_date={day1.isoformat()}&to_date={day2.isoformat()}"
        f"&page=1&page_size=3"
    ).json()
    assert page1["total"] == 7
    assert len(page1["items"]) == 3
    assert page1["page"] == 1
    page3 = client.get(
        f"/api/v1/reports/history?from_date={day1.isoformat()}&to_date={day2.isoformat()}"
        f"&page=3&page_size=3"
    ).json()
    assert len(page3["items"]) == 1


def test_comparison_and_accumulated_cost_reports(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    # Costo acumulado por cerdo (reporte existente, ahora con data_flags).
    accumulated = client.get(f"/api/v1/reports/animal-costs?{period}")
    assert accumulated.status_code == 200, accumulated.text
    acc_body = accumulated.json()
    acc_rows = {row["animal_code"]: row for row in acc_body["by_animal"]}
    # REP-A: alimentación 293.75 + directo 50 + compartido 50 = 393.75.
    assert _dec(acc_rows["REP-A"]["total_hnl"]) == Decimal("393.75")
    # REP-B: alimentación 168.75 + compartido 50 = 218.75.
    assert _dec(acc_rows["REP-B"]["total_hnl"]) == Decimal("218.75")
    group = acc_body["group"]
    # Asignado: 393.75 + 218.75 = 612.5; sin distribuir: 40 + 20 = 60.
    assert _dec(group["animal_assigned_total_hnl"]) == Decimal("612.5")
    assert _dec(group["undistributed_total_hnl"]) == Decimal("60")
    assert _dec(group["total_hnl"]) == Decimal("672.5")  # 462.5 + 210
    assert _dec(group["animal_assigned_total_hnl"]) + _dec(
        group["undistributed_total_hnl"]
    ) == _dec(group["total_hnl"])
    assert "data_flags" in acc_body

    # Comparación: promedio = 612.5 / 2 = 306.25.
    comparison = client.get(f"/api/v1/reports/comparison?{period}")
    assert comparison.status_code == 200, comparison.text
    comp_body = comparison.json()
    comp_rows = {row["animal_code"]: row for row in comp_body["rows"]}
    assert _dec(comp_body["group"]["average_per_animal_hnl"]) == Decimal("306.25")
    assert comp_body["group"]["animal_count"] == 2
    assert _dec(comp_body["group"]["total_hnl"]) == Decimal("672.5")

    # REP-A: 393.75 − 306.25 = +87.5; 393.75 / 612.5 × 100 = 64.29 %.
    assert _dec(comp_rows["REP-A"]["diff_vs_average_hnl"]) == Decimal("87.5000")
    assert _dec(comp_rows["REP-A"]["percent_of_group_total"]) == Decimal("64.29")
    # REP-B: 218.75 − 306.25 = −87.5; 218.75 / 612.5 × 100 = 35.71 %.
    assert _dec(comp_rows["REP-B"]["diff_vs_average_hnl"]) == Decimal("-87.5000")
    assert _dec(comp_rows["REP-B"]["percent_of_group_total"]) == Decimal("35.71")
    # Los porcentajes suman 100.
    assert _dec(comp_rows["REP-A"]["percent_of_group_total"]) + _dec(
        comp_rows["REP-B"]["percent_of_group_total"]
    ) == Decimal("100.00")
    # Consumo real incluido en la comparación.
    assert _dec(comp_rows["REP-A"]["consumed_kg"]) == Decimal("23.5")
    assert _dec(comp_rows["REP-B"]["consumed_kg"]) == Decimal("13.5")
    # Conciliación con el reporte de costo acumulado.
    assert _dec(comp_rows["REP-A"]["total_cost_hnl"]) == _dec(acc_rows["REP-A"]["total_hnl"])
    assigned = sum(_dec(row["total_cost_hnl"]) for row in comp_body["rows"])
    assert assigned == _dec(comp_body["group"]["animals_assigned_total_hnl"])


# ---------------------------------------------------------------------------
# 3. Períodos sin datos
# ---------------------------------------------------------------------------


def test_reports_return_empty_results_for_period_without_data(
    client: TestClient, admin_user
) -> None:
    _login(client)
    empty_period = "from_date=2030-01-01&to_date=2030-01-31"

    checks = [
        (f"/api/v1/reports/consumption/daily?{empty_period}", "items"),
        (f"/api/v1/reports/consumption/by-animal?{empty_period}", "items"),
        (f"/api/v1/reports/consumption/by-stage?{empty_period}", "items"),
        (f"/api/v1/reports/feeding/cost-by-animal?{empty_period}", "items"),
        (f"/api/v1/reports/feeding/cost-by-stage?{empty_period}", "items"),
        (f"/api/v1/reports/production/cost-per-bag?{empty_period}", "items"),
        (f"/api/v1/reports/production/ingredient-costs?{empty_period}", "items"),
        (f"/api/v1/reports/expenses/by-category?{empty_period}", "items"),
        (f"/api/v1/reports/comparison?{empty_period}", "rows"),
        (f"/api/v1/reports/animal-costs?{empty_period}", "by_animal"),
    ]
    for path, key in checks:
        response = client.get(path)
        assert response.status_code == 200, f"{path}: {response.text}"
        body = response.json()
        assert body[key] == [], f"{path}: se esperaban filas vacías"
        assert "notes" in body or "group" in body

    group = client.get(f"/api/v1/reports/consumption/group?{empty_period}").json()
    assert _dec(group["totals"]["consumed_kg"]) == ZERO
    assert _dec(group["totals"]["cost_hnl"]) == ZERO
    assert group["totals"]["record_count"] == 0
    assert group["totals"]["animal_count"] == 0

    comparison = client.get(f"/api/v1/reports/comparison?{empty_period}").json()
    assert comparison["group"]["animal_count"] == 0
    assert _dec(comparison["group"]["average_per_animal_hnl"]) == ZERO

    history = client.get(f"/api/v1/reports/history?{empty_period}").json()
    assert history["total"] == 0
    assert history["items"] == []
    assert _dec(history["totals"]["feeding"]["amount_hnl"]) == ZERO

    per_bag = client.get(f"/api/v1/reports/production/cost-per-bag?{empty_period}").json()
    assert per_bag["totals"]["weighted_avg_cost_per_100lb_bag_hnl"] is None


# ---------------------------------------------------------------------------
# 4. Cambios en los registros se reflejan en los reportes
# ---------------------------------------------------------------------------


def test_reports_reflect_voided_and_edited_records(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    # Estado inicial.
    group_before = client.get(f"/api/v1/reports/consumption/group?{period}").json()
    assert _dec(group_before["totals"]["consumed_kg"]) == Decimal("37")
    assert _dec(group_before["totals"]["cost_hnl"]) == Decimal("462.5")

    # Anular el registro de D-2 (10 kg): sale de los reportes de consumo.
    voided = client.post(
        f"/api/v1/feeding-records/{scenario['record2']['id']}/void",
        json={"reason": "Prueba de reportes"},
    )
    assert voided.status_code == 200, voided.text

    group_after = client.get(f"/api/v1/reports/consumption/group?{period}").json()
    assert _dec(group_after["totals"]["consumed_kg"]) == Decimal("27")
    assert _dec(group_after["totals"]["cost_hnl"]) == Decimal("337.5")
    assert group_after["totals"]["record_count"] == 1

    daily_after = client.get(f"/api/v1/reports/consumption/daily?{period}").json()
    assert len(daily_after["items"]) == 1
    assert daily_after["items"][0]["feeding_date"] == day1.isoformat()

    # El historial conserva el registro anulado con su estado (nunca se borra).
    history = client.get(
        f"/api/v1/reports/history?entry_type=feeding&from_date={day1.isoformat()}"
        f"&to_date={day2.isoformat()}&page_size=100"
    ).json()
    assert history["total"] == 2
    statuses = {entry["entity_id"]: entry["status"] for entry in history["items"]}
    assert statuses[scenario["record2"]["id"]] == "voided"
    assert statuses[scenario["record1"]["id"]] == "posted"

    # Editar un gasto: el reporte por categoría refleja el nuevo monto.
    expense = client.post(
        "/api/v1/expenses",
        json=_expense_payload(
            day2,
            scenario["categories"]["direct"]["id"],
            "Gasto editable",
            "10",
            animal_id=scenario["pig_a"]["id"],
        ),
    )
    assert expense.status_code == 201, expense.text
    expense_id = expense.json()["id"]

    before_edit = client.get(f"/api/v1/reports/expenses/by-category?{period}").json()
    direct_row = next(
        row for row in before_edit["items"] if row["category_name"] == "Medicina directa"
    )
    assert _dec(direct_row["total_hnl"]) == Decimal("60")  # 50 + 10

    updated = client.patch(f"/api/v1/expenses/{expense_id}", json={"amount": "75"})
    assert updated.status_code == 200, updated.text

    after_edit = client.get(f"/api/v1/reports/expenses/by-category?{period}").json()
    direct_row = next(
        row for row in after_edit["items"] if row["category_name"] == "Medicina directa"
    )
    assert _dec(direct_row["total_hnl"]) == Decimal("125")  # 50 + 75
    assert _dec(after_edit["totals"]["total_hnl"]) == Decimal("285")  # 210 + 75

    # Anular el gasto: sale de los reportes de gastos y de costo acumulado.
    void_expense = client.post(
        f"/api/v1/expenses/{expense_id}/void", json={"reason": "Prueba de reportes"}
    )
    assert void_expense.status_code == 200

    after_void = client.get(f"/api/v1/reports/expenses/by-category?{period}").json()
    direct_row = next(
        row for row in after_void["items"] if row["category_name"] == "Medicina directa"
    )
    assert _dec(direct_row["total_hnl"]) == Decimal("50")

    accumulated = client.get(f"/api/v1/reports/animal-costs?{period}").json()
    acc_rows = {row["animal_code"]: row for row in accumulated["by_animal"]}
    # REP-A tras anular la alimentación de D-2 y el gasto extra:
    # 13.5×12.5 (D-2) = 168.75 + directo 50 + compartido 50 = 268.75.
    assert _dec(acc_rows["REP-A"]["feeding_cost_hnl"]) == Decimal("168.75")
    assert _dec(acc_rows["REP-A"]["direct_expense_hnl"]) == Decimal("50")
    assert _dec(acc_rows["REP-A"]["total_hnl"]) == Decimal("268.75")


def test_reports_reflect_voided_production_batch(client: TestClient, admin_user) -> None:
    _login(client)
    maize = _create_ingredient(client, "Maíz anulado")
    _create_purchase(client, maize["id"], "100", "10", date(2026, 11, 1))
    created_recipe = client.post(
        "/api/v1/recipes",
        json={
            "name": "Fórmula anulable",
            "batch_basis_kg": "100",
            "target_batch_weight_kg": "100",
            "initial_lines": [{"ingredient_id": maize["id"], "quantity_kg": "100"}],
        },
    )
    assert created_recipe.status_code == 201, created_recipe.text
    recipe = created_recipe.json()
    product = client.post(
        "/api/v1/production/feed-products", json={"name": "Concentrado anulable"}
    ).json()
    batch = client.post(
        "/api/v1/production/batches",
        json={
            "produced_at": "2026-11-12T08:00:00-06:00",
            "feed_product_id": product["id"],
            "recipe_version_id": recipe["active_version"]["id"],
            "actual_quantity_kg": "100",
            "manufacturing_overhead_total": "0",
            "idempotency_key": None,
        },
    ).json()
    period = "from_date=2026-11-12&to_date=2026-11-12"

    before = client.get(f"/api/v1/reports/production/cost-per-bag?{period}").json()
    assert before["totals"]["batch_count"] == 1

    voided = client.post(f"/api/v1/production/batches/{batch['id']}/void")
    assert voided.status_code == 200, voided.text

    after = client.get(f"/api/v1/reports/production/cost-per-bag?{period}").json()
    assert after["totals"]["batch_count"] == 0
    assert after["items"] == []

    ingredients_after = client.get(f"/api/v1/reports/production/ingredient-costs?{period}").json()
    assert ingredients_after["items"] == []
    assert _dec(ingredients_after["totals"]["cost_hnl"]) == ZERO


# ---------------------------------------------------------------------------
# 5. Los reportes no mezclan datos estimados con datos reales
# ---------------------------------------------------------------------------


def test_reports_use_only_registered_values_not_planned_rations(
    client: TestClient, admin_user
) -> None:
    """El consumo reportado es el registrado, no ración planificada × días.

    Raciones del programa (estimadas, D-002 pendiente): Fase I 0.10 kg/día,
    Fase II 0.50 kg/día. Si el reporte mezclara estimados, REP-B tendría
    0.10 kg y no 13.5 kg.
    """
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    group = client.get(f"/api/v1/reports/consumption/group?{period}").json()
    # Registrado: 27 + 10 = 37 kg. Planificado sería ≈ 0.1 + 0.5 (un día cada uno).
    assert _dec(group["totals"]["consumed_kg"]) == Decimal("37")

    by_animal = client.get(f"/api/v1/reports/consumption/by-animal?{period}").json()
    rows = {row["animal_code"]: row for row in by_animal["items"]}
    # REP-B (Fase I, ración planificada 0.10 kg/día): reportado 13.5 kg reales.
    assert _dec(rows["REP-B"]["consumed_kg"]) == Decimal("13.5")
    assert _dec(rows["REP-B"]["consumed_kg"]) != Decimal("0.10")
    # REP-A (Fase II, ración planificada 0.50 kg/día): reportado 23.5 kg reales.
    assert _dec(rows["REP-A"]["consumed_kg"]) == Decimal("23.5")
    assert _dec(rows["REP-A"]["consumed_kg"]) != Decimal("0.50")

    # Ningún campo de la respuesta contiene raciones o valores planificados.
    def assert_no_estimated_keys(payload, path="") -> None:
        if isinstance(payload, dict):
            for key, value in payload.items():
                lowered = key.lower()
                assert "ration" not in lowered, f"{path}.{key} expone ración planificada"
                assert "planific" not in lowered, f"{path}.{key} expone valor planificado"
                assert "estimat" not in lowered, f"{path}.{key} expone valor estimado"
                assert_no_estimated_keys(value, f"{path}.{key}")
        elif isinstance(payload, list):
            for index, value in enumerate(payload):
                assert_no_estimated_keys(value, f"{path}[{index}]")

    assert_no_estimated_keys(group, "group")
    assert_no_estimated_keys(by_animal, "by_animal")

    # Fecha de nacimiento estimada: el consumo sigue siendo el registrado.
    estimated_pig = client.post(
        "/api/v1/animals",
        json={
            "code": "REP-EST",
            "birth_date": (_today() - timedelta(days=12)).isoformat(),
            "birth_date_is_estimated": True,
            "production_purpose": "fattening",
            "status": "active",
        },
    )
    assert estimated_pig.status_code == 201, estimated_pig.text
    product = scenario["product"]
    record = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day1,
            product["id"],
            [{"animal_id": estimated_pig.json()["id"]}],
            delivered="5",
            leftover="1",
        ),
    )
    assert record.status_code == 201, record.text

    with_estimated = client.get(
        f"/api/v1/reports/consumption/by-animal?animal_id={estimated_pig.json()['id']}"
        f"&from_date={day1.isoformat()}&to_date={day1.isoformat()}"
    ).json()
    # 5 − 1 = 4 kg reales; la fecha estimada no altera ni inventa consumo.
    assert _dec(with_estimated["totals"]["consumed_kg"]) == Decimal("4")


def test_incomplete_data_is_flagged_not_estimated(client: TestClient, admin_user) -> None:
    """Filas sin etapa o sin costo se marcan como incompletas y se excluyen."""
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]
    period = f"from_date={day1.isoformat()}&to_date={day2.isoformat()}"

    # Cerdo sin fecha de nacimiento: etapa no calculable → snapshot null.
    no_birth = client.post(
        "/api/v1/animals",
        json={
            "code": "REP-SIN-FECHA",
            "production_purpose": "fattening",
            "status": "active",
        },
    )
    assert no_birth.status_code == 201, no_birth.text
    record = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day2,
            scenario["product"]["id"],
            [{"animal_id": no_birth.json()["id"]}],
            delivered="8",
            leftover="0",
        ),
    )
    assert record.status_code == 201, record.text

    stage_report = client.get(f"/api/v1/reports/consumption/by-stage?{period}").json()
    # Aparece como fila incompleta, sin inventar una etapa.
    assert any(row["stage_id"] is None for row in stage_report["items"])
    assert stage_report["data_flags"]["rows_without_stage"] >= 1

    # Simular un registro legado sin costo congelado (dato incompletos real).
    with SessionLocal() as db:
        allocation = db.scalar(
            select_animal_allocation(scenario["pig_b"]["id"], scenario["record1"]["id"])
        )
        assert allocation is not None
        allocation.cost_snapshot = None
        db.commit()

    cost_report = client.get(f"/api/v1/reports/feeding/cost-by-animal?{period}").json()
    assert cost_report["data_flags"]["rows_without_cost"] == 1
    cost_rows = {row["animal_code"]: row for row in cost_report["items"]}
    # REP-B queda sin costo (excluido, no estimado) y la fila lo declara.
    assert _dec(cost_rows["REP-B"]["cost_hnl"]) == ZERO
    assert cost_rows["REP-B"]["missing_cost_allocations"] == 1
    # Total = solo lo registrado con costo:
    # REP-A 293.75 + REP-B 0 + sin fecha 8×12.5 = 393.75.
    assert _dec(cost_report["totals"]["cost_hnl"]) == Decimal("393.75")

    # El consumo en kg sigue completo (los kg sí están registrados).
    consumption = client.get(f"/api/v1/reports/consumption/by-animal?{period}").json()
    conv_rows = {row["animal_code"]: row for row in consumption["items"]}
    assert _dec(conv_rows["REP-B"]["consumed_kg"]) == Decimal("13.5")
    assert consumption["data_flags"]["rows_without_cost"] == 1

    # Notas explican que los incompletos no se estiman.
    assert any("data_flags" in note for note in cost_report["notes"])


def select_animal_allocation(animal_id: str, record_id: str):
    from sqlalchemy import select

    return select(FeedingRecordAnimal).where(
        FeedingRecordAnimal.animal_id == UUID(animal_id),
        FeedingRecordAnimal.feeding_record_id == UUID(record_id),
    )


# ---------------------------------------------------------------------------
# 6. Exportación CSV
# ---------------------------------------------------------------------------


def test_report_csv_export(client: TestClient, admin_user) -> None:
    scenario = _feed_scenario(client)
    day1 = scenario["day1"]
    day2 = scenario["day2"]

    response = client.get(
        f"/api/v1/reports/consumption/daily?from_date={day1.isoformat()}"
        f"&to_date={day2.isoformat()}&format=csv"
    )
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "consumo-diario.csv" in response.headers.get("content-disposition", "")
    lines = response.text.strip().splitlines()
    assert "fecha" in lines[0] and "entregado_kg" in lines[0]
    assert len(lines) == 3  # encabezado + 2 días

    # CSV de gastos por categoría.
    expenses_csv = client.get("/api/v1/reports/expenses/by-category?format=csv")
    assert expenses_csv.status_code == 200
    assert "text/csv" in expenses_csv.headers["content-type"]
    assert "categoria" in expenses_csv.text.splitlines()[0]

    # CSV del historial con todos los tipos.
    history_csv = client.get(
        f"/api/v1/reports/history?from_date={day1.isoformat()}&to_date={day2.isoformat()}"
        f"&format=csv"
    )
    assert history_csv.status_code == 200
    assert "Alimentación" in history_csv.text
    assert "Gasto" in history_csv.text
