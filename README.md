Expense Forecast & Goal Planner

A small Streamlit app that reads your monthly expense CSVs, forecasts your future spending, and tells you how much you need to earn per week, month, or year to reach a savings goal. An optional AI step (gpt-oss-20b) explains the numbers in plain language.

Privacy: this repository contains no personal financial data. You run it on your own CSV files, and they stay on your computer (they are listed in .gitignore).

What it does
Reads one CSV per month and cleans messy dates and amounts (US$100.00, July 1, 11/1/26, ...)
Forecasts monthly expenses (average of recent months plus a small trend)
Lets you pick a goal (preset or custom), a deadline, and shows the income needed per week / month / year
Shows charts: expense forecast, income vs expenses, spending by category
Re-reads your CSVs every time they change, so new months are included automatically
Optional: AI advice from openai/gpt-oss-20b through Groq

Which parts use AI? The forecast and goal math use plain statistics, with no AI and no internet. Only the "Get AI advice" button calls the model, and it sends only totals and categories, never raw transactions.

Project files
expense-ai/
├── app.py            # Streamlit web app
├── forecast.py       # CSV cleaning + forecast logic (also runs on its own in the terminal)
├── requirements.txt
├── .gitignore
└── (your CSV files go here, one per month)
Setup

You need Python 3.10 or newer and git.

1. Clone the repo
bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
2. Create a virtual environment and install packages

macOS / Linux

bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

Windows (PowerShell)

powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
3. Add your own expense data

Put one CSV file per month in the project folder (next to app.py).

The month name must be in the file name: January.csv, July-Table 1.csv, September - expenses.csv, ...
Each file needs these columns (names are not case-sensitive):
Date	In	Out	Reason
July 1		US$335.00	Room rent
July 2	US$637.30		Salary
07/03		47.69	Groceries
In = money received, Out = money spent, Reason = short description (used for the category chart).
Amounts can be 100, 100.00, or US$100.00. Dates can be July 1, 07/03, or 07/03/2026.
Exporting from Apple Numbers: File → Export To → CSV. From Excel or Google Sheets: Save as / Download as CSV.

The year is set by YEAR = 2026 near the top of forecast.py. Change it to the year of your data.

4. Run the app
bash
python -m streamlit run app.py

Your browser opens at http://localhost:8501. In the sidebar, choose your goal, deadline, and how many months to average. Use the Week / Month / Year switch to see the income you need.

To check your data without the web app:

bash
python forecast.py
Optional: AI advice with gpt-oss-20b

The AI step needs a free API key. Without one, everything else still works.

Create an account at https://console.groq.com and make a key at https://console.groq.com/keys. Check Groq's current free-tier limits and terms.
Give the key to the app, either:
In the terminal (before starting the app):

macOS / Linux

bash
export API_KEY="gsk_your_key_here"

Windows (PowerShell)

powershell
$env:API_KEY="gsk_your_key_here"
Or in the app: open AI advice (gpt-oss) in the sidebar and paste the key.
Click Get AI advice (gpt-oss) at the bottom of the page.

Defaults: provider Groq (https://api.groq.com/openai/v1), model openai/gpt-oss-20b. Change them in the sidebar, or with the API_BASE_URL and MODEL environment variables (for example openai/gpt-oss-120b, if your provider offers it).

Never commit your API key. Don't paste it into any file in this repo.

How the numbers are calculated
Forecast: the average of your last N complete months (default 3), plus half of the straight-line trend. The current month and a partial first month are left out.
Income needed per month = forecast monthly expenses + (goal − already saved) ÷ months left
Per week = monthly × 12 ÷ 52, per year = monthly × 12

This is a simple estimate. A few months of data is not enough for precise predictions, so treat the results as a guide. The AI text can also be wrong, so trust the calculated numbers over its sentences.

Troubleshooting
Problem	Fix
No CSV files found	Run the app from the project folder and put the CSVs next to app.py
A month is missing	The file name must contain the month name (July, Aug, ...) in English
Segmentation fault on an older Mac	The pyarrow build doesn't match your system. Try pip install --force-reinstall --no-deps "pyarrow==14.0.2", or use a conda environment: conda install -c conda-forge pyarrow pandas numpy streamlit
$ signs show as garbled text	Escape them (\$) in text passed to st.markdown / st.write
AI error 401	Wrong or missing key; copy it again with no spaces
AI error 403 or 429	Network block or free-tier rate limit; wait a minute and retry
Limitations
The category chart uses simple keyword rules in forecast.py (category()); edit them to match your spending.
Only English month names in file names are recognized.
Not financial advice.