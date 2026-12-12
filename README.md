# Expense Forecast & Goal Planner

A small Streamlit app that reads your monthly expense CSVs, forecasts your future spending, and tells you
**how much you need to earn per week, month, or year** to reach a savings goal. An optional AI model
(`gpt-oss-20b`) explains the numbers and lets you **chat with your finances** in plain English.

> **Privacy:** this repository contains **no personal financial data**. You run it on your own CSV files,
> and they stay on your computer (they are listed in `.gitignore`).

## What it does

- Reads one CSV per month and cleans messy dates and amounts (`US$100.00`, `July 1`, `11/1/26`, ...)
- Forecasts monthly expenses (average of recent months plus a small trend)
- Lets you pick a goal (preset or custom), a deadline, and shows the income needed **per week / month / year**
- Shows charts: expense forecast, income vs expenses, spending by category
- Re-reads your CSVs every time they change, so new months are included automatically
- **AI advice** (optional): a written explanation and tips from `openai/gpt-oss-20b` through Groq
- **Chat with your finances** (optional): ask questions like *"How much did I spend on food in October?"*
  or *"What if I cut Other by 30%?"* and get answers based on your real numbers

**Which parts use AI?**

| Part | Uses AI? |
|---|---|
| Forecast, goal math, charts | No. Plain statistics, runs on your computer, no internet |
| "Get AI advice" button | Yes. The model explains a short summary of your totals |
| Chat box | Yes, but the model never does the math. It calls Python functions that calculate from your data, then explains the result |

## Project files

```
expense-ai/
├── app.py            # Streamlit web app (page, charts, AI advice, chat box)
├── forecast.py       # CSV cleaning, categories and forecast logic (also runs alone in the terminal)
├── chat_tools.py     # The functions the chat AI can call (spending, goal plan, what-if, ...)
├── requirements.txt
├── .gitignore
└── (your CSV files go here, one per month)
```

`app.py` imports from `forecast.py` and `chat_tools.py`, so keep all three files in the same folder.

## Setup

You need **Python 3.10 or newer** and `git`.

### 1. Clone the repo

```bash
git clone https://github.com/programador-Ashim/Expense-and-Goal-Planner.git
cd Expense-and-Goal-Planner
```

### 2. Create a virtual environment and install packages

**macOS / Linux**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Add your own expense data

Put **one CSV file per month** in the project folder (next to `app.py`).

- The **month name must be in the file name**: `January.csv`, `July-Table 1.csv`, `September - expenses.csv`, ...
- Each file needs these columns (names are not case-sensitive):

| Date | In | Out | Reason |
|---|---|---|---|
| July 1 | | US$335.00 | Room rent |
| July 2 | US$637.30 | | Salary |
| 07/03 | | 47.69 | Groceries |

- `In` = money received, `Out` = money spent, `Reason` = short description (used for categories and search).
- Amounts can be `100`, `100.00`, or `US$100.00`. Dates can be `July 1`, `07/03`, or `07/03/2026`.
- Exporting from Apple Numbers: **File → Export To → CSV**. From Excel or Google Sheets: **Save as / Download as CSV**.

> The year is set by `YEAR = 2026` near the top of `forecast.py`. Change it to the year of your data.

### 4. Run the app

```bash
python -m streamlit run app.py
```

Your browser opens at <http://localhost:8501>. In the sidebar, choose your goal, deadline, and how many
months to average. Use the **Week / Month / Year** switch to see the income you need.

To check your data without the web app:

```bash
python forecast.py
```

## Optional: AI advice and chat (gpt-oss-20b)

These features need a free API key. Without one, everything else still works.

1. Create an account at <https://console.groq.com> and make a key at <https://console.groq.com/keys>.
   Check Groq's current free-tier limits and terms.
2. Give the key to the app, either:
   - **In the terminal** (before starting the app, in the same window):

     macOS / Linux
     ```bash
     export API_KEY="gsk_your_key_here"
     ```
     Windows (PowerShell)
     ```powershell
     $env:API_KEY="gsk_your_key_here"
     ```
   - **Or in the app:** open *AI advice (gpt-oss)* in the sidebar and paste the key.

Defaults: provider Groq (`https://api.groq.com/openai/v1`), model `openai/gpt-oss-20b`.
Change them in the sidebar, or with the `API_BASE_URL` and `MODEL` environment variables
(for example `openai/gpt-oss-120b`, if your provider offers it). Any OpenAI-compatible API should work
if it supports tool calling.

**Never commit your API key.** Don't paste it into any file in this repo.

### AI advice

Click **Get AI advice (gpt-oss)** near the bottom of the page. It sends a short summary (average income,
forecast expenses, category totals, your goal) and shows the model's explanation and tips.

### Chat with your finances

Use the chat box at the bottom of the page. Example questions:

- How much did I earn in October?
- How much did I spend on food in October?
- How much did I spend at Walmart in total?
- What if I cut Other by 30%?
- How much do I need to earn per week for my goal?
- What if I earn $300 more per month?

How it works: the model picks one of the functions in `chat_tools.py`, your computer runs it on your data,
and the model writes the answer from the exact result. The functions are:

| Function | What it answers |
|---|---|
| `get_monthly_summary` | Income, expenses and net for one month or all months |
| `spending_by_category` | Spending per category for a month, or the monthly average |
| `search_transactions` | Finds and totals transactions by keyword (e.g. "walmart") |
| `forecast_summary` | Forecast expenses, recent income and the expense trend |
| `goal_plan` | Income needed per week / month / year for a goal and deadline |
| `what_if` | Effect of cutting a category or earning extra on savings and time to goal |

**What gets sent to the AI provider**

| Feature | Data sent |
|---|---|
| AI advice | Totals and category amounts, never raw transactions |
| Chat (default) | Your question and the results of the functions it calls (amounts and totals) |
| Chat with *"Let chat see transaction descriptions"* ticked in the sidebar | Also up to 15 matching transactions (date, amount, reason) when you search by keyword |

Leave the sidebar checkbox off if you don't want descriptions to leave your computer.
Sending a chat message reruns the page, so text under the AI advice button disappears until you click it again.

## How the numbers are calculated

- **Forecast:** the average of your last N complete months (default 3), plus half of the straight-line trend.
  The current month and a partial first month are left out.
- **Income needed per month** = forecast monthly expenses + (goal − already saved) ÷ months left
- **Per week** = monthly × 12 ÷ 52, **per year** = monthly × 12

This is a simple estimate. A few months of data is not enough for precise predictions, so treat the results
as a guide. The AI can misread a question or word things badly, so trust the calculated numbers over its sentences.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No CSV files found` | Run the app from the project folder and put the CSVs next to `app.py` |
| A month is missing | The file name must contain the month name (`July`, `Aug`, ...) in English |
| No chat box on the page | `app.py` is missing the chat section at the end, or an old copy is running. Use the latest `app.py`, stop the app with Ctrl + C and start it again |
| `ImportError: cannot import name 'FinanceTools' ... circular import` | `chat_tools.py` contains the wrong code (an import of itself). Replace it with the correct `chat_tools.py` and delete the `__pycache__` folder |
| `ModuleNotFoundError: chat_tools` | `chat_tools.py` is not in the same folder as `app.py` |
| `Segmentation fault` on an older Mac | The `pyarrow` build doesn't match your system. Try `pip install --force-reinstall --no-deps "pyarrow==14.0.2"`, or use a conda environment: `conda install -c conda-forge pyarrow pandas numpy streamlit` |
| The wrong `streamlit` starts | Run it as `python -m streamlit run app.py` with the venv active (`conda deactivate` first if you use conda) |
| `$` signs show as garbled math text | Use the latest `app.py`, which escapes them (`\$`) before showing text |
| "Add your API key in the sidebar first" | Run `export API_KEY=...` in the same terminal window before starting the app, or paste the key in the sidebar |
| AI error `401` | Wrong or missing key; copy it again with no spaces |
| AI error `403` or `429` | Network block or free-tier rate limit; wait a minute and retry |
| "Chat failed: ..." | The provider or model name may not support tool calling. Check the model and base URL in the sidebar |

## Limitations

- The category chart and chat use simple keyword rules in `forecast.py` (`category()`); edit them to match your spending.
  The category **Other** means transactions the rules didn't recognize, not a specific kind of spending.
- Only English month names in file names are recognized.
- The chat is only as accurate as the question the model understands. Check important answers against the charts.
- Not financial advice.