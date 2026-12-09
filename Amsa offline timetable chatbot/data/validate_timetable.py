from pathlib import Path

import pandas as pd

csv_path = Path(__file__).resolve().parent / "timetable.csv"

df = pd.read_csv(csv_path)

print(df)
print("\nDataset Shape:", df.shape)

print("\nMissing Values:")
print(df.isnull().sum())

print("\nDuplicate Records:", df.duplicated().sum())