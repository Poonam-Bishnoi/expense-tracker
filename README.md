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
<img width="1364" height="629" alt="poonam2" src="https://github.com/user-attachments/assets/3cfeff99-9d92-4022-be3b-ff406ba0b91a" />
<img width="1366" height="629" alt="poonam1" src="https://github.com/user-attachments/assets/eabeafd9-1a0e-403c-8837-bb4773eeb5f4" />
<img width="1361" height="632" alt="poonam" src="https://github.com/user-attachments/assets/61b84cc8-5ff4-4fff-b1d1-16e466dd3fa3" />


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
