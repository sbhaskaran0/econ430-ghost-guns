"""Reusable logic for building the county-month panel (notebook 01_build_panel).

Everything here is pandas. Each source loader returns a tidy frame keyed on
(county_fips, county_name, month, ym); the notebook calls these functions and
shows the checks.
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data" / "reference" / "ca_counties.csv"
KEYS = ["county_fips", "county_name", "month", "ym"]


# --------------------------------------------------------------------------
# Checksums
# --------------------------------------------------------------------------
def sha256(path: Path) -> str:
    """Return the hex sha256 of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_checksums(sources_md: Path, root: Path = ROOT) -> pd.DataFrame:
    """Check every `## <path>` section of SOURCES.md that lists a sha256.

    Section paths are relative to data/raw/, except `reference/...`, which
    lives in data/reference/. Raises if any file is missing or differs.
    """
    text = Path(sources_md).read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    rows = []
    for sec in sections:
        rel = sec.split()[0]
        m = re.search(r"\*\*sha256:\*\*\s*`([0-9a-f]{64})`", sec)
        if not m:
            continue
        base = root / "data" if rel.startswith("reference/") else root / "data" / "raw"
        path = base / rel
        actual = sha256(path) if path.exists() else None
        rows.append({"file": str(path.relative_to(root)), "expected": m.group(1),
                     "actual": actual, "ok": actual == m.group(1)})
    out = pd.DataFrame(rows)
    if not out["ok"].all():
        raise AssertionError(f"Checksum mismatch:\n{out[~out['ok']]}")
    return out


# --------------------------------------------------------------------------
# Counties
# --------------------------------------------------------------------------
def load_reference(path: Path = REFERENCE) -> pd.DataFrame:
    """The 58 counties with 5-character FIPS strings (never regenerated)."""
    ref = pd.read_csv(path, dtype=str)
    assert len(ref) == 58 and ref["county_fips"].str.fullmatch(r"06\d{3}").all()
    return ref


STATEWIDE = {"ca", "california", "statewide", "total", "state of california"}
# Explicit aliases (raw cleaned string, lowercase -> canonical name). Add one
# only when it actually occurs in a source.
ALIASES: dict[str, str] = {}
_FOOTNOTE = r"[\*\^†‡#]+"


def _clean(s: pd.Series) -> pd.Series:
    """Steps 1-4 of normalization, vectorized."""
    s = s.astype(str).str.normalize("NFKC").str.strip()
    # Trailing markers (Alameda*, Yuba^, Yuba**); leading ones also occur in the
    # Blueprint files (*Humboldt, **Mariposa), so strip both ends.
    s = s.str.replace(f"{_FOOTNOTE}$", "", regex=True).str.replace(f"^{_FOOTNOTE}", "", regex=True)
    s = s.str.strip()
    s = s.str.replace(r"\s+county$", "", case=False, regex=True)
    s = s.str.replace(r"^county of\s+", "", case=False, regex=True)
    return s.str.replace(r"\s+", " ", regex=True).str.strip()


def normalize_series(raw: pd.Series, ref: pd.DataFrame | None = None) -> pd.Series:
    """Map raw county strings to canonical names; statewide rows -> <NA>.

    Raises ValueError listing every unmatched string. Prints each alias used.
    """
    ref = load_reference() if ref is None else ref
    canon = dict(zip(ref["county_name"].str.lower(), ref["county_name"]))
    uniq = pd.Series(raw.dropna().unique())
    cleaned = _clean(uniq)
    low = cleaned.str.lower()
    is_state = low.isin(STATEWIDE)
    via_alias = low.isin(ALIASES.keys()) & ~low.isin(canon.keys())
    for r, a in zip(uniq[via_alias], low[via_alias]):
        print(f"alias used: {r!r} -> {ALIASES[a]!r}")
    mapped = low.map(canon).fillna(low.map(ALIASES))
    bad = uniq[mapped.isna() & ~is_state]
    if len(bad):
        raise ValueError(f"Unmatched county names: {sorted(bad.tolist())}")
    lookup = dict(zip(uniq, mapped.where(~is_state)))
    return raw.map(lookup).astype("string")


def normalize_county(raw) -> str | None:
    """Canonical county name for one raw value; None for statewide rows."""
    out = normalize_series(pd.Series([raw]))[0]
    return None if pd.isna(out) else out


def add_keys(df: pd.DataFrame, name_col: str, month: pd.Series, ref: pd.DataFrame) -> pd.DataFrame:
    """Normalize `name_col`, attach FIPS and the month keys; drop statewide rows."""
    out = df.copy()
    out["county_name"] = normalize_series(out[name_col], ref)
    out["month"] = month.dt.to_period("M").dt.to_timestamp()
    out = out[out["county_name"].notna()].drop(columns=[name_col])
    out["county_name"] = out["county_name"].astype(str)
    out = out.merge(ref, on="county_name", how="left", validate="many_to_one")
    out["ym"] = out["month"].dt.strftime("%Y-%m")
    return out[KEYS + [c for c in out.columns if c not in KEYS]]


def assert_all_counties(df: pd.DataFrame, label: str) -> None:
    """Assert the frame covers all 58 counties."""
    n = df["county_fips"].nunique()
    assert n == 58, f"{label}: {n} counties, expected 58"
    print(f"{label}: all 58 counties present")


def assert_unique(df: pd.DataFrame, label: str, keys=("county_fips", "month")) -> None:
    """Assert uniqueness on the given keys."""
    d = df.duplicated(list(keys)).sum()
    assert d == 0, f"{label}: {d} duplicate {keys} rows"
    print(f"{label}: unique on {keys} ({len(df):,} rows)")


def make_spine(ref: pd.DataFrame, start, end) -> pd.DataFrame:
    """All counties x every month from start to end (inclusive)."""
    months = pd.DataFrame({"month": pd.date_range(start, end, freq="MS")})
    spine = ref.merge(months, how="cross")
    spine["ym"] = spine["month"].dt.strftime("%Y-%m")
    return spine[KEYS].sort_values(["county_fips", "month"], ignore_index=True)


# --------------------------------------------------------------------------
# Ghost guns
# --------------------------------------------------------------------------
SUPPRESSION_MARKERS = ["", "<10", "*", "S"]
DOJ_STATEWIDE = pd.DataFrame(
    {"year": [2019, 2020, 2021, 2022, 2023, 2024, 2025],
     "doj_2024_report": [1572, 5490, 10877, 10098, 8340, np.nan, np.nan],
     "doj_2026_report": [np.nan, np.nan, 10969, 10194, 8471, 8345, 6940]})


def profile_raw(raw: pd.DataFrame, county_col: str, date_col: str, count_cols: list[str]) -> None:
    """Step 0: print columns, dtypes, head, distinct keys and non-numeric counts."""
    print("shape:", raw.shape)
    print("\ndtypes:\n", raw.dtypes.to_string())
    print("\nhead:\n", raw.head(8).to_string())
    print(f"\n{county_col}: {raw[county_col].nunique()} distinct\n", sorted(raw[county_col].unique()))
    d = raw[date_col]
    print(f"\n{date_col}: {d.nunique()} distinct, {d.min()} .. {d.max()}")
    for c in count_cols:
        s = raw[c].astype(str)
        bad = s[~s.str.fullmatch(r"\d+(\.\d+)?")]
        print(f"non-numeric in {c}: {bad.value_counts().to_dict()}")


def parse_counts(df: pd.DataFrame, cols: list[str], markers=SUPPRESSION_MARKERS) -> pd.DataFrame:
    """Numeric counts plus `{var}_suppressed`; suppressed cells become NaN, never 0."""
    out = df.copy()
    for c in cols:
        s = out[c].astype(str).str.strip()
        sup = s.isin(markers).astype(bool)
        out[f"{c}_suppressed"] = sup
        out[c] = pd.to_numeric(s.mask(sup), errors="raise").astype("Int64")
    return out


def aggregate_to_county(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Sum agency rows to county-month with sum(min_count=1).

    `{var}_lower_bound` is True when any component cell was suppressed.
    """
    g = df.groupby(KEYS, sort=True)
    sums = g[cols].sum(min_count=1)
    lb = g[[f"{c}_suppressed" for c in cols]].any()
    lb.columns = [f"{c}_lower_bound" for c in cols]
    sup = g[[f"{c}_suppressed" for c in cols]].all()
    return pd.concat([sums, sup, lb], axis=1).reset_index()


def compare_doj(ghost: pd.DataFrame, col: str = "ghost") -> pd.DataFrame:
    """Annual sums vs the two CA DOJ report vintages; flags |diff| > 5%."""
    yr = ghost.groupby(ghost["month"].dt.year)[col].sum(min_count=1).rename("panel_sum")
    out = DOJ_STATEWIDE.merge(yr.rename_axis("year").reset_index(), on="year", how="left")
    out["n_months"] = out["year"].map(ghost.groupby(ghost["month"].dt.year)["month"].nunique())
    for v in ["doj_2024_report", "doj_2026_report"]:
        out[f"pct_diff_{v[4:8]}"] = (100 * (out["panel_sum"] / out[v] - 1)).round(2)
    pct = out.filter(like="pct_diff")
    out["flag_gt5pct"] = (pct.abs() > 5).any(axis=1)
    return out


# --------------------------------------------------------------------------
# LAUS
# --------------------------------------------------------------------------
LAUS_RENAME = {"Labor Force": "labor_force", "Employment": "employment",
               "Unemployment": "unemployed", "Unemployment Rate": "unemp_rate",
               "Status": "laus_status"}


def load_laus(path: Path, ref: pd.DataFrame) -> pd.DataFrame:
    """Not-seasonally-adjusted county LAUS, one row per county-month."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    print("raw rows:", len(raw), "| seasonally adjusted:", raw["seasonally_adjusted_y_n_"].value_counts().to_dict())
    nsa = raw[raw["seasonally_adjusted_y_n_"] == "N"]
    month = pd.to_datetime(nsa["Date_Numeric"], format="%m/%Y")
    out = add_keys(nsa[["Area Name", *LAUS_RENAME]].rename(columns=LAUS_RENAME), "Area Name", month, ref)
    for c in ["labor_force", "employment", "unemployed"]:
        out[c] = pd.to_numeric(out[c], errors="raise").astype("Int64")
    out["unemp_rate"] = pd.to_numeric(out["unemp_rate"], errors="raise")
    out["laus_status"] = out["laus_status"].astype("string")
    out["laus_preliminary"] = out["laus_status"].eq("Preliminary").astype(bool)
    return out.sort_values(["county_fips", "month"], ignore_index=True)


def check_laus(laus: pd.DataFrame) -> None:
    """The LAUS checks from the spec; prints a line per check."""
    assert_unique(laus, "LAUS")
    per_month = laus.groupby("month")["county_fips"].nunique()
    assert (per_month == 58).all(), per_month[per_month != 58]
    print(f"LAUS: 58 counties in every one of {len(per_month)} months")
    assert laus["unemp_rate"].notna().all()
    print("LAUS: no blank rates")
    U, L, r = laus["unemployed"].astype(float), laus["labor_force"].astype(float), laus["unemp_rate"]
    gap = (100 * U / L - r).abs()
    # EDD rounds published counts (to 10, or to 100 in large counties) but computes
    # the rate from unrounded counts, so in tiny counties (Alpine, labor force ~300)
    # one rounding step moves the implied rate by >1 point. A row outside the 0.15
    # tolerance passes only if the published rate lies inside the band that the
    # count rounding allows (plus 0.05 for rounding of the rate itself).
    half = np.where((U % 100 == 0) & (L % 100 == 0), 50.0, 5.0)
    lo = 100 * (U - half).clip(lower=0) / (L + half) - 0.05
    hi = 100 * (U + half) / (L - half) + 0.05
    in_band = r.between(lo, hi)
    outside = gap > 0.15
    assert (~outside | in_band).all(), laus[outside & ~in_band]
    print(f"LAUS: |100*unemployed/labor_force - unemp_rate| <= 0.15 for {(~outside).sum():,} rows; "
          f"{outside.sum()} rows exceed it, all explained by count rounding:")
    print("   ", laus.loc[outside, "county_name"].value_counts().to_dict())
    assert laus["unemp_rate"].between(0, 50).all()
    print(f"LAUS: rates in [{laus['unemp_rate'].min()}, {laus['unemp_rate'].max()}]")
    prelim = laus.loc[laus["laus_preliminary"], "ym"].unique()
    print("LAUS: preliminary months:", list(prelim))


# --------------------------------------------------------------------------
# COVID Blueprint tiers
# --------------------------------------------------------------------------
BLUEPRINT_START, BLUEPRINT_END = pd.Timestamp("2020-08-31"), pd.Timestamp("2021-06-14")
TIER_PATTERNS = [r"final tier", r"updated tier assignment",
                 r"updated overall tier status", r"^tier assignment 9/15"]
TIER_LABEL = {1: "purple", 2: "red", 3: "orange", 4: "yellow"}
# Missing weekly files: (date the file should have existed, date of next file).
BLUEPRINT_GAPS = [("2020-09-22", "2020-09-29"), ("2021-02-23", "2021-03-02")]


def filename_date(name: str) -> pd.Timestamp:
    """Assignment date from `...M-D-YY(YY).csv`; 2-digit years mean 20YY."""
    m, d, y = re.search(r"(\d{1,2})-(\d{1,2})-(\d{2,4})\.csv$", name).groups()
    y = int(y) + 2000 if len(y) == 2 else int(y)
    return pd.Timestamp(year=y, month=int(m), day=int(d))


def _norm_header(c: str) -> str:
    return re.sub(r"\s+", " ", c.lower()).strip()


def find_tier_column(columns) -> str | None:
    """First header matching the patterns, tried in priority order."""
    for p in TIER_PATTERNS:
        hits = [c for c in columns if re.search(p, _norm_header(c))]
        if hits:
            return hits[0]
    return None


def read_zip_csv(z: zipfile.ZipFile, name: str) -> pd.DataFrame:
    """One Blueprint CSV, all columns as strings."""
    return pd.read_csv(io.BytesIO(z.read(name)), encoding="utf-8-sig", dtype=str, keep_default_na=False)


def _tiers_from(df: pd.DataFrame, col: str, date: pd.Timestamp, ref: pd.DataFrame, file: str) -> pd.DataFrame:
    out = pd.DataFrame({"raw_county": df.iloc[:, 0], "tier_raw": df[col]})
    out["county_name"] = normalize_series(out["raw_county"], ref)
    out = out[out["county_name"].notna()]
    out["tier"] = pd.to_numeric(out["tier_raw"].str.strip(), errors="raise").astype("Int64")
    out["date"], out["file"], out["tier_column"] = date, file, col
    return out[["file", "date", "county_name", "tier", "tier_column"]]


def load_blueprint_assignments(zip_path: Path, ref: pd.DataFrame) -> pd.DataFrame:
    """Long table of (assignment date, county, tier) from every usable file."""
    z = zipfile.ZipFile(zip_path)
    names = sorted(n for n in z.namelist()
                   if re.match(r"(blueprint-data-chart-|county-tiers-and-metrics-).*\.csv$", n))
    parts = []
    for n in names:
        df = read_zip_csv(z, n)
        col = find_tier_column(df.columns)
        if n == "blueprint-data-chart-8-31-2020.csv":
            assert col is None, "8-31 file unexpectedly has a tier column"
            continue
        parts.append(_tiers_from(df, col, filename_date(n), ref, n))
    # Aug 31, 2020 tiers come from the 9-8-2020 file's "previous" column.
    src = "blueprint-data-chart-9-8-2020.csv"
    df = read_zip_csv(z, src)
    prev = [c for c in df.columns if _norm_header(c) == "previous tier status, 08 31 2020 assessment"]
    assert len(prev) == 1
    parts.append(_tiers_from(df, prev[0], pd.Timestamp("2020-08-31"), ref, src + " (previous)"))
    out = pd.concat(parts, ignore_index=True)
    assert out["tier"].isin([1, 2, 3, 4]).all() and out["tier"].notna().all()
    counts = out.groupby("date")["county_name"].nunique()
    assert (counts == 58).all(), counts[counts != 58]
    assert not out.duplicated(["date", "county_name"]).any()
    return out.merge(ref, on="county_name", how="left").sort_values(["county_fips", "date"], ignore_index=True)


def crosscheck_dec8(zip_path: Path, ref: pd.DataFrame, assign: pd.DataFrame) -> pd.DataFrame:
    """Compare the skipped tier-status-current-previous-12-08-20 file with the Dec 8 tiers used."""
    z = zipfile.ZipFile(zip_path)
    df = read_zip_csv(z, "tier-status-current-previous-12-08-20.csv")
    chk = _tiers_from(df, find_tier_column(df.columns), pd.Timestamp("2020-12-08"), ref, "tier-status")
    used = assign.loc[assign["date"] == "2020-12-08", ["county_name", "tier"]]
    return chk.merge(used, on="county_name", suffixes=("_check", "_used"))


def blueprint_daily(assign: pd.DataFrame) -> pd.DataFrame:
    """Daily step function 2020-08-31..2021-06-14; each assignment holds until the next."""
    days = pd.date_range(BLUEPRINT_START, BLUEPRINT_END, freq="D")
    wide = (assign.pivot(index="date", columns="county_fips", values="tier")
            .reindex(days).ffill().rename_axis("date"))
    daily = wide.stack().rename("tier").reset_index()
    daily["tier"] = daily["tier"].astype("Int64")
    gap = pd.Series(False, index=daily.index)
    for a, b in BLUEPRINT_GAPS:
        gap |= daily["date"].between(pd.Timestamp(a), pd.Timestamp(b) - pd.Timedelta(days=1))
    daily["tier_imputed_gap"] = gap
    return daily


def covid_period(month: pd.Series) -> pd.Series:
    """Ordered categorical period from the month."""
    lab = np.select(
        [month <= "2020-02-01", month <= "2020-08-01", month <= "2021-06-01"],
        ["pre_covid", "stay_home_2020", "blueprint"], "post_blueprint")
    cats = ["pre_covid", "stay_home_2020", "blueprint", "post_blueprint"]
    return pd.Series(pd.Categorical(lab, categories=cats, ordered=True), index=month.index)


COVID_TIER_CATS = ["none", "purple", "red", "orange", "yellow"]


def blueprint_monthly(daily: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """Monthly tier summaries from the daily series."""
    d = daily.assign(month=daily["date"].dt.to_period("M").dt.to_timestamp())
    g = d.groupby(["county_fips", "month"])
    out = pd.DataFrame({
        "blueprint_days": g.size(),
        "tier_most_restrictive": g["tier"].min(),
        "days_purple": g["tier"].apply(lambda s: int((s == 1).sum())),
        "tier_mean_dayweighted": g["tier"].mean().astype(float).round(4),
        "tier_imputed_gap_days": g["tier_imputed_gap"].sum(),
    })
    mostdays = (d.groupby(["county_fips", "month", "tier"]).size().rename("n").reset_index()
                .sort_values(["county_fips", "month", "n", "tier"], ascending=[True, True, False, True])
                .drop_duplicates(["county_fips", "month"]).set_index(["county_fips", "month"])["tier"])
    out["tier_mostdays"] = mostdays
    out = out.reset_index()
    out["share_purple"] = (out["days_purple"] / out["month"].dt.days_in_month).round(4)
    out = out.merge(ref, on="county_fips")
    out["ym"] = out["month"].dt.strftime("%Y-%m")
    out["covid_tier"] = covid_tier(out["tier_mostdays"], out["blueprint_days"])
    out["covid_period"] = covid_period(out["month"])
    cols = KEYS + ["blueprint_days", "tier_mostdays", "tier_most_restrictive", "days_purple",
                   "share_purple", "tier_mean_dayweighted", "tier_imputed_gap_days", "covid_tier", "covid_period"]
    return out[cols].sort_values(["county_fips", "month"], ignore_index=True)


def covid_tier(tier_mostdays: pd.Series, blueprint_days: pd.Series) -> pd.Series:
    """Ordered categorical; 'none' when fewer than 15 Blueprint days in the month."""
    lab = tier_mostdays.map(TIER_LABEL).where(blueprint_days.fillna(0) >= 15, "none")
    return pd.Series(pd.Categorical(lab, categories=COVID_TIER_CATS, ordered=True), index=tier_mostdays.index)


# --------------------------------------------------------------------------
# Panel validation and dictionary
# --------------------------------------------------------------------------
def coverage_table(panel: pd.DataFrame) -> pd.DataFrame:
    """Per variable: non-missing cells, counties and months with any data, and date range."""
    rows = []
    for c in panel.columns.drop(KEYS):
        nn = panel[c].notna()
        sub = panel.loc[nn]
        rows.append({"column": c, "non_missing": int(nn.sum()), "pct_non_missing": round(100 * nn.mean(), 1),
                     "counties": sub["county_fips"].nunique(), "months": sub["month"].nunique(),
                     "first": sub["ym"].min(), "last": sub["ym"].max()})
    return pd.DataFrame(rows)


def missingness_by_year(panel: pd.DataFrame) -> pd.DataFrame:
    """Share missing (0-1) for each column (rows) by calendar year (columns)."""
    cols = panel.columns.drop(KEYS)
    return panel[cols].isna().groupby(panel["month"].dt.year).mean().T.round(3)


def build_dictionary(panel: pd.DataFrame, meta: dict[str, tuple[str, str, str]]) -> pd.DataFrame:
    """column, dtype, source, unit, description; asserts every column is documented."""
    missing = set(panel.columns) - set(meta)
    assert not missing, f"undocumented columns: {sorted(missing)}"
    return pd.DataFrame([{"column": c, "dtype": str(panel[c].dtype), "source": meta[c][0],
                          "unit": meta[c][1], "description": meta[c][2]} for c in panel.columns])


def write_table(df: pd.DataFrame, path_no_ext: Path, csv: bool = False) -> list[Path]:
    """Write parquet (pyarrow) and optionally CSV; falls back to CSV-only without pyarrow."""
    path_no_ext.parent.mkdir(parents=True, exist_ok=True)
    out = []
    try:
        import pyarrow  # noqa: F401
        df.to_parquet(path_no_ext.with_suffix(".parquet"), index=False)
        out.append(path_no_ext.with_suffix(".parquet"))
    except ImportError:
        print("pyarrow not available: writing CSV only")
        csv = True
    if csv:
        df.to_csv(path_no_ext.with_suffix(".csv"), index=False)
        out.append(path_no_ext.with_suffix(".csv"))
    return out
