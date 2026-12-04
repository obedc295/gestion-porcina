"""Pruebas del módulo de gastos y costos (fase de gastos y distribución).

Cubre los criterios obligatorios:
- registrar gastos de diferentes categorías;
- editar un gasto conservando trazabilidad;
- consultar gastos de un período;
- costo acumulado por cerdo;
- costo total del grupo;
- evitar duplicaciones de costos;
- registros históricos inmutables ante cambios de precio.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from test_feeding import (
    _create_animal,
    _create_feed_product,
    _login,
    _record_payload,
    _setup_program,
    _today,
)

from app.core.database import SessionLocal
from app.models.user import User
from app.services.inventory import get_current_stock_and_cost, register_movement


def _create_category(client: TestClient, name: str, cost_behavior: str) -> dict:
    response = client.post(
        "/api/v1/expense-categories",
        json={"name": name, "cost_behavior": cost_behavior},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _expense_payload(
    expense_date: date,
    category_id: str,
    description: str,
    amount: str,
    **overrides,
) -> dict:
    payload = {
        "expense_date": expense_date.isoformat(),
        "category_id": category_id,
        "description": description,
        "amount": amount,
        **overrides,
    }
    return payload


def _first_user_id() -> UUID:
    with SessionLocal() as db:
        user = db.scalar(select(User).order_by(User.created_at).limit(1))
        assert user is not None
        return user.id


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------


def test_expenses_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/expenses").status_code == 401
    assert client.post("/api/v1/expenses", json={}).status_code == 401
    assert client.get("/api/v1/expense-categories").status_code == 401
    assert client.get("/api/v1/reports/animal-costs").status_code == 401
    assert (
        client.get("/api/v1/animals/00000000-0000-0000-0000-000000000000/feeding-costs").status_code
        == 401
    )


# ---------------------------------------------------------------------------
# 1. Registrar gastos de diferentes categorías
# ---------------------------------------------------------------------------


def test_register_expenses_across_categories(client: TestClient, admin_user) -> None:
    _login(client)
    pig = _create_animal(client, "G-100", _today() - timedelta(days=40))
    direct = _create_category(client, "Veterinario", "direct_animal")
    shared = _create_category(client, "Luz y agua", "shared_farm")
    inventory = _create_category(client, "Insumos de almacén", "inventory_related")
    overhead = _create_category(client, "Combustible", "production_overhead")

    day = _today() - timedelta(days=5)

    created_direct = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, direct["id"], "Vacuna cerda G-100", "150", animal_id=pig["id"]),
    )
    assert created_direct.status_code == 201, created_direct.text
    body = created_direct.json()
    assert body["cost_behavior"] == "direct_animal"
    assert body["animal_code"] == "G-100"
    assert body["allocation_method"] == "direct"
    assert Decimal(str(body["amount"])) == Decimal("150")
    assert body["status"] == "posted"

    created_shared = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Recibo de luz del galpón", "800"),
    )
    assert created_shared.status_code == 201, created_shared.text
    # D-008: los compartidos se reparten en partes iguales entre cerdo activos.
    shared_body = created_shared.json()
    assert shared_body["animal_id"] is None
    assert shared_body["allocation_method"] == "equal_animals"
    assert len(shared_body["allocations"]) == 1
    assert shared_body["allocations"][0]["animal_code"] == "G-100"
    assert Decimal(str(shared_body["allocations"][0]["allocated_amount"])) == Decimal("800")
    basis = shared_body["allocations"][0]["allocation_basis_snapshot"]
    assert basis["method"] == "equal_animals"

    for category, amount, description in (
        (inventory, "300", "Jabón y bolsas"),
        (overhead, "250", "Gasolina del generador"),
    ):
        response = client.post(
            "/api/v1/expenses",
            json=_expense_payload(day, category["id"], description, amount),
        )
        assert response.status_code == 201, response.text
        assert response.json()["cost_behavior"] == category["cost_behavior"]

    # Regla de vínculo: directo exige cerdo; compartido rechaza cerdo.
    missing_animal = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, direct["id"], "Sin cerdo", "10"),
    )
    assert missing_animal.status_code == 422
    assert missing_animal.json()["error"]["code"] == "expense_animal_required"

    with_animal = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Con cerdo", "10", animal_id=pig["id"]),
    )
    assert with_animal.status_code == 422
    assert with_animal.json()["error"]["code"] == "expense_animal_not_allowed"


# ---------------------------------------------------------------------------
# 2. Editar un gasto conservando trazabilidad
# ---------------------------------------------------------------------------


def test_edit_expense_keeps_traceability(client: TestClient, admin_user) -> None:
    _login(client)
    shared = _create_category(client, "Servicio genérico", "shared_farm")
    day = _today() - timedelta(days=4)

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Reparación de cerco", "400"),
    )
    assert created.status_code == 201, created.text
    expense_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"amount": "450.5", "description": "Reparación de cerco (corregido)"},
    )
    assert updated.status_code == 200, updated.text
    assert Decimal(str(updated.json()["amount"])) == Decimal("450.5")

    # Historial de auditoría: conserva valores previos y nuevos.
    history = client.get(f"/api/v1/expenses/{expense_id}/history")
    assert history.status_code == 200
    entries = history.json()
    actions = [entry["action"] for entry in entries]
    assert "expense.updated" in actions
    assert "expense.created" in actions

    update_entry = next(e for e in entries if e["action"] == "expense.updated")
    assert update_entry["before_data"]["amount"] == "400.0000"
    assert update_entry["after_data"]["amount"] == "450.5000"
    assert update_entry["before_data"]["description"] == "Reparación de cerco"

    # El listado refleja la corrección vigente.
    listing = client.get(f"/api/v1/expenses?from_date={day.isoformat()}").json()
    assert listing["total"] == 1
    assert Decimal(str(listing["items"][0]["amount"])) == Decimal("450.5")

    # Un gasto anulado no se puede editar.
    voided = client.post(
        f"/api/v1/expenses/{expense_id}/void",
        json={"reason": "Duplicado"},
    )
    assert voided.status_code == 200
    assert voided.json()["status"] == "voided"
    assert "Duplicado" in voided.json()["void_reason"]

    edit_voided = client.patch(f"/api/v1/expenses/{expense_id}", json={"amount": "1"})
    assert edit_voided.status_code == 409

    # Nunca se borra: el gasto anulado sigue consultable.
    fetched = client.get(f"/api/v1/expenses/{expense_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "voided"


# ---------------------------------------------------------------------------
# 3. Consultar gastos de un período
# ---------------------------------------------------------------------------


def test_list_expenses_by_period_and_category(client: TestClient, admin_user) -> None:
    _login(client)
    shared = _create_category(client, "Varios", "shared_farm")
    other = _create_category(client, "Impuestos", "shared_farm")

    day1 = date(2026, 10, 5)
    day2 = date(2026, 10, 15)
    day3 = date(2026, 10, 25)

    for day, category, amount in (
        (day1, shared, "100"),
        (day2, shared, "200"),
        (day3, other, "300"),
    ):
        response = client.post(
            "/api/v1/expenses",
            json=_expense_payload(day, category["id"], f"Gasto {day.isoformat()}", amount),
        )
        assert response.status_code == 201, response.text

    # Período: solo octubre 10–20.
    period = client.get("/api/v1/expenses?from_date=2026-10-10&to_date=2026-10-20")
    assert period.status_code == 200
    body = period.json()
    assert body["total"] == 1
    assert body["items"][0]["expense_date"] == "2026-10-15"
    assert body["from_date"] == "2026-10-10"
    assert body["to_date"] == "2026-10-20"

    # Filtro por categoría.
    by_category = client.get(f"/api/v1/expenses?category_id={shared['id']}")
    assert by_category.json()["total"] == 2

    # Todo el mes, ordenado por fecha descendente.
    month = client.get("/api/v1/expenses?from_date=2026-10-01&to_date=2026-10-31")
    dates = [item["expense_date"] for item in month.json()["items"]]
    assert dates == ["2026-10-25", "2026-10-15", "2026-10-05"]


# ---------------------------------------------------------------------------
# 6. Evitar duplicaciones (idempotencia y anulaciones)
# ---------------------------------------------------------------------------


def test_expense_idempotency_and_void_exclusion(client: TestClient, admin_user) -> None:
    _login(client)
    shared = _create_category(client, "Duplicados", "shared_farm")
    day = _today() - timedelta(days=6)

    payload = _expense_payload(
        day,
        shared["id"],
        "Pago doble por error de red",
        "90",
        idempotency_key="gasto-reintento-1",
    )
    first = client.post("/api/v1/expenses", json=payload)
    assert first.status_code == 201, first.text

    retry = client.post("/api/v1/expenses", json=payload)
    assert retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]

    listing = client.get(f"/api/v1/expenses?from_date={day.isoformat()}")
    assert listing.json()["total"] == 1

    # Anular excluye del total sin borrar el registro.
    voided = client.post(
        f"/api/v1/expenses/{first.json()['id']}/void",
        json={"reason": "Registrado dos veces"},
    )
    assert voided.status_code == 200

    after = client.get(f"/api/v1/expenses?from_date={day.isoformat()}&status=posted")
    assert after.json()["total"] == 0
    history_all = client.get(f"/api/v1/expenses?from_date={day.isoformat()}")
    assert history_all.json()["total"] == 1  # historial conserva el anulado

    # No se puede anular dos veces.
    again = client.post(f"/api/v1/expenses/{first.json()['id']}/void", json={"reason": "Otra vez"})
    assert again.status_code == 409


# ---------------------------------------------------------------------------
# 4 y 5. Costo acumulado por cerdo y costo total del grupo
# ---------------------------------------------------------------------------


def test_animal_and_group_costs_conciliate(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)  # 10000 kg @ 12.5 HNL/kg

    direct = _create_category(client, "Medicina directa", "direct_animal")
    shared = _create_category(client, "Personal de granja", "shared_farm")
    inventory = _create_category(client, "Almacén", "inventory_related")
    overhead = _create_category(client, "Mantenimiento", "production_overhead")

    day = _today() - timedelta(days=8)
    pig_a = _create_animal(client, "C-900", day - timedelta(days=10))  # Fase I
    pig_b = _create_animal(client, "C-901", day - timedelta(days=30))  # Fase II

    # Consumo grupal: 30 entregados − 3 sobrante = 27 kg → 13.5 kg por cerdo.
    record = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day,
            product["id"],
            [{"animal_id": pig_a["id"]}, {"animal_id": pig_b["id"]}],
            delivered="30",
            leftover="3",
        ),
    )
    assert record.status_code == 201, record.text
    record_body = record.json()

    # Costo unitario congelado = PPM vigente (12.5).
    assert Decimal(str(record_body["unit_cost_per_kg_snapshot"])) == Decimal("12.5")
    costs = [Decimal(str(item["cost_snapshot"])) for item in record_body["animals"]]
    # 13.5 kg × 12.5 = 168.75 por cerdo; suma exacta 337.5.
    assert costs == [Decimal("168.75"), Decimal("168.75")]
    assert sum(costs) == Decimal("27") * Decimal("12.5")

    # Gastos: directo sobre C-900; shared se reparte 50/50; inv/overhead sin asignar.
    direct_expense = client.post(
        "/api/v1/expenses",
        json=_expense_payload(
            day, direct["id"], "Antiparasitario C-900", "50", animal_id=pig_a["id"]
        ),
    )
    assert direct_expense.status_code == 201, direct_expense.text
    shared_created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Personal de granja", "100"),
    )
    assert shared_created.status_code == 201, shared_created.text
    shared_allocs = shared_created.json()["allocations"]
    assert len(shared_allocs) == 2
    assert sum(Decimal(str(a["allocated_amount"])) for a in shared_allocs) == Decimal("100")

    for category, amount in ((inventory, "40"), (overhead, "20")):
        response = client.post(
            "/api/v1/expenses",
            json=_expense_payload(day, category["id"], f"Gasto {category['name']}", amount),
        )
        assert response.status_code == 201, response.text

    report = client.get(
        f"/api/v1/reports/animal-costs?from_date={day.isoformat()}&to_date={day.isoformat()}"
    )
    assert report.status_code == 200, report.text
    body = report.json()

    by_animal = {row["animal_code"]: row for row in body["by_animal"]}
    # Costo acumulado por cerdo = alimentación + directos + porción shared.
    # shared 100 / 2 = 50 por cerdo.
    assert Decimal(str(by_animal["C-900"]["feeding_cost_hnl"])) == Decimal("168.75")
    assert Decimal(str(by_animal["C-900"]["direct_expense_hnl"])) == Decimal("50")
    assert Decimal(str(by_animal["C-900"]["shared_expense_hnl"])) == Decimal("50")
    assert Decimal(str(by_animal["C-900"]["total_hnl"])) == Decimal("268.75")
    assert Decimal(str(by_animal["C-901"]["feeding_cost_hnl"])) == Decimal("168.75")
    assert Decimal(str(by_animal["C-901"]["direct_expense_hnl"])) == Decimal("0")
    assert Decimal(str(by_animal["C-901"]["shared_expense_hnl"])) == Decimal("50")
    assert Decimal(str(by_animal["C-901"]["total_hnl"])) == Decimal("218.75")

    # Costo por etapa: alimentación repartida por etapa del registro.
    by_stage = {
        row["stage_name"]: Decimal(str(row["feeding_cost_hnl"])) for row in body["by_stage"]
    }
    assert by_stage["Fase I"] == Decimal("168.75")
    assert by_stage["Fase II"] == Decimal("168.75")

    group = body["group"]
    # Total del grupo: alimentación + todos los gastos vigentes.
    # 337.5 + 50 + 100 + 40 + 20 = 547.5
    assert Decimal(str(group["feeding_cost_hnl"])) == Decimal("337.5")
    assert Decimal(str(group["expenses_total_hnl"])) == Decimal("210")
    assert Decimal(str(group["expenses_shared_farm_hnl"])) == Decimal("100")
    assert Decimal(str(group["total_hnl"])) == Decimal("547.5")

    # Conciliación sin doble conteo:
    # Σ por cerdo + no distribuido (inventory + overhead) = total del grupo.
    animal_total = sum(Decimal(str(row["total_hnl"])) for row in body["by_animal"])
    assert animal_total == Decimal("487.5")  # 268.75 + 218.75
    assert Decimal(str(group["animal_assigned_total_hnl"])) == Decimal("487.5")
    assert Decimal(str(group["undistributed_total_hnl"])) == Decimal("60")  # 40 + 20
    assert animal_total + Decimal(str(group["undistributed_total_hnl"])) == Decimal(
        str(group["total_hnl"])
    )
    # D-008 resuelto: shared_farm está repartido; no queda pendiente.
    assert group["shared_pending_distribution"] is False

    # Resumen de alimentación concilia con el reporte.
    summary = client.get(
        f"/api/v1/feeding/summary?from_date={day.isoformat()}&to_date={day.isoformat()}"
    ).json()
    assert Decimal(str(summary["group_total_cost_hnl"])) == Decimal("337.5")

    # Historial de costo de alimentación de un cerdo.
    feeding_costs = client.get(f"/api/v1/animals/{pig_a['id']}/feeding-costs")
    assert feeding_costs.status_code == 200
    fc = feeding_costs.json()
    assert Decimal(str(fc["total_cost_hnl"])) == Decimal("168.75")
    assert Decimal(str(fc["total_consumed_kg"])) == Decimal("13.5")
    assert len(fc["items"]) == 1
    assert Decimal(str(fc["items"][0]["unit_cost_per_kg"])) == Decimal("12.5")


# ---------------------------------------------------------------------------
# D-008: residuo de redondeo y estabilidad del reparto compartido
# ---------------------------------------------------------------------------


def test_shared_expense_residue_and_reconciliation(client: TestClient, admin_user) -> None:
    """Reparto 100/3 con residuo al primer cerdo; Σ asignaciones = total."""
    _login(client)
    shared = _create_category(client, "Servicio compartido", "shared_farm")
    day = _today() - timedelta(days=7)

    # Tres cerdo activos, orden por código determina el residuo.
    pigs = [
        _create_animal(client, "R-01", day - timedelta(days=20)),
        _create_animal(client, "R-02", day - timedelta(days=25)),
        _create_animal(client, "R-03", day - timedelta(days=30)),
    ]

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Reparto impar", "100"),
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["allocation_method"] == "equal_animals"

    allocs = {a["animal_code"]: Decimal(str(a["allocated_amount"])) for a in body["allocations"]}
    assert set(allocs) == {"R-01", "R-02", "R-03"}
    # Cálculo independiente: 100/3 = 33.3333… → 33.3333 × 3 = 99.9999; residuo 0.0001.
    base = (Decimal("100") / Decimal("3")).quantize(Decimal("0.0001"))
    residue = Decimal("100") - base * 3
    assert base == Decimal("33.3333")
    assert residue == Decimal("0.0001")
    # Residuo al primer cerdo por código (misma lógica que alimentación).
    assert allocs["R-01"] == base + residue  # 33.3334
    assert allocs["R-02"] == base
    assert allocs["R-03"] == base
    assert sum(allocs.values()) == Decimal("100")

    # Editar monto re-part sobre el mismo conjunto; la suma sigue exacta.
    updated = client.patch(
        f"/api/v1/expenses/{body['id']}",
        json={"amount": "10"},
    )
    assert updated.status_code == 200, updated.text
    new_allocs = [Decimal(str(a["allocated_amount"])) for a in updated.json()["allocations"]]
    assert sum(new_allocs) == Decimal("10")
    assert len(new_allocs) == 3
    # Residuo de 10/3: 3.3333×3=9.9999 → +0.0001 al primero.
    assert max(new_allocs) - min(new_allocs) == Decimal("0.0001")

    # Conciliación del reporte ese día.
    report = client.get(
        f"/api/v1/reports/animal-costs?from_date={day.isoformat()}&to_date={day.isoformat()}"
    ).json()
    assigned = Decimal(str(report["group"]["animal_assigned_total_hnl"]))
    undistributed = Decimal(str(report["group"]["undistributed_total_hnl"]))
    total = Decimal(str(report["group"]["total_hnl"]))
    assert assigned + undistributed == total
    assert assigned == Decimal("10")  # solo este gasto
    assert report["group"]["shared_pending_distribution"] is False

    # Anular: sale de costos de cerdo pero el registro se conserva.
    voided = client.post(
        f"/api/v1/expenses/{body['id']}/void",
        json={"reason": "Prueba de reparto"},
    )
    assert voided.status_code == 200
    report_after = client.get(
        f"/api/v1/reports/animal-costs?from_date={day.isoformat()}&to_date={day.isoformat()}"
    ).json()
    assert Decimal(str(report_after["group"]["animal_assigned_total_hnl"])) == Decimal("0")
    assert client.get(f"/api/v1/expenses/{body['id']}").json()["status"] == "voided"
    assert len(pigs) == 3


def test_shared_distribution_excluded_when_no_active_animals(
    client: TestClient, admin_user
) -> None:
    """Sin cerdo activos el gasto shared queda en el total del grupo (sin reparto)."""
    _login(client)
    shared = _create_category(client, "Sin cerdos", "shared_farm")
    day = _today() - timedelta(days=9)

    # Animal no activo: no es elegible.
    pig = _create_animal(client, "X-01", day - timedelta(days=40))
    client.patch(f"/api/v1/animals/{pig['id']}", json={"status": "sold"})

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Gasto sin elegibles", "60"),
    )
    assert created.status_code == 201, created.text
    assert created.json()["allocations"] == []

    report = client.get(
        f"/api/v1/reports/animal-costs?from_date={day.isoformat()}&to_date={day.isoformat()}"
    ).json()
    group = report["group"]
    assert Decimal(str(group["expenses_shared_farm_hnl"])) == Decimal("60")
    assert Decimal(str(group["undistributed_total_hnl"])) == Decimal("60")
    assert group["shared_pending_distribution"] is True
    assert Decimal(str(group["total_hnl"])) == Decimal("60")


def test_shared_allocation_updates_when_category_changes(client: TestClient, admin_user) -> None:
    """Cambiar de shared a inventory elimina el reparto; a shared lo crea."""
    _login(client)
    shared = _create_category(client, "Compartida", "shared_farm")
    inventory = _create_category(client, "Almacén", "inventory_related")
    day = _today() - timedelta(days=3)
    _create_animal(client, "M-01", day - timedelta(days=20))
    _create_animal(client, "M-02", day - timedelta(days=22))

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, shared["id"], "Para mover", "80"),
    )
    assert created.status_code == 201
    expense_id = created.json()["id"]
    assert len(created.json()["allocations"]) == 2

    # shared → inventory: sin reparto (evita doble conteo con inventario).
    to_inventory = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"category_id": inventory["id"]},
    )
    assert to_inventory.status_code == 200, to_inventory.text
    assert to_inventory.json()["allocation_method"] is None
    assert to_inventory.json()["allocations"] == []

    # inventory → shared: vuelve a repartirse.
    back = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"category_id": shared["id"]},
    )
    assert back.status_code == 200, back.text
    assert back.json()["allocation_method"] == "equal_animals"
    allocs = back.json()["allocations"]
    assert len(allocs) == 2
    assert sum(Decimal(str(a["allocated_amount"])) for a in allocs) == Decimal("80")


# ---------------------------------------------------------------------------
# 7. Los registros históricos no cambian cuando se actualizan precios
# ---------------------------------------------------------------------------


def test_historical_costs_unchanged_after_price_update(client: TestClient, admin_user) -> None:
    _login(client)
    product = _create_feed_product(client)  # 10000 kg @ 12.5
    day1 = _today() - timedelta(days=3)
    day2 = _today() - timedelta(days=1)
    pig = _create_animal(client, "C-950", day1 - timedelta(days=20))

    first = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day1,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered="10",
            leftover="0",
        ),
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["id"]
    assert Decimal(str(first.json()["unit_cost_per_kg_snapshot"])) == Decimal("12.5")

    # Nueva entrada de inventario con precio distinto → cambia el PPM futuro.
    with SessionLocal() as db:
        register_movement(
            db,
            movement_date=day2,
            item_type="feed_product",
            feed_product_id=UUID(product["id"]),
            quantity_kg=Decimal("100"),
            unit_cost_per_kg=Decimal("30"),
            movement_type="adjustment_in",
            notes="Entrada a precio distinto (prueba)",
            idempotency_key=f"price-change-{product['id']}",
            user_id=_first_user_id(),
        )
        db.commit()

    second = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day2,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered="10",
            leftover="0",
        ),
    )
    assert second.status_code == 201, second.text
    second_unit = Decimal(str(second.json()["unit_cost_per_kg_snapshot"]))
    # PPM nuevo ≠ 12.5: el registro nuevo usa el costo vigente.
    assert second_unit != Decimal("12.5")

    # El registro histórico conserva su costo congelado.
    historical = client.get(f"/api/v1/feeding-records/{first_id}").json()
    assert Decimal(str(historical["unit_cost_per_kg_snapshot"])) == Decimal("12.5")
    assert Decimal(str(historical["animals"][0]["cost_snapshot"])) == Decimal("125")

    # Los totales usan los snapshots; nada se recalcula con precios actuales.
    summary = client.get(f"/api/v1/feeding/summary?from_date={day1.isoformat()}").json()
    expected_total = Decimal("125") + (Decimal("10") * second_unit)
    assert Decimal(str(summary["group_total_cost_hnl"])) == expected_total.quantize(
        Decimal("0.0001")
    )


# ---------------------------------------------------------------------------
# Inventario: descuento del consumo y reversa al anular
# ---------------------------------------------------------------------------


def test_feed_consumption_discounts_stock_and_void_reverses(client: TestClient, admin_user) -> None:
    _login(client)
    product = _create_feed_product(client)
    day = _today() - timedelta(days=2)
    pig = _create_animal(client, "C-960", day - timedelta(days=15))

    def stock() -> Decimal:
        with SessionLocal() as db:
            value, _ = get_current_stock_and_cost(db, feed_product_id=UUID(product["id"]))
        return value

    initial = stock()
    assert initial == Decimal("10000")

    record = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered="25",
            leftover="5",
        ),
    )
    assert record.status_code == 201, record.text
    assert stock() == Decimal("9980")  # 10000 − 20 consumidos

    # Consumo sin stock suficiente rechazado (sin negativo silencioso).
    empty_product = client.post(
        "/api/v1/production/feed-products", json={"name": "Concentrado sin stock"}
    ).json()
    without_stock = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day,
            empty_product["id"],
            [{"animal_id": pig["id"]}],
            delivered="5",
            leftover="0",
        ),
    )
    assert without_stock.status_code == 422
    assert without_stock.json()["error"]["code"] == "insufficient_feed_stock"

    # Anular devuelve el concentrado al inventario (reversa auditable).
    voided = client.post(
        f"/api/v1/feeding-records/{record.json()['id']}/void",
        json={"reason": "Registro de prueba"},
    )
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "voided"
    assert stock() == initial

    # Corrección: revierte el original y contabiliza el reemplazo una sola vez.
    original = client.post(
        "/api/v1/feeding-records",
        json=_record_payload(
            day,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered="10",
            leftover="0",
            idempotency_key="correccion-base",
        ),
    )
    assert original.status_code == 201, original.text
    assert stock() == Decimal("9990")

    corrected = client.post(
        f"/api/v1/feeding-records/{original.json()['id']}/correct",
        json={
            "reason": "Cantidad mal pesada",
            "record": _record_payload(
                day,
                product["id"],
                [{"animal_id": pig["id"]}],
                delivered="8",
                leftover="0",
                idempotency_key="correccion-nueva",
            ),
        },
    )
    assert corrected.status_code == 201, corrected.text
    assert corrected.json()["corrects_record_id"] == original.json()["id"]
    # Solo el consumo del reemplazo queda descontado (8 kg).
    assert stock() == Decimal("9992")

    # Los totales solo consideran el registro vigente (sin doble conteo).
    summary = client.get(f"/api/v1/feeding/summary?from_date={day.isoformat()}").json()
    assert Decimal(str(summary["group_total_kg"])) == Decimal("8")
    # 8 kg × 12.5 = 100
    assert Decimal(str(summary["group_total_cost_hnl"])) == Decimal("100")


# ---------------------------------------------------------------------------
# Categorías: reglas de configuración
# ---------------------------------------------------------------------------


def test_category_behavior_frozen_when_in_use(client: TestClient, admin_user) -> None:
    _login(client)
    category = _create_category(client, "Energía", "shared_farm")
    day = _today() - timedelta(days=1)

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, category["id"], "Recibo", "50"),
    )
    assert created.status_code == 201

    # Cambiar el comportamiento reescribiría el sentido histórico del gasto.
    change = client.patch(
        f"/api/v1/expense-categories/{category['id']}",
        json={"cost_behavior": "direct_animal"},
    )
    assert change.status_code == 409
    assert change.json()["error"]["code"] == "expense_category_in_use"

    # Renombrar y desactivar sí está permitido.
    rename = client.patch(
        f"/api/v1/expense-categories/{category['id']}",
        json={"name": "Energía eléctrica", "is_active": False},
    )
    assert rename.status_code == 200
    assert rename.json()["name"] == "Energía eléctrica"
    assert rename.json()["is_active"] is False

    # No se crean gastos sobre categorías inactivas.
    inactive = client.post(
        "/api/v1/expenses",
        json=_expense_payload(day, category["id"], "Otro", "10"),
    )
    assert inactive.status_code == 422
    assert inactive.json()["error"]["code"] == "expense_category_inactive"
