from datetime import datetime
import requests
import pandas as pd
import time

API_KEY = "18xr/T9OWtLMkGlVOnRSFLJQW61ouS3RiCvOjSZA0EQ/dRtSDzkxvMvHys+CGBb4"

headers = {
    "Authorization": f"Bearer {API_KEY}"
}

base_url = "https://api.collegefootballdata.com/games"

all_games = []

current_year = datetime.now().year

# Last 3 completed/current seasons
years = [
    current_year - 3,
    current_year - 2,
    current_year - 1
]

for year in years:

    params = {
        "year": year
    }

    response = requests.get(
        base_url,
        headers=headers,
        params=params
    )

    print(f"Fetching {year}... Status: {response.status_code}")

    data = response.json()

    all_games.extend(data)

    # avoid rate limits
    time.sleep(1)

# Convert to dataframe
df = pd.DataFrame(all_games)

print(df.head())

# Save locally
df.to_csv("college_football_3years.csv", index=False)

print(f"Total games: {len(df)}")