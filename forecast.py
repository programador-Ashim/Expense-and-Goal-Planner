import calendar
import glob
import os
import re
from datetime import date

import numpy as np
import pandas as pd

# ================= SETTINGS (edit these) =================
YEAR = 2026
GOAL_AMOUNT = 2000              # how much you want to save
GOAL_DATE = date(2027, 6, 30)   # by when
STARTING_SAVINGS = 0            # what you already have saved toward the goal
MONTHS_FOR_AVERAGE = 3          # how many recent full months to base the forecast on
EXCLUDE_FIRST_MONTH = True      # June data starts on the 11th, so it is partial
# =========================================================

MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july",
               "august", "september", "october", "november", "december"]


def month_from_filename(name):
    low = name.lower()
    for i, m in enumerate(MONTH_NAMES, 1):
        if m in low:
            return i
    return None


def money(x):
    if pd.isna(x):
        return 0.0
    s = re.sub(r"[^0-9.\-]", "", str(x))
    return float(s) if s not in ("", ".", "-") else 0.0


def day_from(s):
    s = str(s).strip()
    if "/" in s:                      # 08/04/2026, 11/1/26, 12/04 -> month/day
        return int(re.sub(r"\D", "", s.split("/")[1]) or 1)
    nums = re.findall(r"\d+", s)      # "July 1" -> 1
    return int(nums[-1]) if nums else 1


def category(reason):
    r = str(reason).lower()
    rules = {
        "Rent": ["rent"],
        "University": ["uni", "fee", "tuition"],
        "Food/Groceries": ["walmart", "food", "grocery", "breakfast", "lunch", "dinner"],
        "Transport": ["bus", "uber", "taxi", "gas", "fare"],
        "Phone/Bills": ["mobile", "phone", "internet", "bill"],
    }
    for cat, words in rules.items():
        if any(w in r for w in words):
            return cat
    return "Other"


def load_data():
    frames = []
    for f in sorted(glob.glob("*.csv")):
        month = month_from_filename(f)
        if month is None:
            print("Skipping (no month name in file name):", f)
            continue
        df = pd.read_csv(f)
        df.columns = [str(c).strip().lower() for c in df.columns]
        df = df[[c for c in df.columns if c in ("date", "in", "out", "reason")]]
        df = df.dropna(subset=["date"])
        out = pd.DataFrame()
        # Month comes from the FILE NAME, day from the Date column; year is fixed.
        # This avoids the messy date formats and typos like 2024.
        out["date"] = [
            pd.Timestamp(YEAR, month, min(day_from(d), calendar.monthrange(YEAR, month)[1]))
            for d in df["date"]
        ]
        out["income"] = df["in"].map(money) if "in" in df else 0.0
        out["expense"] = df["out"].map(money) if "out" in df else 0.0
        out["reason"] = df["reason"] if "reason" in df else ""
        frames.append(out)
    data = pd.concat(frames, ignore_index=True)
    return data[(data["income"] > 0) | (data["expense"] > 0)]


def ask_ai(summary):
    key = os.environ.get("API_KEY")
    if not key:
        print("\n(AI explanation skipped: no API_KEY set)")
        return
    try:
        from openai import OpenAI
        client = OpenAI(
            api_key=key,
            base_url=os.environ.get("API_BASE_URL", "https://api.groq.com/openai/v1"),
        )
        r = client.chat.completions.create(
            model=os.environ.get("MODEL", "openai/gpt-oss-20b"),
            messages=[
                {"role": "system",
                 "content": "You are a friendly personal finance coach for a student. "
                            "Explain the numbers briefly and give 3 practical tips."},
                {"role": "user", "content": summary},
            ],
        )
        print("\n=== AI advice (gpt-oss) ===")
        print(r.choices[0].message.content)
    except Exception as e:
        print("\nAI step failed:", e)


def main():
    data = load_data()
    data["month"] = data["date"].dt.to_period("M")
    monthly = data.groupby("month").agg(income=("income", "sum"), expense=("expense", "sum"))
    monthly["net"] = monthly["income"] - monthly["expense"]

    print("=== Monthly totals (all data) ===")
    print(monthly.round(2).to_string())

    # Use only complete months for training
    current = pd.Period(pd.Timestamp.today(), "M")
    complete = monthly[monthly.index < current]       # drop the month in progress
    if EXCLUDE_FIRST_MONTH and len(complete) > 1:
        complete = complete.iloc[1:]                  # drop partial first month
    print("\nMonths used for forecasting:", ", ".join(str(m) for m in complete.index))

    recent = complete.tail(MONTHS_FOR_AVERAGE)
    avg_exp = recent["expense"].mean()
    avg_inc = recent["income"].mean()

    # Trend: slope of expenses across the complete months (dampened by half)
    y = complete["expense"].values
    slope = np.polyfit(range(len(y)), y, 1)[0] if len(y) >= 3 else 0.0

    print("\n=== Expense forecast ===")
    forecasts = []
    for k in range(1, 4):
        f = max(avg_exp + 0.5 * slope * k, 0)
        forecasts.append(f)
        print(f"Month +{k}: ${f:,.2f}")
    trend = "rising" if slope > 20 else "falling" if slope < -20 else "flat"
    print(f"Trend: {trend} (about ${slope:,.0f} per month)")

    # Category breakdown (expenses only, complete months)
    exp = data[(data["expense"] > 0) & (data["month"].isin(complete.index))].copy()
    exp["category"] = exp["reason"].map(category)
    cats = (exp.groupby("category")["expense"].sum() / len(complete)).sort_values(ascending=False)
    print("\n=== Average monthly spending by category ===")
    print(cats.round(2).to_string())

    # Goal math
    today = date.today()
    months_left = max((GOAL_DATE.year - today.year) * 12 + GOAL_DATE.month - today.month, 1)
    weeks_left = max((GOAL_DATE - today).days / 7, 1)
    to_save = max(GOAL_AMOUNT - STARTING_SAVINGS, 0)
    exp_forecast = float(np.mean(forecasts))
    need_month = exp_forecast + to_save / months_left
    need_week = need_month * 12 / 52
    need_year = need_month * 12

    print("\n=== Goal plan ===")
    print(f"Goal: save ${GOAL_AMOUNT:,.0f} by {GOAL_DATE} ({months_left} months left)")
    print(f"Your recent average income:  ${avg_inc:,.2f} / month")
    print(f"To reach the goal, earn about: ${need_month:,.2f} / month")
    print(f"                               ${need_week:,.2f} / week")
    print(f"                               ${need_year:,.2f} / year")
    gap = need_month - avg_inc
    status = f"${gap:,.2f} MORE per month than now" if gap > 0 else "you are already on track"
    print("Gap vs. now:", status)

    summary = (
        f"Average monthly income ${avg_inc:.0f}. Forecast monthly expenses ${exp_forecast:.0f} "
        f"(trend {trend}). Spending by category per month: {cats.round(0).to_dict()}. "
        f"Goal: save ${GOAL_AMOUNT} in {months_left} months, which needs ${need_month:.0f} "
        f"income per month (${need_week:.0f} per week). Explain and give advice."
    )
    ask_ai(summary)


if __name__ == "__main__":
    main()