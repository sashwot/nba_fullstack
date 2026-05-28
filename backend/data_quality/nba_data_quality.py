from pathlib import Path
from io import StringIO

import pandas as pd


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "nba_games.csv"
CLEAN_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "cleaned" / "nba_games_clean.csv"
MISSING_VALUE_THRESHOLD_RATIO = 0.5
REQUIRED_COLUMNS = [
    "date",
    "home_team",
    "away_team",
    "home_points",
    "away_points",
    "home_rebounds",
    "away_rebounds",
    "home_turnovers",
    "away_turnovers",
]
OPTIONAL_NUMERIC_COLUMNS = [
    "home_field_goals_made",
    "away_field_goals_made",
    "home_field_goals_attempted",
    "away_field_goals_attempted",
    "home_three_pointers_made",
    "away_three_pointers_made",
    "home_three_pointers_attempted",
    "away_three_pointers_attempted",
    "home_free_throws_attempted",
    "away_free_throws_attempted",
    "home_rebounds_offensive",
    "away_rebounds_offensive",
    "home_rebounds_defensive",
    "away_rebounds_defensive",
    "home_assists",
    "away_assists",
    "home_minutes",
    "away_minutes",
]
CRITICAL_COLUMNS = REQUIRED_COLUMNS
DUPLICATE_COLUMNS = ["date", "home_team", "away_team"]


# Function: load_nba_games
def load_nba_games():
    df = pd.read_csv(DATA_PATH)

    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing_columns:
        raise ValueError(
            "nba_games.csv is missing required columns: "
            + ", ".join(missing_columns)
        )

    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)
# Function: data_check
def data_check(verbose=True):
    df = load_nba_games()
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


# Function: clean_dataframe
def clean_dataframe(df, threshold_ratio=MISSING_VALUE_THRESHOLD_RATIO):
    df = df.copy()
    total_rows = len(df)

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    numeric_columns = [
        "home_points",
        "away_points",
        "home_rebounds",
        "away_rebounds",
        "home_turnovers",
        "away_turnovers",
    ] + [column for column in OPTIONAL_NUMERIC_COLUMNS if column in df.columns]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    critical_null_rows = int(df[CRITICAL_COLUMNS].isnull().any(axis=1).sum())
    df = df.dropna(subset=CRITICAL_COLUMNS)

    duplicate_rows = int(df.duplicated(subset=DUPLICATE_COLUMNS).sum())
    df = df.drop_duplicates(subset=DUPLICATE_COLUMNS, keep="last")

    missing_value_threshold = total_rows * threshold_ratio
    missing_values = df.isnull().sum()

    columns_to_drop = [
        column for column, count in missing_values.items()
        if count > missing_value_threshold and column not in CRITICAL_COLUMNS
    ]
    df = df.drop(columns=columns_to_drop)

    imputed_columns = []
    for column in df.columns:
        if not df[column].isnull().any():
            continue

        if pd.api.types.is_numeric_dtype(df[column]):
            fill_value = df[column].median() if df[column].notna().any() else 0.0
        elif pd.api.types.is_datetime64_any_dtype(df[column]):
            mode_values = df[column].mode(dropna=True)
            fill_value = mode_values.iloc[0] if not mode_values.empty else pd.Timestamp("1970-01-01")
        else:
            mode_values = df[column].mode(dropna=True)
            fill_value = mode_values.iloc[0] if not mode_values.empty else "Unknown"

        df[column] = df[column].fillna(fill_value)
        imputed_columns.append(column)

    df = df.sort_values(DUPLICATE_COLUMNS).reset_index(drop=True)
    report = {
        "threshold_ratio": threshold_ratio,
        "missing_value_threshold": int(missing_value_threshold),
        "dropped_critical_rows": critical_null_rows,
        "dropped_duplicate_rows": duplicate_rows,
        "dropped_columns": columns_to_drop,
        "imputed_columns": imputed_columns,
        "cleaned_shape": list(df.shape),
    }
    return df, report


# Function: save_cleaned_data
def save_cleaned_data(df):
    CLEAN_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    save_df = df.copy()
    save_df["date"] = pd.to_datetime(save_df["date"]).dt.strftime("%Y-%m-%d")
    save_df.to_csv(CLEAN_DATA_PATH, index=False)


# Function: clean_data
def clean_data(threshold_ratio=MISSING_VALUE_THRESHOLD_RATIO, verbose=True, return_report=False, save=True):
    checked_df = data_check(verbose=verbose)
    df, report = clean_dataframe(checked_df, threshold_ratio=threshold_ratio)

    if save:
        save_cleaned_data(df)

    if verbose:
        print(f"Missing value threshold: {report['missing_value_threshold']} rows")
        print(f"Dropped rows missing critical fields: {report['dropped_critical_rows']}")
        print(f"Dropped duplicate rows: {report['dropped_duplicate_rows']}")
        print(f"Dropped columns with missing values above threshold: {report['dropped_columns']}")
        print(f"Imputed columns with missing values at or below threshold: {report['imputed_columns']}")
        print(f"Cleaned data shape: {df.shape}")

    if return_report:
        return df, report

    return df


# Function: load_cleaned_data
def load_cleaned_data(refresh=False):
    if refresh or not CLEAN_DATA_PATH.exists():
        return clean_data(verbose=False, save=True)

    df = pd.read_csv(CLEAN_DATA_PATH)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


if __name__ == "__main__":
    df = load_cleaned_data(refresh=True)

    print(f"Loaded {len(df)} cleaned NBA games from {CLEAN_DATA_PATH}")
    print(df.head())
