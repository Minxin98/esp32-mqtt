"""CSV 紀錄與統計。"""
import csv
from datetime import datetime
from pathlib import Path

CSV_PATH = Path("data/readings.csv")
FIELDS = ["time", "t", "h", "state"]


def save_reading(reading, path=CSV_PATH):
    """將一筆讀數附加到 CSV，回傳是否成功。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            if is_new:
                writer.writeheader()
            writer.writerow(reading)
        return True
    except OSError as error:
        print(f"寫入失敗（CSV 是否被 Excel 開著？）：{error}")
        return False


def daily_stats(path=CSV_PATH, day=None):
    """回傳指定日期的濕度最小、最大、平均；沒有資料回傳 None。"""
    day = day or datetime.now().strftime("%Y-%m-%d")
    values = []
    try:
        with open(path, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                if row["time"].startswith(day) and row["h"]:
                    values.append(float(row["h"]))
    except (OSError, ValueError, KeyError) as error:
        print(f"讀取紀錄失敗：{error}")
    if not values:
        return None
    return {"min": min(values), "max": max(values), "avg": sum(values) / len(values)}
