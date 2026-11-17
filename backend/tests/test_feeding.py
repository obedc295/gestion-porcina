from datetime import date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"
TZ = ZoneInfo("America/Tegucigalpa")


def _today() -> date:
    from datetime import datetime

    return datetime.now(TZ).date()


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200


def _create_animal(
    client: TestClient, code: str, birth_date: date, purpose: str = "fattening"
) -> dict:
    response = client.post(
        "/api/v1/animals",
        json={
            "code": code,
            "name": f"Cerdo {code}",
            "birth_date": birth_date.isoformat(),
            "birth_date_is_estimated": False,
            "production_purpose": purpose,
            "status": "active",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _setup_program(client: TestClient) -> dict:
    """Programa con etapas genéricas y una ruta específica para hembras.

    Rangos semiabiertos [inicio, fin):
    - Fase I: días 7–27
    - Fase II: días 28–41 (genérica)
    - Reproducción joven: días 28–59 (solo hembras de reproducción)
    """
    created = client.post(
        "/api/v1/feeding-programs",
        json={
            "name": "Programa prueba",
            "effective_from": "2026-01-01",
        },
    )
    assert created.status_code == 201, created.text
    program = created.json()

    stages = [
        {
            "name": "Fase I",
            "sort_order": 1,
            "start_age_day": 7,
            "end_age_day": 28,
            "daily_ration_kg_per_animal": "0.10",
        },
        {
            "name": "Fase II",
            "sort_order": 2,
            "start_age_day": 28,
            "end_age_day": 42,
            "daily_ration_kg_per_animal": "0.50",
        },
        {
            "name": "Reproducción joven",
            "sort_order": 3,
            "start_age_day": 28,
            "end_age_day": 60,
            "daily_ration_kg_per_animal": "0.80",
            "production_purpose": "breeding_female",
        },
    ]
    for stage in stages:
        response = client.post(f"/api/v1/feeding-programs/{program['id']}/stages", json=stage)
        assert response.status_code == 201, response.text
        program = response.json()

    activated = client.post(f"/api/v1/feeding-programs/{program['id']}/activate")
    assert activated.status_code == 200, activated.text
    return activated.json()


def _create_feed_product(client: TestClient) -> dict:
    response = client.post("/api/v1/production/feed-products", json={"name": "Concentrado etapa"})
    assert response.status_code == 201, response.text
    product = response.json()
    _seed_feed_stock(product["id"])
    return product


def _seed_feed_stock(product_id: str, quantity_kg: str = "10000", unit_cost: str = "12.5") -> None:
    """Stock inicial de concentrado para que el consumo pueda descontarse.

    Usa un ajuste de inventario de prueba (datos ficticios, no reales).
    """
    import uuid as uuid_lib

    from sqlalchemy import select

    from app.core.database import SessionLocal
    from app.models.user import User
    from app.services.inventory import register_movement

    with SessionLocal() as db:
        user = db.scalar(select(User).order_by(User.created_at).limit(1))
        assert user is not None, "Se requiere un usuario para sembrar stock de prueba"
        register_movement(
            db,
            movement_date=date(2000, 1, 1),
            item_type="feed_product",
            feed_product_id=uuid_lib.UUID(product_id),
            quantity_kg=Decimal(quantity_kg),
            unit_cost_per_kg=Decimal(unit_cost),
            movement_type="adjustment_in",
            notes="Stock inicial de prueba",
            idempotency_key=f"seed-feed-stock:{product_id}",
            user_id=user.id,
        )
        db.commit()


def _record_payload(
    feeding_date: date,
    product_id: str,
    animals: list[dict],
    mode: str = "group",
    delivered: str | None = None,
    leftover: str | None = None,
    **overrides,
) -> dict:
    payload = {
        "feeding_date": feeding_date.isoformat(),
        "feed_product_id": product_id,
        "record_mode": mode,
        "animals": animals,
        "idempotency_key": None,
        **overrides,
    }
    if mode == "group":
        payload["quantity_delivered_kg"] = delivered
        payload["leftover_kg"] = leftover
    return payload


def test_feeding_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/feeding-programs").status_code == 401
    assert client.post("/api/v1/feeding-programs", json={}).status_code == 401
    assert client.get("/api/v1/feeding-records").status_code == 401
    assert client.post("/api/v1/feeding-records", json={}).status_code == 401
    assert client.get("/api/v1/feeding/summary").status_code == 401
    assert client.get("/api/v1/feeding/suggestions?date=2026-01-01").status_code == 401


def test_stage_configuration_boundaries_and_overlaps(client: TestClient, admin_user) -> None:
    _login(client)
    program = _setup_program(client)

    names = [stage["name"] for stage in program["stages"]]
    assert names == ["Fase I", "Fase II", "Reproducción joven"]

    # Solapamiento ambiguo rechazado (misma aplicabilidad).
    response = client.post(
        f"/api/v1/feeding-programs/{program['id']}/stages",
        json={
            "name": "Solape",
            "sort_order": 4,
            "start_age_day": 27,
            "end_age_day": 35,
            "daily_ration_kg_per_animal": "1",
        },
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "stage_overlap"

    # Rango no semiabierto rechazado.
    response = client.post(
        f"/api/v1/feeding-programs/{program['id']}/stages",
        json={
            "name": "Inválida",
            "sort_order": 5,
            "start_age_day": 40,
            "end_age_day": 40,
            "daily_ration_kg_per_animal": "1",
        },
    )
    assert response.status_code == 422, response.text

    # Etapa específica que comparte límites con la genérica: permitida.
    response = client.post(
        f"/api/v1/feeding-programs/{program['id']}/stages",
        json={
            "name": "Engorde",
            "sort_order": 4,
            "start_age_day": 42,
            "end_age_day": 70,
            "daily_ration_kg_per_animal": "2.70",
            "production_purpose": "fattening",
        },
    )
    assert response.status_code == 201, response.text


def test_stage_resolution_at_boundaries_and_by_purpose(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    day = _today() - timedelta(days=1)
    # Edad 27 el día anterior al límite; edad 28 en el límite.
    pig_27 = _create_animal(client, "LIM-27", day - timedelta(days=27))
    pig_28 = _create_animal(client, "LIM-28", day - timedelta(days=28))
    # Misma edad pero distinta finalidad: la ruta se bifurca.
    pig_hembra = _create_animal(
        client, "HEM-30", day - timedelta(days=30), purpose="breeding_female"
    )
    pig_engorde = _create_animal(client, "ENG-30", day - timedelta(days=30))

    payload = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig_27["id"]}, {"animal_id": pig_28["id"]}],
        mode="individual",
    )
    # Modo individual requiere cantidades por animal.
    payload["animals"] = [
        {"animal_id": pig_27["id"], "delivered_kg": "1", "leftover_kg": "0"},
        {"animal_id": pig_28["id"], "delivered_kg": "1", "leftover_kg": "0"},
        {"animal_id": pig_hembra["id"], "delivered_kg": "1", "leftover_kg": "0"},
        {"animal_id": pig_engorde["id"], "delivered_kg": "1", "leftover_kg": "0"},
    ]
    response = client.post("/api/v1/feeding-records", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()

    stages = {item["animal_code"]: item["stage_name"] for item in body["animals"]}
    assert stages["LIM-27"] == "Fase I"  # [7, 28): el día 27 aún pertenece a Fase I
    assert stages["LIM-28"] == "Fase II"  # [28, 42): el día 28 inicia Fase II
    assert stages["HEM-30"] == "Reproducción joven"  # específica para la finalidad
    assert stages["ENG-30"] == "Fase II"  # genérica para engorde


def test_register_feeding_for_one_day(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    day = _today() - timedelta(days=2)
    pig_a = _create_animal(client, "C-100", day - timedelta(days=10))
    pig_b = _create_animal(client, "C-101", day - timedelta(days=30))

    payload = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig_a["id"]}, {"animal_id": pig_b["id"]}],
        delivered="30",
        leftover="3",
    )
    response = client.post("/api/v1/feeding-records", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()

    assert Decimal(str(body["quantity_delivered_kg"])) == Decimal("30")
    assert Decimal(str(body["leftover_kg"])) == Decimal("3")
    assert Decimal(str(body["quantity_consumed_kg"])) == Decimal("27")
    assert body["status"] == "posted"
    assert body["feed_product_name"] == "Concentrado etapa"

    # Reparto igualitario con residuo exacto: la suma debe coincidir.
    shares = [Decimal(str(item["consumed_share_kg"])) for item in body["animals"]]
    assert sum(shares) == Decimal("27")
    assert all(share == Decimal("13.5") for share in shares)
    # Etapa registrada por animal (snapshot).
    assert all(item["stage_name"] for item in body["animals"])

    # Consumo real: entregado - sobrante (docs/06 §5).
    for item in body["animals"]:
        delivered = Decimal(str(item["delivered_share_kg"]))
        leftover = Decimal(str(item["leftover_share_kg"]))
        consumed = Decimal(str(item["consumed_share_kg"]))
        assert consumed == delivered - leftover


def test_register_feeding_for_several_days(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    base = _today() - timedelta(days=5)
    pig = _create_animal(client, "C-200", base - timedelta(days=15))

    expected_total = Decimal("0")
    for offset, delivered in enumerate(["10", "12", "8"], start=0):
        day = base + timedelta(days=offset)
        leftover = "1" if offset == 1 else "0"
        payload = _record_payload(
            day,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered=delivered,
            leftover=leftover,
        )
        response = client.post("/api/v1/feeding-records", json=payload)
        assert response.status_code == 201, response.text
        expected_total += Decimal(delivered) - Decimal(leftover)

    history = client.get(f"/api/v1/feeding-records?animal_id={pig['id']}")
    assert history.status_code == 200
    body = history.json()
    assert body["total"] == 3

    to_date = (base + timedelta(days=2)).isoformat()
    summary = client.get(f"/api/v1/feeding/summary?from_date={base.isoformat()}&to_date={to_date}")
    assert summary.status_code == 200
    summary_body = summary.json()
    assert Decimal(str(summary_body["group_total_kg"])) == expected_total
    assert len(summary_body["by_animal"]) == 1
    assert Decimal(str(summary_body["by_animal"][0]["consumed_kg"])) == expected_total


def test_animal_feeding_history(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    day = _today() - timedelta(days=3)
    pig_a = _create_animal(client, "C-300", day - timedelta(days=20))
    pig_b = _create_animal(client, "C-301", day - timedelta(days=20))

    for pig in (pig_a, pig_b):
        payload = _record_payload(
            day,
            product["id"],
            [{"animal_id": pig["id"]}],
            delivered="5",
            leftover="0",
        )
        assert client.post("/api/v1/feeding-records", json=payload).status_code == 201

    history = client.get(f"/api/v1/feeding-records?animal_id={pig_a['id']}")
    assert history.status_code == 200
    body = history.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert [alloc["animal_code"] for alloc in item["animals"]] == ["C-300"]
    assert Decimal(str(item["quantity_consumed_kg"])) == Decimal("5")


def test_accumulated_by_stage(client: TestClient, admin_user) -> None:
    _login(client)
    program = _setup_program(client)
    product = _create_feed_product(client)
    stage_by_name = {stage["name"]: stage["id"] for stage in program["stages"]}

    day = _today() - timedelta(days=4)
    pig_fase1 = _create_animal(client, "C-400", day - timedelta(days=10))  # Fase I
    pig_fase2 = _create_animal(client, "C-401", day - timedelta(days=30))  # Fase II

    payload = _record_payload(
        day,
        product["id"],
        [
            {"animal_id": pig_fase1["id"], "delivered_kg": "4", "leftover_kg": "1"},
            {"animal_id": pig_fase2["id"], "delivered_kg": "10", "leftover_kg": "2"},
        ],
        mode="individual",
    )
    assert client.post("/api/v1/feeding-records", json=payload).status_code == 201

    summary = client.get(f"/api/v1/feeding/summary?from_date={day.isoformat()}")
    assert summary.status_code == 200
    body = summary.json()

    by_stage = {item["stage_name"]: Decimal(str(item["consumed_kg"])) for item in body["by_stage"]}
    assert by_stage["Fase I"] == Decimal("3")
    assert by_stage["Fase II"] == Decimal("8")

    # El total del grupo cuadra con la suma por etapa y por animal.
    assert Decimal(str(body["group_total_kg"])) == Decimal("11")
    assert sum(by_stage.values()) == Decimal("11")
    assert sum(Decimal(str(item["consumed_kg"])) for item in body["by_animal"]) == Decimal("11")

    # Filtro por etapa.
    filtered = client.get(f"/api/v1/feeding/summary?stage_id={stage_by_name['Fase I']}")
    assert Decimal(str(filtered.json()["group_total_kg"])) == Decimal("3")


def test_group_accumulated_for_several_animals(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    base = _today() - timedelta(days=6)
    pigs = [_create_animal(client, f"C-50{i}", base - timedelta(days=12)) for i in range(3)]

    # Dos días gruales: 12 kg (3 animales → 4 kg c/u) y 9 kg (→ 3 kg c/u).
    for offset, delivered in enumerate(["12", "9"]):
        day = base + timedelta(days=offset)
        payload = _record_payload(
            day,
            product["id"],
            [{"animal_id": pig["id"]} for pig in pigs],
            delivered=delivered,
            leftover="0",
        )
        assert client.post("/api/v1/feeding-records", json=payload).status_code == 201

    to_date = (base + timedelta(days=1)).isoformat()
    summary = client.get(f"/api/v1/feeding/summary?from_date={base.isoformat()}&to_date={to_date}")
    body = summary.json()

    assert Decimal(str(body["group_total_kg"])) == Decimal("21")
    assert len(body["by_animal"]) == 3
    for item in body["by_animal"]:
        # 4 kg el primer día + 3 kg el segundo.
        assert Decimal(str(item["consumed_kg"])) == Decimal("7")


def test_duplicate_and_inconsistent_records_are_rejected(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    day = _today() - timedelta(days=2)
    pig = _create_animal(client, "C-600", day - timedelta(days=15))
    key = "clave-idempotencia-1"
    payload = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig["id"]}],
        delivered="10",
        leftover="1",
        idempotency_key=key,
    )

    first = client.post("/api/v1/feeding-records", json=payload)
    assert first.status_code == 201, first.text

    # Reintento con la misma clave: no duplica el registro.
    retry = client.post("/api/v1/feeding-records", json=payload)
    assert retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]

    listing = client.get(f"/api/v1/feeding-records?animal_id={pig['id']}")
    assert listing.json()["total"] == 1

    # Sobrante mayor que entregado.
    invalid = _record_payload(
        day, product["id"], [{"animal_id": pig["id"]}], delivered="5", leftover="6"
    )
    response = client.post("/api/v1/feeding-records", json=invalid)
    assert response.status_code == 422

    # Sobrante cero debe indicarse explícitamente (no se asume).
    missing_leftover = _record_payload(
        day, product["id"], [{"animal_id": pig["id"]}], delivered="5"
    )
    missing_leftover.pop("leftover_kg")
    response = client.post("/api/v1/feeding-records", json=missing_leftover)
    assert response.status_code == 422

    # Fecha futura.
    future = _record_payload(
        _today() + timedelta(days=1),
        product["id"],
        [{"animal_id": pig["id"]}],
        delivered="5",
        leftover="0",
    )
    response = client.post("/api/v1/feeding-records", json=future)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "feeding_date_future"

    # Cantidades negativas.
    negative = _record_payload(
        day, product["id"], [{"animal_id": pig["id"]}], delivered="-1", leftover="0"
    )
    response = client.post("/api/v1/feeding-records", json=negative)
    assert response.status_code == 422

    # Animal duplicado en el mismo registro.
    duplicated = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig["id"]}, {"animal_id": pig["id"]}],
        delivered="10",
        leftover="0",
    )
    response = client.post("/api/v1/feeding-records", json=duplicated)
    assert response.status_code == 422

    # Animal inactivo.
    sold = _create_animal(client, "C-601", day - timedelta(days=15))
    client.post(f"/api/v1/animals/{sold['id']}/status", json={"status": "sold"})
    inactive = _record_payload(
        day, product["id"], [{"animal_id": sold["id"]}], delivered="5", leftover="0"
    )
    response = client.post("/api/v1/feeding-records", json=inactive)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "animal_not_active"


def test_correction_updates_totals_with_traceability(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)
    product = _create_feed_product(client)

    day = _today() - timedelta(days=3)
    pig = _create_animal(client, "C-700", day - timedelta(days=15))

    original_payload = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig["id"]}],
        delivered="10",
        leftover="0",
        idempotency_key="registro-original",
    )
    original = client.post("/api/v1/feeding-records", json=original_payload)
    assert original.status_code == 201, original.text
    original_id = original.json()["id"]

    summary_before = client.get(f"/api/v1/feeding/summary?from_date={day.isoformat()}")
    assert Decimal(str(summary_before.json()["group_total_kg"])) == Decimal("10")

    corrected_payload = _record_payload(
        day,
        product["id"],
        [{"animal_id": pig["id"]}],
        delivered="8",
        leftover="2",
        idempotency_key="registro-corregido",
    )
    response = client.post(
        f"/api/v1/feeding-records/{original_id}/correct",
        json={"reason": "Se pesó mal el sobrante", "record": corrected_payload},
    )
    assert response.status_code == 201, response.text
    replacement = response.json()

    # El registro nuevo apunta al original y el original queda anulado.
    assert replacement["corrects_record_id"] == original_id
    assert Decimal(str(replacement["quantity_consumed_kg"])) == Decimal("6")

    original_after = client.get(f"/api/v1/feeding-records/{original_id}").json()
    assert original_after["status"] == "voided"
    assert "Corrección" in original_after["void_reason"]
    assert original_after["void_reason"].endswith("Se pesó mal el sobrante")

    # Los totales reflejan solo el registro vigente.
    summary_after = client.get(f"/api/v1/feeding/summary?from_date={day.isoformat()}")
    assert Decimal(str(summary_after.json()["group_total_kg"])) == Decimal("6")

    # Anulación simple también actualiza totales.
    voided = client.post(
        f"/api/v1/feeding-records/{replacement['id']}/void",
        json={"reason": "Registro duplicado en campo"},
    )
    assert voided.status_code == 200
    assert voided.json()["status"] == "voided"

    summary_final = client.get(f"/api/v1/feeding/summary?from_date={day.isoformat()}")
    assert Decimal(str(summary_final.json()["group_total_kg"])) == Decimal("0")

    # No se puede anular dos veces.
    again = client.post(
        f"/api/v1/feeding-records/{replacement['id']}/void",
        json={"reason": "Otra vez"},
    )
    assert again.status_code == 409

    # El historial conserva ambos registros (trazabilidad, sin borrado físico).
    history = client.get(f"/api/v1/feeding-records?animal_id={pig['id']}")
    assert history.json()["total"] == 2


def test_suggestions_show_planned_stage_and_ration(client: TestClient, admin_user) -> None:
    _login(client)
    _setup_program(client)

    day = _today()
    _create_animal(client, "C-800", day - timedelta(days=10))

    response = client.get(f"/api/v1/feeding/suggestions?date={day.isoformat()}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["animals"]) == 1
    item = body["animals"][0]
    assert item["stage_name"] == "Fase I"
    assert Decimal(str(item["planned_ration_kg_per_animal"])) == Decimal("0.10")
    assert item["stage_source"] == "age"

    # Sin fecha de nacimiento no se calcula etapa.
    no_birth = client.post(
        "/api/v1/animals",
        json={
            "code": "C-801",
            "production_purpose": "fattening",
            "status": "active",
        },
    ).json()
    response = client.get(f"/api/v1/feeding/suggestions?date={day.isoformat()}")
    by_code = {item["animal_code"]: item for item in response.json()["animals"]}
    assert by_code["C-801"]["stage_id"] is None
    assert by_code["C-801"]["age_days"] is None
    assert no_birth["birth_date"] is None


def test_stage_proposal_d001_no_overlaps_and_no_gaps(client: TestClient, admin_user) -> None:
    """Propuesta D-001: rangos semiabiertos más cercanos a la tabla de docs/06 §3."""
    _login(client)
    created = client.post(
        "/api/v1/feeding-programs",
        json={"name": "Programa D-001", "effective_from": "2026-01-01"},
    )
    assert created.status_code == 201, created.text
    program = created.json()

    proposal = [
        ("Fase I", 7, 28, "0.10"),
        ("Fase II", 28, 42, "0.50"),
        ("Inicio", 42, 66, "1.00"),
        ("Crecimiento I", 66, 91, "1.70"),
        ("Crecimiento II", 91, 111, "2.20"),
        ("Engorde", 111, 126, "2.70"),
        ("Acabado", 126, 148, "3.00"),
    ]
    for order, (name, start, end, ration) in enumerate(proposal, start=1):
        response = client.post(
            f"/api/v1/feeding-programs/{program['id']}/stages",
            json={
                "name": name,
                "sort_order": order,
                "start_age_day": start,
                "end_age_day": end,
                "daily_ration_kg_per_animal": ration,
            },
        )
        assert response.status_code == 201, response.text
        program = response.json()

    activated = client.post(f"/api/v1/feeding-programs/{program['id']}/activate")
    assert activated.status_code == 200, activated.text
    stages = activated.json()["stages"]

    # Continuidad exacta: sin solapes ni huecos entre los días 7 y 147.
    assert stages[0]["start_age_day"] == 7
    for previous, current in zip(stages, stages[1:], strict=False):
        assert previous["end_age_day"] == current["start_age_day"]
    assert stages[-1]["end_age_day"] == 148

    durations = {stage["name"]: stage["end_age_day"] - stage["start_age_day"] for stage in stages}
    assert durations == {
        "Fase I": 21,
        "Fase II": 14,
        "Inicio": 24,
        "Crecimiento I": 25,
        "Crecimiento II": 20,
        "Engorde": 15,
        "Acabado": 22,
    }

    # Límites críticos de la tabla: 65/66 y el último día 147 (fin exclusivo 148).
    day = _today()
    _create_animal(client, "P65", day - timedelta(days=65))
    _create_animal(client, "P66", day - timedelta(days=66))
    _create_animal(client, "P147", day - timedelta(days=147))
    _create_animal(client, "P148", day - timedelta(days=148))
    response = client.get(f"/api/v1/feeding/suggestions?date={day.isoformat()}")
    assert response.status_code == 200, response.text
    by_code = {item["animal_code"]: item for item in response.json()["animals"]}
    assert by_code["P65"]["stage_name"] == "Inicio"
    assert by_code["P66"]["stage_name"] == "Crecimiento I"
    assert by_code["P147"]["stage_name"] == "Acabado"
    assert by_code["P148"]["stage_id"] is None
