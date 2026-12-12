import glob
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st

from forecast import load_data, category  # reuses your CSV cleaning code

st.set_page_config(page_title="Expense & Goal Planner", page_icon="💰", layout="wide")
st.title("💰 Expense Forecast & Goal Planner")


def money(x):
    return f"${x:,.2f}"


def md(x):
    """Same as money() but safe inside st.write / st.markdown (escapes the $ sign)."""
    return f"\\${x:,.2f}"


# ---------------- Sidebar: goal & settings ----------------
st.sidebar.header("🎯 Your goal")
PRESETS = {"$10,000": 10_000.0, "$100,000": 100_000.0,
           "$1,000,000": 1_000_000.0, "$10,000,000": 10_000_000.0}
preset = st.sidebar.selectbox("Goal size", ["Custom"] + list(PRESETS))
if preset == "Custom":
    goal = st.sidebar.number_input("Goal amount to save ($)", min_value=0.0,
                                   max_value=1_000_000_000.0, value=2000.0,
                                   step=500.0, format="%.2f")
else:
    goal = PRESETS[preset]

starting = st.sidebar.number_input("Already saved toward goal ($)", min_value=0.0,
                                   value=0.0, step=100.0, format="%.2f")
goal_date = st.sidebar.date_input("Reach goal by",
                                  value=date.today() + timedelta(days=180),
                                  min_value=date.today() + timedelta(days=7))

st.sidebar.header("⚙️ Forecast settings")
exclude_first = st.sidebar.checkbox("Ignore first month (partial data)", value=True)

# ---------------- Load data (auto-refreshes when CSVs change) ----------------
@st.cache_data(show_spinner=False)
def get_data(signature):
    return load_data()


files = sorted(glob.glob("*.csv"))
if not files:
    st.error("No CSV files found. Run this from the expense-ai folder: streamlit run app.py")
    st.stop()
signature = tuple((f, os.path.getmtime(f)) for f in files)
data = get_data(signature).copy()
data["month"] = data["date"].dt.to_period("M")

monthly = data.groupby("month").agg(income=("income", "sum"), expense=("expense", "sum"))
current_period = pd.Period(pd.Timestamp.today(), "M")
complete = monthly[monthly.index < current_period]  # drop the month in progress
if exclude_first and len(complete) > 1:
    complete = complete.iloc[1:]
if complete.empty:
    st.error("Not enough complete months of data yet.")
    st.stop()

n_avail = len(complete)
n_avg = int(st.sidebar.number_input("Months to average", min_value=1, max_value=n_avail,
                                    value=min(3, n_avail), step=1))
st.sidebar.caption("Months used: " + ", ".join(str(m) for m in complete.index))

with st.sidebar.expander("🤖 AI advice (gpt-oss) – optional"):
    api_key = st.text_input("API key", value=os.environ.get("API_KEY", ""), type="password")
    base_url = st.text_input("API base URL",
                             value=os.environ.get("API_BASE_URL", "https://api.groq.com/openai/v1"))
    model = st.text_input("Model", value=os.environ.get("MODEL", "openai/gpt-oss-20b"))

# ---------------- Forecast ----------------
recent = complete.tail(n_avg)
avg_exp = recent["expense"].mean()
avg_inc = recent["income"].mean()
y = complete["expense"].values
slope = np.polyfit(range(len(y)), y, 1)[0] if len(y) >= 3 else 0.0
forecasts = [max(avg_exp + 0.5 * slope * k, 0) for k in range(1, 4)]
exp_forecast = float(np.mean(forecasts))
trend = "rising 📈" if slope > 20 else "falling 📉" if slope < -20 else "flat ➡️"

# ---------------- Goal math ----------------
today = date.today()
days_left = max((goal_date - today).days, 1)
months_left = days_left / 30.4375
weeks_left = days_left / 7
to_save = max(goal - starting, 0.0)

need_month = exp_forecast + to_save / months_left
need_week = need_month * 12 / 52
need_year = need_month * 12

# ---------------- Display ----------------
st.subheader(f"To save {money(goal)} by {goal_date:%b %d, %Y}")
period = st.radio("Show the income I need per:", ["Week", "Month", "Year"],
                  horizontal=True, index=1)
headline = {"Week": need_week, "Month": need_month, "Year": need_year}[period]
current_in = {"Week": avg_inc * 12 / 52, "Month": avg_inc, "Year": avg_inc * 12}[period]

c1, c2, c3 = st.columns(3)
c1.metric(f"Income needed per {period.lower()}", money(headline))
c2.metric(f"Your recent income per {period.lower()}", money(current_in))
gap = headline - current_in
c3.metric("Gap", money(abs(gap)), delta=("earn more" if gap > 0 else "on track"),
          delta_color="inverse" if gap > 0 else "normal")

if avg_inc > 0 and need_month / avg_inc >= 3:
    st.warning(f"This goal needs about {need_month / avg_inc:.1f}x your current income "
               f"in the time you gave. Try a later date or a smaller goal.")

net = avg_inc - exp_forecast
if to_save == 0:
    st.success("Goal already reached with your starting savings.")
elif net > 0:
    m = to_save / net
    st.info(f"At your current pace (saving about {md(net)}/month) you would reach this goal "
            f"in about {m:.1f} months ({m / 12:.1f} years).")
else:
    st.info("At your current pace you would not save anything: forecast expenses are at or "
            "above your income.")

a, b, c = st.columns(3)
a.metric("Needed per week", money(need_week))
b.metric("Needed per month", money(need_month))
c.metric("Needed per year", money(need_year))

st.divider()
st.subheader("📊 Expense forecast")
st.write(f"Expenses are **{trend}** (about {md(slope)} per month). "
         f"Forecast average for the next 3 months: **{md(exp_forecast)}/month** "
         f"(about {md(exp_forecast * 12 / 52)}/week).")

n = len(complete)
future = [str(complete.index[-1] + k) for k in range(1, 4)]
chart = pd.DataFrame({
    "Actual": list(complete["expense"].values) + [np.nan] * 3,
    "Forecast": [np.nan] * (n - 1) + [complete["expense"].iloc[-1]] + forecasts,
}, index=[str(m) for m in complete.index] + future)
st.line_chart(chart)

left, right = st.columns(2)
with left:
    st.markdown("**Income vs expenses by month**")
    mc = monthly[["income", "expense"]].copy()
    mc.index = mc.index.astype(str)
    st.bar_chart(mc)
with right:
    st.markdown("**Average monthly spending by category**")
    exp = data[(data["expense"] > 0) & (data["month"].isin(complete.index))].copy()
    exp["category"] = exp["reason"].map(category)
    cats = (exp.groupby("category")["expense"].sum() / len(complete)).sort_values(ascending=False)
    st.bar_chart(cats)

with st.expander("See all transactions"):
    st.dataframe(data.sort_values("date").drop(columns="month"), use_container_width=True)

# ---------------- AI advice ----------------
st.divider()
st.subheader("🤖 AI advice")
if st.button("Get AI advice (gpt-oss)"):
    if not api_key:
        st.warning("Add your API key in the sidebar first.")
    else:
        summary = (f"Average monthly income ${avg_inc:.0f}. Forecast monthly expenses "
                   f"${exp_forecast:.0f} (trend {trend}). Spending by category per month: "
                   f"{cats.round(0).to_dict()}. Goal: save ${goal:.0f} in {months_left:.1f} months, "
                   f"which needs ${need_month:.0f} income per month (${need_week:.0f} per week). "
                   f"Explain and give advice.")
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key, base_url=base_url)
            with st.spinner("Thinking..."):
                r = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are a friendly personal finance "
                         "coach for a student. Explain the numbers briefly and give 3 practical tips."},
                        {"role": "user", "content": summary},
                    ])
            st.markdown(r.choices[0].message.content.replace("$", "\\$"))
        except Exception as e:
            st.error(f"AI request failed: {e}")


# ---------------- Chat with your finances ----------------
from chat_tools import FinanceTools, chat_turn

st.divider()
st.subheader("💬 Chat with your finances")
st.caption('Try: "How much did I spend on food in October?", "What if I cut Other by 30%?", '
           '"How much do I need to earn per week for my goal?"')

share_desc = st.sidebar.checkbox("Let chat see transaction descriptions", value=False,
                                 help="Off: the AI only gets totals. On: it can also see up to 15 "
                                      "matching transactions (date, amount, reason) when you search.")

finance_tools = FinanceTools(
    data=data, complete_months=list(complete.index), avg_income=avg_inc,
    exp_forecast=exp_forecast, slope=slope, goal=goal, starting=starting,
    goal_date=goal_date, share_descriptions=share_desc)

if "chat" not in st.session_state:
    st.session_state.chat = []

for m in st.session_state.chat:
    with st.chat_message(m["role"]):
        st.markdown(m["content"].replace("$", "\\$"))

if st.session_state.chat and st.button("Clear chat"):
    st.session_state.chat = []
    st.rerun()

question = st.chat_input("Ask about your spending, goal, or a what-if...")
if question:
    if not api_key:
        st.warning("Add your API key in the sidebar first.")
    else:
        with st.chat_message("user"):
            st.markdown(question.replace("$", "\\$"))
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key, base_url=base_url)
            history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat]
            with st.spinner("Calculating..."):
                answer, used = chat_turn(client, model, history, question, finance_tools)
            st.session_state.chat += [{"role": "user", "content": question},
                                      {"role": "assistant", "content": answer, "tools": used}]
            st.rerun()
        except Exception as e:
            st.error(f"Chat failed: {e}")