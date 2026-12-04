"""Expected values come from CLAUDE.md section 7. If one fails, stop and report;
do not change a definition to make it pass."""


def one(db, sql):
    return db.execute(sql).fetchone()


def test_test_outlets_and_their_orders_in_raw(db):
    assert one(db, "SELECT count(*) FROM raw.outlets WHERE outlet_code LIKE 'TST%'") == (3,)
    assert one(
        db,
        "SELECT count(*) FROM raw.orders WHERE outlet_id IN "
        "(SELECT outlet_id FROM raw.outlets WHERE outlet_code LIKE 'TST%')",
    ) == (260,)


def test_test_outlets_absent_from_clean(db):
    assert one(db, "SELECT count(*) FROM clean.outlets WHERE outlet_code LIKE 'TST%'") == (0,)
    assert one(
        db, "SELECT (SELECT count(*) FROM raw.orders) - (SELECT count(*) FROM clean.orders)"
    ) == (260,)


def test_late_over_120_iff_failure_code_raw(db):
    # all deliveries, as the source holds them: 19,473, exact match both ways
    assert one(
        db,
        "SELECT count(*) FILTER (WHERE delay_minutes > 120), "
        "count(*) FILTER (WHERE failure_reason_code IS NOT NULL), "
        "count(*) FILTER (WHERE (delay_minutes > 120) <> (failure_reason_code IS NOT NULL)) "
        "FROM raw.deliveries",
    ) == (19473, 19473, 0)


def test_late_over_120_iff_failure_code_clean(db):
    # after test-outlet exclusion the rule still holds with no mismatches
    assert one(
        db,
        "SELECT count(*) FILTER (WHERE (delay_minutes > 120) <> (failure_reason_code IS NOT NULL)) "
        "FROM clean.deliveries",
    ) == (0,)


def test_every_line_and_return_converts(db):
    assert one(
        db,
        "SELECT count(*) FROM clean.order_lines WHERE ordered_cases IS NULL "
        "OR delivered_cases IS NULL OR ordered_eaches IS NULL OR delivered_eaches IS NULL",
    ) == (0,)
    assert one(
        db, "SELECT count(*) FROM clean.returns WHERE return_cases IS NULL OR return_eaches IS NULL"
    ) == (0,)


def test_no_personal_columns_anywhere_in_the_real_store(db):
    from tests.unit.test_clean import PERSONAL_COLUMNS

    assert (
        db.execute(
            "SELECT table_schema, table_name, column_name FROM information_schema.columns "
            "WHERE column_name IN (SELECT unnest(?))",
            [sorted(PERSONAL_COLUMNS)],
        ).fetchall()
        == []
    )
