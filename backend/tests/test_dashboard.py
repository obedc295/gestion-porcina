"""Pruebas del panel de indicadores (Fase 8).

Verifica que cada indicador concilie con sus registros fuente y que el
endpoint no introduzca cálculos propios ni sustituya datos históricos.
"""

from datetime import timedelta
from decimal import Decimal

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

ENDPOINT = "/api/v1/dashboard/summary"


def test_dashboard_requires_authentication(client: TestClient) -> None:
    assert client.get(ENDPOINT).status_code == 401


def test_dashboard_summary_is_empty_without_data(client: TestClient, admin_user) -> None:
    _login(client)

    response = client.get(ENDPOINT)

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["active_animals"] == 0
    assert data["animals_by_stage"] == []
    assert data["feed_products"] == []
    assert Decimal(data["feed_stock_total_kg"]) == Decimal("0")
    assert data["ingredients_below_reorder"] == []
    assert Decimal(data["feeding_consumed_kg"]) == Decimal("0")
    assert Decimal(data["feeding_cost_hnl"]) == Decimal("0")
    assert data["feeding_record_count"] == 0
    assert Decimal(data["expenses_total_hnl"]) == Decimal("0")
    assert data["expense_count"] == 0


def test_dashboard_rejects_invalid_period(client: TestClient, admin_user) -> None:
    _login(client)

    response = client.get(f"{ENDPOINT}?from_date=2026-12-10&to_date=2026-12-01")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_period"


def test_dashboard_summary_matches_source_records(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)

    today = _today()
    pig_a = _create_animal(client, "DASH-1", today - timedelta(days=10))
    pig_b = _create_animal(client, "DASH-2", today - timedelta(days=12))
    sold = _create_animal(client, "DASH-3", today - timedelta(days=10))
    status = client.post(f"/api/v1/animals/{sold['id']}/status", json={"status": "sold"})
    assert status.status_code == 200, status.text

    # Concentrado con stock sembrado (10.000 kg) por el helper de alimentación.
    product = _create_feed_product(client)

    # Ingrediente bajo mínimo (sin stock) y otro sin nivel mínimo.
    below = client.post(
        "/api/v1/catalog/ingredients",
        json={"name": "Maíz", "reorder_level_kg": "500", "is_active": True},
    )
    assert below.status_code == 201, below.text
    without_level = client.post(
        "/api/v1/catalog/ingredients",
        json={"name": "Pastura", "is_active": True},
    )
    assert without_level.status_code == 201, without_level.text

    # Consumo real: entregado 30 − sobrante 3 = 27 kg.
    record = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            today,
            product["id"],
            [{"animal_id": pig_a["id"]}, {"animal_id": pig_b["id"]}],
            delivered="30",
            leftover="3",
        ),
    )
    assert record.status_code == 201, record.text

    category = _create_category(client, "Servicios", "shared_farm")
    expense = client.post(
        "/api/v1/expenses",
        json=_expense_payload(today, category["id"], "Reparación de tranquina", "450"),
    )
    assert expense.status_code == 201, expense.text

    response = client.get(ENDPOINT)
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["active_animals"] == 2
    assert len(data["animals_by_stage"]) == 1
    assert data["animals_by_stage"][0]["stage_name"] == "Fase I"
    assert data["animals_by_stage"][0]["animal_count"] == 2
    assert data["animals_by_stage"][0]["stage_id"]

    assert len(data["feed_products"]) == 1
    assert data["feed_products"][0]["name"] == product["name"]
    # 10.000 kg sembrados − 27 kg descontados por el registro de alimentación.
    assert Decimal(data["feed_products"][0]["stock_kg"]) == Decimal("9973")
    assert Decimal(data["feed_stock_total_kg"]) == Decimal("9973")

    assert [item["name"] for item in data["ingredients_below_reorder"]] == ["Maíz"]
    below_item = data["ingredients_below_reorder"][0]
    assert Decimal(below_item["current_stock_kg"]) == Decimal("0")
    assert Decimal(below_item["reorder_level_kg"]) == Decimal("500")

    assert Decimal(data["feeding_consumed_kg"]) == Decimal("27")
    assert data["feeding_record_count"] == 1
    # Costo congelado del registro: 27 kg × 12.50 HNL/kg (PPM sembrado).
    assert Decimal(data["feeding_cost_hnl"]) == Decimal("337.5")

    assert Decimal(data["expenses_total_hnl"]) == Decimal("450")
    assert data["expense_count"] == 1


def test_dashboard_period_filter_matches_source_records(client: TestClient, admin_user) -> None:
    _login(client)
    today = _today()
    category = _create_category(client, "Alimentación", "shared_farm")
    client.post(
        "/api/v1/expenses",
        json=_expense_payload(today, category["id"], "Gasto de hoy", "100"),
    )

    in_period = client.get(f"{ENDPOINT}?from_date={today.isoformat()}").json()
    assert Decimal(in_period["expenses_total_hnl"]) == Decimal("100")
    assert in_period["expense_count"] == 1

    past = today - timedelta(days=365)
    out_of_period = client.get(
        f"{ENDPOINT}?from_date={past.isoformat()}&to_date={past.isoformat()}"
    ).json()
    assert Decimal(out_of_period["expenses_total_hnl"]) == Decimal("0")
    assert out_of_period["expense_count"] == 0
    # Los indicadores de estado (sin período) no se filtran por fechas.
    assert out_of_period["active_animals"] == 0
