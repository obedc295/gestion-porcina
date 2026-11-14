from fastapi.testclient import TestClient

from app.main import app
from app.models import User

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200


def _payload(code: str, **overrides):
    data = {
        "code": code,
        "name": f"Cerdo {code}",
        "sex": "Macho",
        "birth_date": "2026-01-10",
        "birth_date_is_estimated": False,
        "origin": "Granja",
        "production_purpose": "fattening",
        "status": "active",
        "entry_date": "2026-01-20",
        "notes": "Nota de prueba",
    }
    data.update(overrides)
    return data


def _create(client: TestClient, code: str, **overrides):
    return client.post("/api/v1/animals", json=_payload(code, **overrides))


def test_animal_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/animals").status_code == 401
    assert client.post("/api/v1/animals", json=_payload("C-001")).status_code == 401


def test_create_several_animals_and_list_them(client: TestClient, admin_user: User) -> None:
    _login(client)

    for code in ["C-001", "C-002", "C-003"]:
        response = _create(client, code)
        assert response.status_code == 201
        body = response.json()
        assert body["code"] == code
        assert body["status"] == "active"
        assert body["production_purpose"] == "fattening"
        assert body["age_days"] is not None

    list_response = client.get("/api/v1/animals")

    assert list_response.status_code == 200
    body = list_response.json()
    assert body["total"] == 3
    assert [animal["code"] for animal in body["items"]] == ["C-001", "C-002", "C-003"]


def test_duplicate_identifier_is_rejected(client: TestClient, admin_user: User) -> None:
    _login(client)
    assert _create(client, "C-100").status_code == 201

    duplicate = _create(client, "C-100")
    case_variant = _create(client, "c-100")

    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "animal_code_taken"
    assert case_variant.status_code == 409
    assert case_variant.json()["error"]["code"] == "animal_code_taken"


def test_update_animal_and_keep_changes(client: TestClient, admin_user: User) -> None:
    _login(client)
    created = _create(client, "C-200").json()

    response = client.patch(
        f"/api/v1/animals/{created['id']}",
        json={
            "name": "Cerdo actualizado",
            "production_purpose": "breeding_male",
            "status": "transferred",
            "origin": "Otra granja",
            "notes": "Actualizado",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Cerdo actualizado"
    assert body["production_purpose"] == "breeding_male"
    assert body["status"] == "transferred"
    assert body["origin"] == "Otra granja"

    detail = client.get(f"/api/v1/animals/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Cerdo actualizado"


def test_get_animal_detail_with_estimated_age(client: TestClient, admin_user: User) -> None:
    _login(client)
    created = _create(
        client,
        "C-300",
        birth_date="2026-02-01",
        birth_date_is_estimated=True,
        entry_date="2026-02-10",
        notes="Nacimiento aproximado",
    ).json()

    response = client.get(f"/api/v1/animals/{created['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "C-300"
    assert body["birth_date_is_estimated"] is True
    assert body["age_days"] is not None
    assert body["age_days"] > 0
    assert body["notes"] == "Nacimiento aproximado"


def test_search_by_identifier_and_filters(client: TestClient, admin_user: User) -> None:
    _login(client)
    _create(client, "ABC-001", production_purpose="fattening")
    _create(client, "ABC-002", production_purpose="fattening", status="sold")
    _create(client, "XYZ-003", production_purpose="breeding_female")

    search = client.get("/api/v1/animals", params={"q": "ABC"})
    assert search.status_code == 200
    assert search.json()["total"] == 2

    by_status = client.get("/api/v1/animals", params={"status": "sold"})
    assert by_status.status_code == 200
    assert [item["code"] for item in by_status.json()["items"]] == ["ABC-002"]

    by_purpose = client.get("/api/v1/animals", params={"production_purpose": "breeding_female"})
    assert by_purpose.status_code == 200
    assert [item["code"] for item in by_purpose.json()["items"]] == ["XYZ-003"]

    combined = client.get(
        "/api/v1/animals",
        params={"q": "abc", "status": "active", "production_purpose": "fattening"},
    )
    assert combined.status_code == 200
    assert [item["code"] for item in combined.json()["items"]] == ["ABC-001"]


def test_required_fields_and_date_validations(client: TestClient, admin_user: User) -> None:
    _login(client)

    missing_code = client.post(
        "/api/v1/animals",
        json={"production_purpose": "fattening"},
    )
    missing_purpose = client.post(
        "/api/v1/animals",
        json={"code": "C-400"},
    )
    blank_code = _create(client, "   ")
    estimated_without_date = _create(
        client,
        "C-401",
        birth_date=None,
        birth_date_is_estimated=True,
    )
    future_birth_date = _create(client, "C-402", birth_date="2999-01-01")
    exit_before_entry = _create(
        client,
        "C-403",
        entry_date="2026-05-10",
        exit_date="2026-05-01",
    )

    assert missing_code.status_code == 422
    assert missing_purpose.status_code == 422
    assert blank_code.status_code == 422
    assert estimated_without_date.status_code == 422
    assert estimated_without_date.json()["error"]["code"] == "validation_error"
    assert future_birth_date.status_code == 422
    assert future_birth_date.json()["error"]["code"] == "invalid_birth_date"
    assert exit_before_entry.status_code == 422
    assert exit_before_entry.json()["error"]["code"] == "invalid_exit_date"


def test_status_endpoint_records_history(client: TestClient, admin_user: User) -> None:
    _login(client)
    created = _create(client, "C-500").json()

    response = client.post(
        f"/api/v1/animals/{created['id']}/status",
        json={"status": "sold"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "sold"

    history = client.get(f"/api/v1/animals/{created['id']}/history")

    assert history.status_code == 200
    entries = history.json()
    assert len(entries) == 2
    assert entries[0]["action"] == "animal.status_changed"
    assert entries[0]["username"] == ADMIN_USERNAME
    assert entries[1]["action"] == "animal.created"
    assert entries[0]["before_data"]["status"] == "active"
    assert entries[0]["after_data"]["status"] == "sold"


def test_animal_remains_available_in_a_new_client_session(
    client: TestClient, admin_user: User
) -> None:
    _login(client)
    created = _create(client, "C-600").json()

    with TestClient(app) as other_client:
        _login(other_client)
        response = other_client.get(f"/api/v1/animals/{created['id']}")

    assert response.status_code == 200
    assert response.json()["code"] == "C-600"


def test_animal_not_found_uses_uniform_error(client: TestClient, admin_user: User) -> None:
    _login(client)

    response = client.get("/api/v1/animals/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "animal_not_found"
