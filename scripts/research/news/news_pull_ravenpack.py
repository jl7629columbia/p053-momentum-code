"""Pull RavenPack (Dow Jones edition) news aggregates from WRDS for momentum crash signals.

Exploratory, follow-up to the December 1 MT review ("add new information to timing").
Construction follows DataDrivenMethods/sentlib: relevance >= 90, a detected event, novel events
(event_similarity_days >= 1), technical-analysis stories dropped, and a 15:30 New York cutoff.
Unlike sentlib, signals are aggregated to the market and to the momentum legs, not used for stock picking.

Writes (local only, licensed data):
  data/ravenpack/market_day_{year}.parquet   one row per New York signal date, all companies
  data/ravenpack/legs_day_{year}.parquet     one row per entity and date, winner/loser stocks only
  data/ravenpack/rp_link.parquet             dated RavenPack entity <-> CRSP permno link

Run once (about 30-90 minutes; each year is cached, so it can be stopped and resumed):
  pip install wrds
  python scripts/research/news/news_pull_ravenpack.py --username YOUR_WRDS_USERNAME
"""
import argparse
import os
import sys
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import DATA, RESULTS  # noqa: E402

OUT = DATA / "ravenpack"
CRSP_LIB = os.environ.get("CRSP_LIB", "crsp_q_stock")
FILTER = """entity_type = 'COMP' AND relevance >= 90 AND event_sentiment_score IS NOT NULL
            AND event_similarity_days >= 1 AND COALESCE("group", '') <> 'technical-analysis'"""
# New York date after moving stories published at or after 15:30 to the next calendar day
NY_DATE = "((timestamp_utc AT TIME ZONE 'UTC') AT TIME ZONE 'America/New_York' + INTERVAL '8 hours 30 minutes')::date"


def leg_permnos():
    h = pd.read_csv(RESULTS / "A_formation_holdings_12_2.csv", usecols=["month", "PERMNO", "dec10"])
    return sorted(h.loc[h.dec10.isin([1, 10]), "PERMNO"].astype(int).unique())


def build_link(conn, permnos, start, end):
    """Dated RavenPack entity <-> permno link via 8-digit historical CUSIP (as in sentlib.ravenpack.build_link)."""
    names = []
    for i in range(0, len(permnos), 2000):
        chunk = ", ".join(str(p) for p in permnos[i:i + 2000])
        names.append(conn.raw_sql(f"""
            SELECT DISTINCT permno, permco, cusip AS ncusip, namedt, nameenddt
            FROM {CRSP_LIB}.stocknames_v2
            WHERE permno IN ({chunk}) AND cusip IS NOT NULL
              AND nameenddt >= '{start}' AND namedt <= '{end}'"""))
    names = pd.concat(names, ignore_index=True)
    rp = conn.raw_sql("""SELECT rp_entity_id, data_value AS cusip, range_start, range_end
                         FROM ravenpack_common.rpa_entity_mappings
                         WHERE data_type = 'CUSIP' AND entity_type = 'COMP'""")
    rp["ncusip"] = rp["cusip"].str[:8]
    link = rp.merge(names, on="ncusip", how="inner")
    for c in ["range_start", "range_end", "namedt", "nameenddt"]:
        link[c] = pd.to_datetime(link[c])
    link["link_start"] = link[["range_start", "namedt"]].max(axis=1)
    link["link_end"] = link[["range_end", "nameenddt"]].fillna(pd.Timestamp("2100-01-01")).min(axis=1)
    link = link[link.link_start <= link.link_end]
    link = (link.groupby(["rp_entity_id", "permno", "permco"], as_index=False)
                .agg(link_start=("link_start", "min"), link_end=("link_end", "max")))
    link[["permno", "permco"]] = link[["permno", "permco"]].astype("int64")
    return link


def pull_year(conn, year, entities):
    table = f"ravenpack_dj.rpa_djpr_equities_{year}"
    market = conn.raw_sql(f"""
        SELECT {NY_DATE} AS ny_date, COUNT(*) AS n, COUNT(DISTINCT rp_entity_id) AS n_entities,
               SUM(event_sentiment_score) AS s_sum,
               SUM(CASE WHEN event_sentiment_score < 0 THEN 1 ELSE 0 END) AS n_neg
        FROM {table} WHERE {FILTER} GROUP BY 1""")
    ids = ", ".join(f"'{e}'" for e in entities)
    legs = conn.raw_sql(f"""
        SELECT rp_entity_id, {NY_DATE} AS ny_date, COUNT(*) AS n, SUM(event_sentiment_score) AS s_sum,
               SUM(CASE WHEN event_sentiment_score < 0 THEN 1 ELSE 0 END) AS n_neg
        FROM {table} WHERE {FILTER} AND rp_entity_id IN ({ids}) GROUP BY 1, 2""")
    for df in (market, legs):
        df["ny_date"] = pd.to_datetime(df["ny_date"])
    return market, legs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--username", default=os.environ.get("WRDS_USERNAME"))
    ap.add_argument("--start-year", type=int, default=2000)
    ap.add_argument("--end-year", type=int, default=2026)
    ap.add_argument("--refresh", action="store_true", help="pull again even if a year is cached")
    args = ap.parse_args()

    import wrds
    OUT.mkdir(parents=True, exist_ok=True)
    conn = wrds.Connection(wrds_username=args.username)
    tables = set(conn.list_tables(library="ravenpack_dj"))
    if f"rpa_djpr_equities_{args.start_year}" not in tables:
        sys.exit("Your WRDS account cannot see ravenpack_dj.rpa_djpr_equities_*: ask WRDS/Columbia for RavenPack access.")

    link_path = OUT / "rp_link.parquet"
    if args.refresh or not link_path.exists():
        permnos = leg_permnos()
        print(f"Linking {len(permnos):,} winner/loser permnos to RavenPack entities ({CRSP_LIB}) ...")
        link = build_link(conn, permnos, f"{args.start_year}-01-01", f"{args.end_year}-12-31")
        link.to_parquet(link_path, index=False)
    link = pd.read_parquet(link_path)
    entities = sorted(link.rp_entity_id.unique())
    print(f"Link: {len(link):,} rows, {link.permno.nunique():,} permnos, {len(entities):,} entities")

    for year in range(args.start_year, args.end_year + 1):
        m_path, l_path = OUT / f"market_day_{year}.parquet", OUT / f"legs_day_{year}.parquet"
        if m_path.exists() and l_path.exists() and not args.refresh:
            print(f"  {year}: cached")
            continue
        if f"rpa_djpr_equities_{year}" not in tables:
            print(f"  {year}: table not available, skipped")
            continue
        market, legs = pull_year(conn, year, entities)
        market.to_parquet(m_path, index=False)
        legs.to_parquet(l_path, index=False)
        print(f"  {year}: {market.n.sum():,} market events; {len(legs):,} entity-days for momentum legs")
    conn.close()
    print("Done. Next: python scripts/research/news/news_crash_signals.py")
