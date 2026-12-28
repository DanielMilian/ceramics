"""Phase 7.4: who should get a reminder email now?  ALL DATA IS FICTIONAL.

Uses the category rule (it beat the model in 7.3). Writes two tables to the marts schema.
Run after `dbt build`:  python scripts/build_email_list.py
"""
import duckdb

from reorder_timing import DB, load_customers, reorder_curve, window

TARGET_DAY = 180


def main() -> None:
    customers = load_customers()                          # read-only, closed before we write
    lo, _, hi = window(reorder_curve(customers))          # same window for everyone (7.2)
    curves = {cat: reorder_curve(g) for cat, g in customers.groupby("first_category")}

    with duckdb.connect(str(DB)) as con:
        due = con.execute("""
            select customer_id, first_category, first_order_date, days_observed as days_since_order
            from intermediate.int_customer_repeat
            where n_orders = 1 and days_observed between ? and ?""", [lo, hi]).df()

        # chance of ordering by day 180, GIVEN no second order so far
        due["chance"] = [
            round((curves[c][TARGET_DAY] - curves[c][d]) / (1 - curves[c][d]), 4)
            for c, d in zip(due["first_category"], due["days_since_order"])]
        due["new_this_week"] = due["days_since_order"] < lo + 7

        assert len(due) > 0, "empty email list"
        assert due["customer_id"].is_unique, "duplicate customers"
        assert due["chance"].between(0, 1).all(), "chance outside 0..1"

        con.execute("create or replace table marts.mart_email_list as select * from due")
        con.execute("""
            create or replace table marts.mart_email_summary as
            select first_category, count(*) as customers_due,
                   count(*) filter (where new_this_week) as new_this_week,
                   round(avg(chance), 4) as avg_chance,
                   cast(? as integer) as window_start_day, cast(? as integer) as window_end_day,
                   (select max(as_of_date) from intermediate.int_customer_repeat) as as_of_date
            from marts.mart_email_list group by first_category""", [lo, hi])
        print(f"window: day {lo} to {hi} after the first order")
        print(con.sql("""select first_category, customers_due, new_this_week, avg_chance, as_of_date
                         from marts.mart_email_summary order by avg_chance desc"""))


if __name__ == "__main__":
    main()
