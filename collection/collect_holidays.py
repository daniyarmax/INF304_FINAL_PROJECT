"""Second source — Kazakhstan public holidays and days off.

Primary source (collected with code): the public Nager.Date REST API
    https://date.nager.at/api/v3/PublicHolidays/{year}/KZ
Its raw JSON is saved untouched to data/raw/holidays/.

Cross-check / enrichment: the open-source `holidays` Python package
(python-holidays), which encodes the Law of the Republic of Kazakhstan
"On holidays in the Republic of Kazakhstan" (No. 267, 13.12.2001) including
religious days off (Orthodox Christmas, first day of Kurban Ait) and
weekend-transfer ("observed") days that Nager.Date does not list.

Outputs
-------
* holidays table in the database (one row per date, name and source)
* data/interim/holidays_combined.csv
* docs/holiday_source_crosscheck.csv  (dates present in one source only)

Usage
-----
    python -m collection.collect_holidays --years 2025 2026
"""
from __future__ import annotations

import argparse
import sys
import time

import holidays as pyholidays
import pandas as pd
import requests

from src.utils import get_logger, run_id as make_run_id, save_raw_json, utc_now_iso
from src import database as db
from config import settings

log = get_logger("collect_holidays")
SCRIPT = "collect_holidays"
RELIGIOUS = ("Orthodox Christmas", "Eid al-Adha")


def fetch_nager(year: int, rid: str) -> list[dict]:
    url = settings.NAGER_API_URL.format(year=year, country=settings.HOLIDAY_COUNTRY)
    for attempt in range(1, settings.MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers={"User-Agent": settings.USER_AGENT},
                                timeout=settings.REQUEST_TIMEOUT_SECONDS)
            if resp.status_code == 200:
                payload = resp.json()
                save_raw_json({"_request": {"url": url, "requested_at": utc_now_iso()},
                               "response": payload},
                              settings.RAW_HOLIDAYS_DIR / rid, f"nager_{settings.HOLIDAY_COUNTRY}_{year}")
                return payload
            log.warning("Nager.Date HTTP %s for %s (attempt %d)", resp.status_code, year, attempt)
        except requests.RequestException as exc:
            log.warning("Network error for %s (attempt %d): %s", year, attempt, exc)
        time.sleep(settings.BACKOFF_BASE_SECONDS ** attempt)
    raise RuntimeError(f"Could not fetch Nager.Date holidays for {year}")


def nager_rows(payload: list[dict], collected_at: str) -> list[dict]:
    return [{"date": h["date"], "holiday_name": h["name"], "local_name": h.get("localName"),
             "is_public_holiday": int("Public" in (h.get("types") or [])), "is_day_off": 1,
             "holiday_type": "public", "holiday_period": None, "source": "nager_date",
             "collected_at": collected_at} for h in payload]


def package_rows(years: list[int], collected_at: str) -> list[dict]:
    kz = pyholidays.country_holidays("KZ", years=years)
    rows = []
    for date, name in sorted(kz.items()):
        if "observed" in name.lower() or name.lower().startswith("day off"):
            htype, is_public = "transferred_day_off", 0
        elif any(r in name for r in RELIGIOUS):
            htype, is_public = "religious", 0
        else:
            htype, is_public = "public", 1
        rows.append({"date": date.isoformat(), "holiday_name": name, "local_name": None,
                     "is_public_holiday": is_public, "is_day_off": 1, "holiday_type": htype,
                     "holiday_period": None, "source": f"python_holidays_{pyholidays.__version__}",
                     "collected_at": collected_at})
    return rows


def assign_periods(df: pd.DataFrame) -> pd.DataFrame:
    """Group consecutive day-off dates into named holiday periods, e.g. 'Nauryz 2025'."""
    days = (df.assign(date=pd.to_datetime(df["date"]))
              .sort_values("date").drop_duplicates("date")[["date", "holiday_name"]])
    new_block = days["date"].diff().dt.days.ne(1)
    days["block"] = new_block.cumsum()
    first_name = days.groupby("block")["holiday_name"].transform("first")
    clean_name = first_name.str.replace(r"\s*\(.*\)", "", regex=True).str.strip()
    days["holiday_period"] = clean_name + " " + days["date"].dt.year.astype(str)
    period = dict(zip(days["date"].dt.strftime("%Y-%m-%d"), days["holiday_period"]))
    return df.assign(holiday_period=df["date"].map(period))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect Kazakhstan holidays")
    parser.add_argument("--years", type=int, nargs="+", default=[2025, 2026])
    args = parser.parse_args(argv)

    settings.ensure_directories()
    db.init_db()
    rid, collected_at = make_run_id(), utc_now_iso()
    with db.session() as conn:
        db.start_run(conn, rid, SCRIPT, collected_at)

    nager = [row for y in args.years for row in nager_rows(fetch_nager(y, rid), collected_at)]
    package = package_rows(args.years, collected_at)
    combined = assign_periods(pd.DataFrame(nager + package))

    # cross-check: which dates appear in only one source?
    n_dates, p_dates = {r["date"] for r in nager}, {r["date"] for r in package}
    check = pd.DataFrame(
        [{"date": d, "in_nager_date": d in n_dates, "in_python_holidays": d in p_dates}
         for d in sorted(n_dates | p_dates)])
    check = check.merge(combined.groupby("date")["holiday_name"].agg(" / ".join).reset_index(),
                        on="date", how="left")
    check.to_csv(settings.DOCS_DIR / "holiday_source_crosscheck.csv", index=False)
    combined.to_csv(settings.INTERIM_DIR / "holidays_combined.csv", index=False)

    with db.session() as conn:
        written = db.upsert_holidays(conn, combined.to_dict("records"))
        db.finish_run(conn, rid, SCRIPT, utc_now_iso(), "ok", 0, written,
                      f"years={args.years}; nager={len(nager)}; package={len(package)}")
    only_n = int((check.in_nager_date & ~check.in_python_holidays).sum())
    only_p = int((~check.in_nager_date & check.in_python_holidays).sum())
    log.info("Holidays: %d Nager.Date rows, %d package rows, %d unique dates "
             "(%d only in Nager.Date, %d only in package)", len(nager), len(package),
             check.shape[0], only_n, only_p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
