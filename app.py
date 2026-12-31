import hashlib
import io
import secrets
import os
from datetime import import date
from contextlib import contextmanager

import pandas as pd
import streamlit as st
import psycopg2

CATEGORIES = ["Food", "Travel", "Shopping", "Bills", "Study", "Other"]

st.set_page_config(page_title="Expense Tracker", page_icon="💰", layout="wide")

@contextmanager
def db():
    conn = psycopg2.connect(st.secrets["DB_URL"])
    try:
        with conn:
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()

@st.cache_resource
def init_db():
    with db() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY, salt TEXT, pwd_hash TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id SERIAL PRIMARY KEY, username TEXT, name TEXT,
                category TEXT, amount DOUBLE PRECISION, exp_date TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS recovery (
                username TEXT PRIMARY KEY, salt TEXT, code_hash TEXT
            )
        """)

def hash_pwd(pwd, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", pwd.encode(), bytes.fromhex(salt), 100000
    ).hex()

def signup(username, pwd):
    u = username.strip().lower()
    if len(u) < 3 or len(pwd) < 6:
        return False, "Username min 3 characters, password min 6 characters.", None
    salt = os.urandom(16).hex()
    code = secrets.token_hex(4).upper()
    rsalt = os.urandom(16).hex()
    try:
        with db() as cur:
            cur.execute(
                "INSERT INTO users VALUES (%s, %s, %s)",
                (u, salt, hash_pwd(pwd, salt))
            )
            cur.execute(
                "INSERT INTO recovery VALUES (%s, %s, %s)",
                (u, rsalt, hash_pwd(code, rsalt))
            )
        return True, "Account created successfully! Please sign in.", code
    except psycopg2.IntegrityError:
        return False, "This username is already taken.", None

def reset_password(username, code, new_pwd):
    u = username.strip().lower()
    if len(new_pwd) < 6:
        return False, "New password must be at least 6 characters."
    with db() as cur:
        cur.execute("SELECT salt, code_hash FROM recovery WHERE username = %s", (u,))
        row = cur.fetchone()
        if not row or hash_pwd(code.strip().upper(), row[0]) != row[1]:
            return False, "Wrong username or recovery code."
        salt = os.urandom(16).hex()
        cur.execute(
            "UPDATE users SET salt = %s, pwd_hash = %s WHERE username = %s",
            (salt, hash_pwd(new_pwd, salt), u)
        )
    return True, "Password changed successfully! You can now sign in."

def login(username, pwd):
    u = username.strip().lower()
    with db() as cur:
        cur.execute("SELECT salt, pwd_hash FROM users WHERE username = %s", (u,))
        row = cur.fetchone()
    return bool(row and hash_pwd(pwd, row[0]) == row[1])

def add_expense(user, name, category, amount, d):
    with db() as cur:
        cur.execute(
            """INSERT INTO expenses (username, name, category, amount, exp_date)
               VALUES (%s, %s, %s, %s, %s)""",
            (user, name, category, amount, d.isoformat())
        )

def load_expenses(user):
    with db() as cur:
        cur.execute(
            """SELECT id, exp_date, name, category, amount FROM expenses
               WHERE username = %s ORDER BY exp_date DESC, id DESC""",
            (user,)
        )
        rows = cur.fetchall()
    df = pd.DataFrame(rows, columns=["id", "date", "name", "category", "amount"])
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

def save_changes(user, edited):
    with db() as cur:
        for _, r in edited.iterrows():
            if r["delete"]:
                cur.execute(
                    "DELETE FROM expenses WHERE id = %s AND username = %s",
                    (int(r["id"]), user)
                )
            else:
                cur.execute(
                    """UPDATE expenses SET exp_date = %s, name = %s, category = %s,
                              amount = %s WHERE id = %s AND username = %s""",
                    (str(r["date"]), str(r["name"]), str(r["category"]), float(r["amount"]), int(r["id"]), user)
                )

init_db()

# --- Custom Styling (Perplexity-inspired Modern Look) ---
st.markdown("""
<style>
/* Centered Auth Box Styling */
.auth-wrapper {
    max-width: 440px;
    margin: 3rem auto 1rem auto;
    padding: 2.5rem 2.2rem;
    background: #ffffff;
    border-radius: 18px;
    border: 1px solid #e5e7eb;
    box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.05), 0 8px 10px -6px rgba(0, 0, 0, 0.01);
}
.auth-title {
    font-size: 1.85rem;
    font-weight: 700;
    text-align: center;
    color: #111827;
    margin-bottom: 0.35rem;
    letter-spacing: -0.02em;
}
.auth-sub {
    font-size: 0.92rem;
    text-align: center;
    color: #6b7280;
    margin-bottom: 1.8rem;
}
.auth-toggle {
    text-align: center;
    margin-top: 1.2rem;
    font-size: 0.9rem;
    color: #4b5563;
}
/* Modern Primary Buttons */
div.stButton > button {
    border-radius: 10px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
}
div.stButton > button[kind="primary"], div.stFormSubmitButton > button {
    background-color: #111827 !important;
    color: #ffffff !important;
    border: none !important;
    width: 100% !important;
    height: 2.75rem !important;
}
div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button:hover {
    background-color: #1f2937 !important;
    color: #ffffff !important;
}
/* Clean Text Inputs */
div[data-baseweb="input"] {
    border-radius: 10px !important;
}
</style>
""", unsafe_allow_html=True)

if "user" not in st.session_state:
    st.session_state.user = None
if "auth_page" not in st.session_state:
    st.session_state.auth_page = "login"

# --- Authentication Screen ---
if st.session_state.user is None:
    _, center_col, _ = st.columns([1, 1.4, 1])

    with center_col:
        # 1. LOGIN
        if st.session_state.auth_page == "login":
            st.markdown("""
                <div class="auth-title">Welcome back</div>
                <div class="auth-sub">Sign in to your account to continue</div>
            """, unsafe_allow_html=True)

            with st.form("login_form", clear_on_submit=False):
                lu = st.text_input("Username", placeholder="Enter your username")
                lp = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Sign in")
                if submitted:
                    if login(lu, lp):
                        st.session_state.user = lu.strip().lower()
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

            c1, c2 = st.columns([1.2, 1])
            with c1:
                if st.button("Forgot password?", key="to_reset"):
                    st.session_state.auth_page = "reset"
                    st.rerun()
            with c2:
                if st.button("Create account", key="to_signup"):
                    st.session_state.auth_page = "signup"
                    st.rerun()

        # 2. SIGN UP
        elif st.session_state.auth_page == "signup":
            st.markdown("""
                <div class="auth-title">Create an account</div>
                <div class="auth-sub">Start managing your personal expenses securely</div>
            """, unsafe_allow_html=True)

            with st.form("signup_form", clear_on_submit=False):
                su = st.text_input("Choose username", placeholder="e.g. poonam")
                sp = st.text_input("Choose password", type="password", placeholder="At least 6 characters")
                submitted = st.form_submit_button("Sign up")
                if submitted:
                    ok, msg, code = signup(su, sp)
                    if ok:
                        st.success(msg)
                        st.warning(f"Save your recovery code safely: **{code}** (It will not be shown again!)")
                    else:
                        st.error(msg)

            if st.button("Already have an account? Sign in", key="back_to_login"):
                st.session_state.auth_page = "login"
                st.rerun()

        # 3. FORGOT PASSWORD
        elif st.session_state.auth_page == "reset":
            st.markdown("""
                <div class="auth-title">Reset password</div>
                <div class="auth-sub">Enter your username and the recovery code you saved</div>
            """, unsafe_allow_html=True)

            with st.form("reset_form", clear_on_submit=False):
                ru = st.text_input("Username", placeholder="Your username")
                rc = st.text_input("Recovery code", placeholder="8-character code")
                np = st.text_input("New password", type="password", placeholder="At least 6 characters")
                submitted = st.form_submit_button("Update password")
                if submitted:
                    ok, msg = reset_password(ru, rc, np)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

            if st.button("Back to sign in", key="back_to_login_from_reset"):
                st.session_state.auth_page = "login"
                st.rerun()

    st.stop()

# --- Main App Dashboard (Logged in) ---
user = st.session_state.user

st.sidebar.write(f"Logged in as **{user}**")
if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.session_state.auth_page = "login"
    st.rerun()

st.title("💰 Expense Tracker")
tab_dash, tab_add, tab_list = st.tabs(["📊 Dashboard", "➕ Add expense", "📋 My expenses"])

with tab_add:
    with st.form("add_form", clear_on_submit=True):
        name = st.text_input("Expense name")
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", CATEGORIES)
        amount = c2.number_input("Amount (Rs.)", min_value=0.0, step=10.0)
        d = c3.date_input("Date", value=date.today())
        if st.form_submit_button("Add expense"):
            if not name.strip() or amount <= 0:
                st.error("Please enter a name and an amount greater than 0.")
            else:
                add_expense(user, name.strip(), category, amount, d)
                st.success("Expense added!")

df = load_expenses(user)

with tab_dash:
    if df.empty:
        st.info("No expenses yet. Add your first expense in the next tab.")
    else:
        dates = pd.to_datetime(df["date"])
        today = date.today()
        this_month = df[(dates.dt.month == today.month) & (dates.dt.year == today.year)]

        m1, m2, m3 = st.columns(3)
        m1.metric("Total spent", f"Rs. {df['amount'].sum():,.2f}")
        m2.metric("This month", f"Rs. {this_month['amount'].sum():,.2f}")
        m3.metric("Number of expenses", len(df))

        left, right = st.columns(2)
        with left:
            st.subheader("By category")
            st.bar_chart(df.groupby("category")["amount"].sum())
        with right:
            st.subheader("Monthly")
            monthly = df.assign(month=dates.dt.strftime("%Y-%m")).groupby("month")["amount"].sum()
            st.bar_chart(monthly)

with tab_list:
    if df.empty:
        st.info("No expenses yet.")
    else:
        editable = df.copy()
        editable["delete"] = False
        edited = st.data_editor(
            editable,
            column_config={
                "id": None,
                "date": st.column_config.DateColumn("Date"),
                "name": st.column_config.TextColumn("Name"),
                "category": st.column_config.SelectboxColumn("Category", options=CATEGORIES),
                "amount": st.column_config.NumberColumn("Amount (Rs.)", min_value=0.0),
                "delete": st.column_config.CheckboxColumn("Delete"),
            },
            disabled=["id"],
            hide_index=True,
            use_container_width=True,
            key="editor",
        )
        if st.button("Save changes"):
            save_changes(user, edited)
            st.success("Changes saved!")
            st.rerun()

        st.write(f"**Total: Rs. {df['amount'].sum():,.2f}**")

        export_df = df.drop(columns=["id"])
        buf = io.BytesIO()
        export_df.to_excel(buf, index=False, engine="openpyxl")
        e1, e2 = st.columns(2)
        e1.download_button(
            "Download Excel",
            buf.getvalue(),
            "expenses.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        e2.download_button("Download CSV", export_df.to_csv(index=False), "expenses.csv")
