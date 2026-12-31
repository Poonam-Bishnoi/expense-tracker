# Expense Tracker

A Python expense tracker with a command-line version (`main.py`) and a multi-user Streamlit web app (`app.py`) backed by a Supabase PostgreSQL database.

**Live demo:** https://expense-tracker-epy7kriakamarfpm5rn9u5.streamlit.app/

## Features
- Sign up and login, so every user sees only their own data
- Password recovery using a recovery code shown at sign up
- Passwords are stored as salted hashes, not plain text
- Add expenses with name, category, amount and date
- Edit or delete expenses in an editable table
- Search and filter your records
- Income tracking with a monthly savings and savings-rate summary
- Monthly and category-wise budgets
- Dashboard with total spent, this month's spending, and charts by category and by month
- Income vs expenses monthly chart
- Export your expenses as Excel (.xlsx) or CSV

## Tech Stack
- Python
- Streamlit
- PostgreSQL (Supabase)
- psycopg2
- pandas

## Screenshots
Add screenshots of the dashboard, the Add tab and the My records tab here.

## How to Run

### Command-line version
```bash
python main.py
```

### Web app (local)
1. Install the dependencies:
```bash
pip install -r requirements.txt
```
2. Create a file `.streamlit/secrets.toml` and add your database connection string:
```toml
DB_URL = "your-postgresql-connection-string"
```
3. Start the app:
```bash
streamlit run app.py
```

Do not commit `secrets.toml` to GitHub. On Streamlit Community Cloud, add `DB_URL` under App settings, Secrets.

## Author
Poonam Bishnoi
