from sqlalchemy import inspect

from app.core.database import engine

EXPECTED_TABLES = {
    "animal_stage_assignments",
    "animals",
    "app_settings",
    "audit_logs",
    "auth_sessions",
    "expense_allocations",
    "expense_categories",
    "expenses",
    "feed_products",
    "feeding_programs",
    "feeding_record_animals",
    "feeding_records",
    "feeding_stages",
    "ingredient_purchase_lines",
    "ingredient_purchases",
    "ingredients",
    "inventory_movements",
    "production_batch_lines",
    "production_batches",
    "recipe_version_lines",
    "recipe_versions",
    "recipes",
    "suppliers",
    "users",
}


def test_migration_creates_all_documented_tables() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())

    assert EXPECTED_TABLES <= table_names
    assert "alembic_version" in table_names


def test_circular_recipe_stage_foreign_key_exists() -> None:
    inspector = inspect(engine)
    foreign_keys = inspector.get_foreign_keys("feeding_stages")

    assert any(
        foreign_key["name"] == "fk_feeding_stages_recipe_id_recipes"
        and foreign_key["referred_table"] == "recipes"
        for foreign_key in foreign_keys
    )
