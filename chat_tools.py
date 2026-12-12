"""Tools the AI can call to answer questions about your finances.

The AI never does the math itself: it asks one of these functions, the function
computes the exact number from your data, and the AI explains the result.
"""
import calendar
import json
import re
from datetime import date

import pandas as pd

from forecast import category  # same keyword rules used by the charts

MONTH_LOOKUP = {}
for _i in range(1, 13):
    MONTH_LOOKUP[calendar.month_name[_i].lower()] = _i
    MONTH_LOOKUP[calendar.month_abbr[_i].lower()] = _i
MONTH_LOOKUP["sept"] = 9


class FinanceTools:
    def __init__(self, data, complete_months, avg_income, exp_forecast, slope,
                 goal, starting, goal_date, share_descriptions=False):
        self.df = data.copy()
        self.df["month"] = self.df["date"].dt.to_period("M")
        self.df["category"] = self.df["reason"].map(category)
        self.complete = list(complete_months)
        self.avg_income = float(avg_income)
        self.exp_forecast = float(exp_forecast)
        self.slope = float(slope)
        self.goal = float(goal)
        self.starting = float(starting)
        self.goal_date = goal_date
        self.share = share_descriptions
        self.year = int(self.df["date"].dt.year.mode()[0])

    # ---------- helpers ----------
    def _month(self, m):
        if m in (None, "", "all"):
            return None
        s = str(m).strip().lower()
        if re.fullmatch(r"\d{4}-\d{1,2}", s):
            y, mo = s.split("-")
            return pd.Period(year=int(y), month=int(mo), freq="M")
        if s in MONTH_LOOKUP:
            return pd.Period(year=self.year, month=MONTH_LOOKUP[s], freq="M")
        raise ValueError(f"Unknown month '{m}'. Use a month name like 'October' or 'YYYY-MM'.")

    def _cat_avg(self):
        """Average monthly spending per category over the complete months."""
        d = self.df[(self.df["expense"] > 0) & (self.df["month"].isin(self.complete))]
        return (d.groupby("category")["expense"].sum() / max(len(self.complete), 1))

    @staticmethod
    def _r(x):
        return round(float(x), 2)

    # ---------- tools ----------
    def get_monthly_summary(self, month=None):
        p = self._month(month)
        g = self.df.groupby("month").agg(income=("income", "sum"), expense=("expense", "sum"))
        if p is not None:
            if p not in g.index:
                return {"error": f"No data for {p}.", "months_with_data": [str(x) for x in g.index]}
            g = g.loc[[p]]
        rows = [{"month": str(i), "income": self._r(r.income), "expenses": self._r(r.expense),
                 "net": self._r(r.income - r.expense), "complete_month": i in self.complete}
                for i, r in g.iterrows()]
        return {"months": rows}

    def spending_by_category(self, month=None):
        p = self._month(month)
        if p is None:
            s = self._cat_avg().sort_values(ascending=False)
            return {"scope": "average per complete month", "months_used": [str(m) for m in self.complete],
                    "by_category": {k: self._r(v) for k, v in s.items()},
                    "total": self._r(s.sum())}
        d = self.df[(self.df["expense"] > 0) & (self.df["month"] == p)]
        if d.empty:
            return {"error": f"No expenses found for {p}."}
        s = d.groupby("category")["expense"].sum().sort_values(ascending=False)
        return {"scope": str(p), "by_category": {k: self._r(v) for k, v in s.items()},
                "total": self._r(s.sum()),
                "note": "" if p in self.complete else "This month is partial or in progress."}

    def search_transactions(self, keyword, month=None):
        p = self._month(month)
        d = self.df[self.df["expense"] + self.df["income"] > 0]
        if p is not None:
            d = d[d["month"] == p]
        hit = d[d["reason"].astype(str).str.contains(str(keyword), case=False, regex=False)]
        out = {"keyword": keyword, "month": str(p) if p is not None else "all months",
               "matches": int(len(hit)),
               "total_spent": self._r(hit["expense"].sum()),
               "total_received": self._r(hit["income"].sum())}
        if self.share and len(hit):
            out["transactions"] = [
                {"date": str(r.date.date()), "spent": self._r(r.expense),
                 "received": self._r(r.income), "reason": str(r.reason)}
                for r in hit.sort_values("date").head(15).itertuples()]
        elif len(hit):
            out["note"] = "Transaction descriptions are hidden by the user's privacy setting; only totals are available."
        return out

    def forecast_summary(self):
        return {"avg_monthly_income_recent": self._r(self.avg_income),
                "forecast_monthly_expenses": self._r(self.exp_forecast),
                "forecast_monthly_net": self._r(self.avg_income - self.exp_forecast),
                "expense_trend_per_month": self._r(self.slope),
                "months_used": [str(m) for m in self.complete]}

    def goal_plan(self, goal_amount=None, deadline=None, already_saved=None):
        goal = self.goal if goal_amount is None else float(goal_amount)
        saved = self.starting if already_saved is None else float(already_saved)
        dl = self.goal_date if not deadline else date.fromisoformat(str(deadline))
        days = max((dl - date.today()).days, 1)
        months = days / 30.4375
        to_save = max(goal - saved, 0.0)
        need_m = self.exp_forecast + to_save / months
        net = self.avg_income - self.exp_forecast
        out = {"goal": self._r(goal), "already_saved": self._r(saved), "deadline": str(dl),
               "months_left": round(months, 1),
               "income_needed_per_month": self._r(need_m),
               "income_needed_per_week": self._r(need_m * 12 / 52),
               "income_needed_per_year": self._r(need_m * 12),
               "recent_income_per_month": self._r(self.avg_income),
               "extra_income_needed_per_month": self._r(max(need_m - self.avg_income, 0))}
        if to_save == 0:
            out["at_current_pace"] = "Goal already reached."
        elif net > 0:
            out["at_current_pace"] = f"about {to_save / net:.1f} months at current savings of {net:.2f} per month"
        else:
            out["at_current_pace"] = "never: forecast expenses are at or above income"
        return out

    def what_if(self, category=None, cut_percent=0, extra_monthly_income=0):
        cut_percent = float(cut_percent or 0)
        extra = float(extra_monthly_income or 0)
        avg = self._cat_avg()
        saving = 0.0
        if category and cut_percent:
            match = [c for c in avg.index if c.lower() == str(category).lower()]
            if not match:
                return {"error": f"Unknown category '{category}'.", "categories": list(avg.index)}
            saving = float(avg[match[0]]) * cut_percent / 100
        new_exp = self.exp_forecast - saving
        new_inc = self.avg_income + extra
        new_net = new_inc - new_exp
        to_save = max(self.goal - self.starting, 0.0)
        out = {"category_cut": category, "cut_percent": cut_percent,
               "monthly_saving_from_cut": self._r(saving),
               "extra_monthly_income": self._r(extra),
               "new_monthly_expenses": self._r(new_exp),
               "new_monthly_income": self._r(new_inc),
               "new_monthly_net_savings": self._r(new_net),
               "goal": self._r(self.goal)}
        out["months_to_reach_goal"] = round(to_save / new_net, 1) if new_net > 0 and to_save else (
            0 if to_save == 0 else "never at this pace")
        return out

    # ---------- dispatcher ----------
    def call(self, name, args):
        fn = {"get_monthly_summary": self.get_monthly_summary,
              "spending_by_category": self.spending_by_category,
              "search_transactions": self.search_transactions,
              "forecast_summary": self.forecast_summary,
              "goal_plan": self.goal_plan,
              "what_if": self.what_if}.get(name)
        if fn is None:
            return json.dumps({"error": f"Unknown tool {name}"})
        try:
            return json.dumps(fn(**(args or {})), default=str)
        except Exception as e:  # return the problem to the model instead of crashing the app
            return json.dumps({"error": f"{type(e).__name__}: {e}"})


def _tool(name, desc, props=None, required=None):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props or {}, "required": required or []}}}


MONTH_P = {"type": "string", "description": "Month name like 'October' or 'YYYY-MM'. Omit for all months."}

TOOL_SCHEMAS = [
    _tool("get_monthly_summary", "Income, expenses and net for one month or all months.", {"month": MONTH_P}),
    _tool("spending_by_category",
          "Spending per category (Rent, University, Food/Groceries, Transport, Phone/Bills, Other) for one "
          "month, or the average per complete month if no month is given.", {"month": MONTH_P}),
    _tool("search_transactions",
          "Find transactions whose description contains a keyword (e.g. 'walmart', 'rent') and total them.",
          {"keyword": {"type": "string"}, "month": MONTH_P}, ["keyword"]),
    _tool("forecast_summary", "Forecast of monthly expenses, recent average income and the expense trend."),
    _tool("goal_plan",
          "Income needed per week/month/year to reach a savings goal. With no arguments it uses the goal "
          "currently selected in the app.",
          {"goal_amount": {"type": "number", "description": "Savings goal in dollars."},
           "deadline": {"type": "string", "description": "YYYY-MM-DD"},
           "already_saved": {"type": "number"}}),
    _tool("what_if",
          "Scenario: cut a spending category by a percent and/or earn extra income, and see the new monthly "
          "savings and months to reach the current goal.",
          {"category": {"type": "string",
                        "description": "Rent, University, Food/Groceries, Transport, Phone/Bills or Other"},
           "cut_percent": {"type": "number", "description": "0-100"},
           "extra_monthly_income": {"type": "number"}}),
]

SYSTEM_PROMPT = (
    "You are a personal finance assistant for a student, answering from the user's own expense data. "
    "Rules: (1) Always call a tool to get numbers; never calculate, estimate or invent amounts yourself. "
    "(2) If a tool returns an error or no data, say so plainly. (3) Currency is US dollars. "
    "(4) The category 'Other' means transactions the app could not classify, not a specific kind of spending. "
    "(5) A month marked incomplete is partial. (6) Keep answers short and clear, and mention which month "
    "or period the numbers cover. Today's date is {today}."
)


def chat_turn(client, model, history, question, tools, max_steps=6):
    """Run one question through the model, letting it call tools. Returns (answer, tools_used)."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT.format(today=date.today())}]
    messages += history[-8:]  # recent text-only history
    messages.append({"role": "user", "content": question})
    used = []
    for _ in range(max_steps):
        r = client.chat.completions.create(model=model, messages=messages, tools=TOOL_SCHEMAS,
                                           tool_choice="auto", temperature=0.2)
        msg = r.choices[0].message
        if not msg.tool_calls:
            return (msg.content or "").strip(), used
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [{"id": tc.id, "type": "function",
                                         "function": {"name": tc.function.name,
                                                      "arguments": tc.function.arguments or "{}"}}
                                        for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            used.append(f"{tc.function.name}({', '.join(f'{k}={v}' for k, v in args.items())})")
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": tools.call(tc.function.name, args)})
    return "I couldn't finish that question. Try asking it more simply.", used