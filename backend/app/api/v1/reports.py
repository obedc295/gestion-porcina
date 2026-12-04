from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.expense import (
    AnimalCostsReportResponse,
    AnimalFeedingCostsResponse,
)
from app.schemas.report import (
    ComparisonReportResponse,
    ConsumptionByAnimalReportResponse,
    ConsumptionByStageReportResponse,
    CostByStageReportResponse,
    DailyConsumptionReportResponse,
    ExpensesByCategoryReportResponse,
    FeedingCostByAnimalReportResponse,
    GroupConsumptionReportResponse,
    HistoryReportResponse,
    IngredientCostsReportResponse,
    ProductionCostPerBagReportResponse,
)
from app.services import reports as reports_service

router = APIRouter(prefix="/api/v1", tags=["reports"])


def _csv_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _csv_response(filename: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_csv_value(value) for value in row])
    # BOM para que Excel reconzca UTF-8.
    content = "\ufeff" + buffer.getvalue()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- Consumo -----------------------------------------------------------------


@router.get("/reports/consumption/daily", response_model=DailyConsumptionReportResponse)
def consumption_daily_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.consumption_daily_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "consumo-diario.csv",
            [
                "fecha",
                "entregado_kg",
                "sobrante_kg",
                "consumido_kg",
                "costo_hnl",
                "asignaciones_sin_costo",
            ],
            [
                [
                    item["feeding_date"],
                    item["delivered_kg"],
                    item["leftover_kg"],
                    item["consumed_kg"],
                    item["cost_hnl"],
                    item["missing_cost_allocations"],
                ]
                for item in data["items"]
            ],
        )
    return data


@router.get("/reports/consumption/by-animal", response_model=ConsumptionByAnimalReportResponse)
def consumption_by_animal_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.consumption_by_animal_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "consumo-por-cerdo.csv",
            [
                "cerdo",
                "entregado_kg",
                "consumido_kg",
                "costo_hnl",
                "dias_alimentado",
                "asignaciones_sin_costo",
            ],
            [
                [
                    item["animal_code"],
                    item["delivered_kg"],
                    item["consumed_kg"],
                    item["cost_hnl"],
                    item["feeding_days"],
                    item["missing_cost_allocations"],
                ]
                for item in data["items"]
            ],
        )
    return data


@router.get("/reports/consumption/by-stage", response_model=ConsumptionByStageReportResponse)
def consumption_by_stage_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.consumption_by_stage_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "consumo-por-etapa.csv",
            ["etapa", "animales", "consumido_kg", "costo_hnl"],
            [
                [
                    item["stage_name"] or "Sin etapa asignada",
                    item["animal_count"],
                    item["consumed_kg"],
                    item["cost_hnl"],
                ]
                for item in data["items"]
            ],
        )
    return data


@router.get("/reports/consumption/group", response_model=GroupConsumptionReportResponse)
def group_consumption_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
):
    return reports_service.group_consumption_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )


# --- Fabricación --------------------------------------------------------------


@router.get("/reports/production/cost-per-bag", response_model=ProductionCostPerBagReportResponse)
def production_cost_per_bag_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.production_cost_per_bag_report(db, from_date=from_date, to_date=to_date)
    if format == "csv":
        return _csv_response(
            "costo-fabricacion-por-saco.csv",
            [
                "lote",
                "fecha_fabricacion",
                "producto",
                "cantidad_real_kg",
                "sacos_100lb",
                "costo_ingredientes_hnl",
                "overhead_hnl",
                "costo_total_hnl",
                "costo_por_kg_hnl",
                "costo_por_saco_100lb_hnl",
            ],
            [
                [
                    item["batch_code"],
                    item["produced_at"],
                    item["feed_product_name"],
                    item["actual_quantity_kg"],
                    item["bag_count"],
                    item["ingredient_cost_hnl"],
                    item["overhead_hnl"],
                    item["total_cost_hnl"],
                    item["cost_per_kg"],
                    item["cost_per_100lb_bag"],
                ]
                for item in data["items"]
            ],
        )
    return data


@router.get("/reports/production/ingredient-costs", response_model=IngredientCostsReportResponse)
def ingredient_costs_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.ingredient_costs_report(db, from_date=from_date, to_date=to_date)
    if format == "csv":
        return _csv_response(
            "costo-de-ingredientes.csv",
            ["ingrediente", "cantidad_kg", "costo_hnl", "costo_promedio_hnl_por_kg"],
            [
                [
                    item["ingredient_name"],
                    item["quantity_kg"],
                    item["cost_hnl"],
                    item["avg_unit_cost_hnl_per_kg"],
                ]
                for item in data["items"]
            ],
        )
    return data


# --- Costo de alimentación ----------------------------------------------------


@router.get("/reports/feeding/cost-by-animal", response_model=FeedingCostByAnimalReportResponse)
def feeding_cost_by_animal_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.feeding_cost_by_animal_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "costo-alimentacion-por-cerdo.csv",
            ["cerdo", "consumido_kg", "costo_hnl", "asignaciones_sin_costo"],
            [
                [
                    item["animal_code"],
                    item["consumed_kg"],
                    item["cost_hnl"],
                    item["missing_cost_allocations"],
                ]
                for item in data["items"]
            ],
        )
    return data


@router.get("/reports/feeding/cost-by-stage", response_model=CostByStageReportResponse)
def cost_by_stage_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.cost_by_stage_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "costo-por-etapa.csv",
            ["etapa", "animales", "consumido_kg", "costo_hnl"],
            [
                [
                    item["stage_name"] or "Sin etapa asignada",
                    item["animal_count"],
                    item["consumed_kg"],
                    item["cost_hnl"],
                ]
                for item in data["items"]
            ],
        )
    return data


# --- Costo acumulado por cerdo (reporte existente) ----------------------------


@router.get("/reports/animal-costs", response_model=AnimalCostsReportResponse)
def animal_costs_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.animal_costs_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        return _csv_response(
            "costo-acumulado-por-cerdo.csv",
            ["cerdo", "alimentacion_hnl", "gastos_directos_hnl", "compartidos_hnl", "total_hnl"],
            [
                [
                    item["animal_code"],
                    item["feeding_cost_hnl"],
                    item["direct_expense_hnl"],
                    item["shared_expense_hnl"],
                    item["total_hnl"],
                ]
                for item in data["by_animal"]
            ],
        )
    return data


@router.get("/animals/{animal_id}/feeding-costs", response_model=AnimalFeedingCostsResponse)
def animal_feeding_costs(
    animal_id: uuid.UUID,
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
):
    return reports_service.animal_feeding_costs(db, animal_id, from_date=from_date, to_date=to_date)


# --- Gastos por categoría ------------------------------------------------------


@router.get("/reports/expenses/by-category", response_model=ExpensesByCategoryReportResponse)
def expenses_by_category_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    category_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.expenses_by_category_report(
        db, from_date=from_date, to_date=to_date, category_id=category_id
    )
    if format == "csv":
        return _csv_response(
            "gastos-por-categoria.csv",
            ["categoria", "comportamiento", "cantidad_gastos", "total_hnl"],
            [
                [
                    item["category_name"],
                    item["cost_behavior"],
                    item["expense_count"],
                    item["total_hnl"],
                ]
                for item in data["items"]
            ],
        )
    return data


# --- Comparaciones -------------------------------------------------------------


@router.get("/reports/comparison", response_model=ComparisonReportResponse)
def comparison_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    format: Literal["json", "csv"] = "json",
):
    data = reports_service.comparison_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    if format == "csv":
        rows = [
            [
                item["animal_code"],
                item["consumed_kg"],
                item["feeding_cost_hnl"],
                item["direct_expense_hnl"],
                item["shared_expense_hnl"],
                item["total_cost_hnl"],
                item["diff_vs_average_hnl"],
                item["percent_of_group_total"],
            ]
            for item in data["rows"]
        ]
        group = data["group"]
        rows.append(
            [
                "PROMEDIO DEL GRUPO",
                "",
                "",
                "",
                "",
                group["average_per_animal_hnl"],
                "",
                "",
            ]
        )
        rows.append(
            [
                "TOTAL DEL GRUPO",
                "",
                "",
                "",
                "",
                group["total_hnl"],
                "",
                "",
            ]
        )
        return _csv_response(
            "comparacion-cerdos-y-grupo.csv",
            [
                "cerdo",
                "consumido_kg",
                "alimentacion_hnl",
                "gastos_directos_hnl",
                "compartidos_hnl",
                "total_hnl",
                "diferencia_vs_promedio_hnl",
                "porcentaje_del_grupo",
            ],
            rows,
        )
    return data


# --- Historial -----------------------------------------------------------------


@router.get("/reports/history", response_model=HistoryReportResponse)
def history_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    entry_type: Literal["feeding", "purchase", "expense"] | None = None,
    animal_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
    format: Literal["json", "csv"] = "json",
):
    if format == "csv":
        # CSV con todas las filas del período (sin paginar).
        entries: list[dict] = []
        csv_page = 1
        while True:
            chunk = reports_service.history_report(
                db,
                from_date=from_date,
                to_date=to_date,
                entry_type=entry_type,
                animal_id=animal_id,
                category_id=category_id,
                page=csv_page,
                page_size=100,
            )
            entries.extend(chunk["items"])
            if len(entries) >= chunk["total"]:
                break
            csv_page += 1
        type_label = {
            "feeding": "Alimentación",
            "purchase": "Compra",
            "expense": "Gasto",
        }
        status_label = {"posted": "Vigente", "voided": "Anulado"}
        return _csv_response(
            "historial.csv",
            ["fecha", "tipo", "referencia", "detalle", "cantidad_kg", "monto_hnl", "estado"],
            [
                [
                    item["entry_date"],
                    type_label.get(item["entry_type"], item["entry_type"]),
                    item["reference"],
                    item["detail"],
                    item["quantity_kg"],
                    item["amount_hnl"],
                    status_label.get(item["status"], item["status"]),
                ]
                for item in entries
            ],
        )
    return reports_service.history_report(
        db,
        from_date=from_date,
        to_date=to_date,
        entry_type=entry_type,
        animal_id=animal_id,
        category_id=category_id,
        page=page,
        page_size=page_size,
    )
