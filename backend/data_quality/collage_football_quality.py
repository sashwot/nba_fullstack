from pathlib import Path
from io import StringIO

import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "college_football_games.csv"
CLEAN_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "cleaned" / "college_football_games_clean.csv"
MISSING_VALUE_THRESHOLD_RATIO = 0.5
CRITICAL_COLUMNS = ["completed", "startDate", "homeTeam", "awayTeam", "homePoints", "awayPoints"]
DUPLICATE_COLUMNS = ["season", "week", "homeTeam", "awayTeam"]
PROTECTED_COLUMNS = {
    *CRITICAL_COLUMNS,
    "id",
    "season",
    "week",
    "seasonType",
    "neutralSite",
    "conferenceGame",
    "homeClassification",
    "awayClassification",
    "homeConference",
    "awayConference",
    "homePregameElo",
    "awayPregameElo",
    "homeSpread",
    "home_spread",
    "homePregameSpread",
    "spread",
    "attendance",
    "homeOffensiveEfficiency",
    "home_offensive_efficiency",
    "homeOffensiveEpa",
    "home_offensive_epa",
    "awayOffensiveEfficiency",
    "away_offensive_efficiency",
    "awayOffensiveEpa",
    "away_offensive_epa",
    "homeDefensiveEfficiency",
    "home_defensive_efficiency",
    "homeDefensiveEpa",
    "home_defensive_epa",
    "awayDefensiveEfficiency",
    "away_defensive_efficiency",
    "awayDefensiveEpa",
    "away_defensive_epa",
}
MISSING_FLAG_COLUMNS = {
    "attendance": "attendance_missing",
    "homePregameElo": "home_pregame_elo_missing",
    "awayPregameElo": "away_pregame_elo_missing",
    "homeSpread": "home_spread_missing",
    "home_spread": "home_spread_missing",
    "homePregameSpread": "home_spread_missing",
    "spread": "home_spread_missing",
    "homeOffensiveEfficiency": "home_offensive_efficiency_missing",
    "home_offensive_efficiency": "home_offensive_efficiency_missing",
    "homeOffensiveEpa": "home_offensive_efficiency_missing",
    "home_offensive_epa": "home_offensive_efficiency_missing",
    "awayOffensiveEfficiency": "away_offensive_efficiency_missing",
    "away_offensive_efficiency": "away_offensive_efficiency_missing",
    "awayOffensiveEpa": "away_offensive_efficiency_missing",
    "away_offensive_epa": "away_offensive_efficiency_missing",
    "homeDefensiveEfficiency": "home_defensive_efficiency_missing",
    "home_defensive_efficiency": "home_defensive_efficiency_missing",
    "homeDefensiveEpa": "home_defensive_efficiency_missing",
    "home_defensive_epa": "home_defensive_efficiency_missing",
    "awayDefensiveEfficiency": "away_defensive_efficiency_missing",
    "away_defensive_efficiency": "away_defensive_efficiency_missing",
    "awayDefensiveEpa": "away_defensive_efficiency_missing",
    "away_defensive_epa": "away_defensive_efficiency_missing",
}


# Function: load_data
def load_data():
    df = pd.read_csv(DATA_PATH)
    df["startDate"] = pd.to_datetime(df["startDate"])
    return df


# Function: data_check
def data_check(verbose=True):
    df = load_data()
    shape = df.shape
    data_type = df.dtypes
    null_val = df.isnull().sum()
    stats = df.describe()

    info_buffer = StringIO()
    df.info(buf=info_buffer)
    information = info_buffer.getvalue()

    if verbose:
        print(f"The shape of the data: {shape}")
        print(f"The data type of the columns:\n{data_type}")
        print(f"The null values:\n{null_val}")
        print(f"The stats of the data:\n{stats}")
        print(f"Information of the data:\n{information}")

    return df


# Function: _as_bool
def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


# Function: clean_dataframe
def clean_dataframe(df, threshold_ratio=MISSING_VALUE_THRESHOLD_RATIO):
    df = df.copy()
    total_rows = len(df)

    df["completed"] = df["completed"].map(_as_bool)
    df["startDate"] = pd.to_datetime(df["startDate"], errors="coerce", utc=True)
    df["homePoints"] = pd.to_numeric(df["homePoints"], errors="coerce")
    df["awayPoints"] = pd.to_numeric(df["awayPoints"], errors="coerce")

    critical_null_rows = int(df[CRITICAL_COLUMNS].isnull().any(axis=1).sum())
    incomplete_rows = int((~df["completed"]).sum())
    df = df[df["completed"]].dropna(subset=CRITICAL_COLUMNS)

    available_duplicate_columns = [column for column in DUPLICATE_COLUMNS if column in df.columns]
    duplicate_rows = int(df.duplicated(subset=available_duplicate_columns).sum()) if available_duplicate_columns else 0
    if available_duplicate_columns:
        df = df.drop_duplicates(subset=available_duplicate_columns, keep="last")

    missing_value_threshold = total_rows * threshold_ratio
    missing_values = df.isnull().sum()

    columns_to_drop = [
        column for column, count in missing_values.items()
        if count > missing_value_threshold and column not in PROTECTED_COLUMNS
    ]
    df = df.drop(columns=columns_to_drop)

    missing_flag_columns = []
    for column, flag_column in MISSING_FLAG_COLUMNS.items():
        if column not in df.columns:
            continue
        if flag_column not in df.columns:
            df[flag_column] = 0
            missing_flag_columns.append(flag_column)
        df[flag_column] = df[flag_column].astype(int) | df[column].isnull().astype(int)

    imputed_columns = []
    for column in df.columns:
        if not df[column].isnull().any():
            continue

        if pd.api.types.is_numeric_dtype(df[column]):
            fill_value = df[column].median() if df[column].notna().any() else 0.0
        elif pd.api.types.is_datetime64_any_dtype(df[column]):
            fill_value = df[column].mode(dropna=True).iloc[0]
        else:
            mode_values = df[column].mode(dropna=True)
            fill_value = mode_values.iloc[0] if not mode_values.empty else "Unknown"

        df[column] = df[column].fillna(fill_value)
        imputed_columns.append(column)

    report = {
        "threshold_ratio": threshold_ratio,
        "missing_value_threshold": int(missing_value_threshold),
        "dropped_incomplete_rows": incomplete_rows,
        "dropped_critical_rows": critical_null_rows,
        "dropped_duplicate_rows": duplicate_rows,
        "dropped_columns": columns_to_drop,
        "imputed_columns": imputed_columns,
        "missing_flag_columns": sorted(set(missing_flag_columns)),
        "cleaned_shape": list(df.shape),
    }
    df = df.sort_values("startDate").reset_index(drop=True)
    return df, report


# Function: save_cleaned_data
def save_cleaned_data(df):
    CLEAN_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_DATA_PATH, index=False)


# Function: clean_data
def clean_data(threshold_ratio=MISSING_VALUE_THRESHOLD_RATIO, verbose=True, return_report=False, save=True):
    checked_df = data_check(verbose=verbose)
    df, report = clean_dataframe(checked_df, threshold_ratio=threshold_ratio)

    if save:
        save_cleaned_data(df)

    if verbose:
        print(f"Missing value threshold: {report['missing_value_threshold']} rows")
        print(f"Dropped incomplete rows: {report['dropped_incomplete_rows']}")
        print(f"Dropped rows missing critical fields: {report['dropped_critical_rows']}")
        print(f"Dropped duplicate rows: {report['dropped_duplicate_rows']}")
        print(f"Dropped columns with missing values above threshold: {report['dropped_columns']}")
        print(f"Imputed columns with missing values at or below threshold: {report['imputed_columns']}")
        print(f"Added missing-value flags: {report['missing_flag_columns']}")
        print(f"Cleaned data shape: {df.shape}")

    if return_report:
        return df, report

    return df


# Function: load_cleaned_data
def load_cleaned_data(refresh=False):
    if refresh or not CLEAN_DATA_PATH.exists():
        return clean_data(verbose=False, save=True)

    df = pd.read_csv(CLEAN_DATA_PATH)
    df["startDate"] = pd.to_datetime(df["startDate"], utc=True)
    return df.sort_values("startDate").reset_index(drop=True)


if __name__ == "__main__":
    df = load_cleaned_data(refresh=True)
    print(f"Loaded {len(df)} cleaned college football games from {CLEAN_DATA_PATH}")
    print(df.head())
