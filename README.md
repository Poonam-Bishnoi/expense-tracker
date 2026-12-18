# Expense Tracker

A Python expense tracker with a command-line version (main.py) and a Streamlit web app (app.py).

Live demo: https://expense-tracker-epy7kriakamarfpm5rn9u5.streamlit.app/

## Features
- Sign up and login, so every user sees only their own expenses
- Password recovery using a recovery code shown at sign up
- Passwords are stored as salted hashes, not plain text
- Add expenses with name, category, amount and date
- The add form clears automatically after saving
- Edit or delete expenses in an editable table
- Dashboard with total spent, this month's spending, and charts by category and by month
- Export your expenses as Excel (.xlsx) or CSV

## How to run

Web app:
1. Install the requirements: `pip install -r requirements.txt`
2. Create a `.streamlit/secrets.toml` file with your own database connection string: `DB_URL = "your-postgres-connection-string"`
3. Start the app: `streamlit run app.py`

Command-line version: `python main.py`

## Tech
Python, Streamlit, Supabase (PostgreSQL), psycopg2, pandas, openpyxl

## Data storage
User accounts and expenses are stored permanently in a Supabase (PostgreSQL) database, so data stays safe across app restarts and redeploys. The database connection string is kept in Streamlit secrets and is not part of this repository.

## Next steps
- Email-based password reset
- Monthly budget alerts
- Search and filter expenses
- Category pie chart
