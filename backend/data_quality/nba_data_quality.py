from pathlib import Path

import pandas as pd


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "nba_games.csv"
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
def data_check():
    df = load_nba_games()
    shape = df.shape
    data_type = df.dtypes
    null_val = df.isnull().sum()
    stats = df.summary()
    information = df.info()
    print(f'The same of the data: {shape}')
    print(f'The data type of the col: {data_type}')
    print(f'The null values: {null_val}')
    print(f'The stats of the data: {stats}')
    print(f'Information of the data: {information}')

def clean_data(threshold_ratio=MISSING_VALUE_THRESHOLD_RATIO):
    df = data_check()
    total_rows = len(df)
    missing_value_threshold = total_rows * threshold_ratio
    missing_values = df.isnull().sum()

    columns_to_drop = missing_values[missing_values > missing_value_threshold].index.tolist()
    df = df.drop(columns=columns_to_drop)

    imputed_columns = []
    for column in df.columns:
        if not df[column].isnull().any():
            continue

        if pd.api.types.is_numeric_dtype(df[column]):
            fill_value = df[column].median()
        elif pd.api.types.is_datetime64_any_dtype(df[column]):
            fill_value = df[column].mode(dropna=True).iloc[0]
        else:
            mode_values = df[column].mode(dropna=True)
            fill_value = mode_values.iloc[0] if not mode_values.empty else "Unknown"

        df[column] = df[column].fillna(fill_value)
        imputed_columns.append(column)

    print(f"Missing value threshold: {missing_value_threshold:.0f} rows")
    print(f"Dropped columns with missing values above threshold: {columns_to_drop}")
    print(f"Imputed columns with missing values at or below threshold: {imputed_columns}")
    print(f"Cleaned data shape: {df.shape}")

    return df



if __name__ == "__main__":
    df = load_nba_games()

    print(f"Loaded {len(df)} NBA games from {DATA_PATH}")
    print(df.head())
