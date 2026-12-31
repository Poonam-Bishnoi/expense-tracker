import hashlib
import io
import os
from datetime import date, timedelta
from contextlib import contextmanager

import pandas as pd
import streamlit as st
import psycopg2
import altair as alt

CATEGORIES = ["Food", "Travel", "Shopping", "Bills", "Study", "Other"]
INCOME_SOURCES = ["Salary", "Pocket money", "Freelance", "Gift", "Other"]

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
        cur.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                username TEXT PRIMARY KEY, monthly_budget DOUBLE PRECISION
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS category_budgets (
                username TEXT, category TEXT, budget DOUBLE PRECISION,
                PRIMARY KEY (username, category)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS incomes (
                id SERIAL PRIMARY KEY, username TEXT, source TEXT,
                amount DOUBLE PRECISION, inc_date TEXT
            )
        """)

def hash_pwd(pwd, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", pwd.encode(), bytes.fromhex(salt), 100000
    ).hex()

def signup(username, pwd, sec_ans):
    u = username.strip().lower()
    ans = sec_ans.strip().lower()
    if len(u) < 3 or len(pwd) < 6:
        return False, "Username min 3 characters, password min 6 characters."
    if not ans:
        return False, "Please enter an answer for the security question."
    salt = os.urandom(16).hex()
    rsalt = os.urandom(16).hex()
    try:
        with db() as cur:
            cur.execute(
                "INSERT INTO users VALUES (%s, %s, %s)",
                (u, salt, hash_pwd(pwd, salt))
            )
            cur.execute(
                """INSERT INTO recovery VALUES (%s, %s, %s)
                   ON CONFLICT (username) DO UPDATE
                   SET salt = EXCLUDED.salt, code_hash = EXCLUDED.code_hash""",
                (u, rsalt, hash_pwd(ans, rsalt))
            )
        return True, "Account created successfully! Please sign in."
    except psycopg2.IntegrityError:
        return False, "This username is already taken."

def reset_password(username, sec_ans, new_pwd):
    u = username.strip().lower()
    ans = sec_ans.strip().lower()
    if len(new_pwd) < 6:
        return False, "New password must be at least 6 characters."
    with db() as cur:
        cur.execute("SELECT salt, code_hash FROM recovery WHERE username = %s", (u,))
        row = cur.fetchone()
        if not row or hash_pwd(ans, row[0]) != row[1]:
            return False, "Wrong username or security answer."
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
                    (str(r["date"]), str(r["name"]), str(r["category"]),
                     float(r["amount"]), int(r["id"]), user)
                )

def add_income(user, source, amount, d):
    with db() as cur:
        cur.execute(
            """INSERT INTO incomes (username, source, amount, inc_date)
               VALUES (%s, %s, %s, %s)""",
            (user, source, float(amount), d.isoformat())
        )

def load_income(user):
    with db() as cur:
        cur.execute(
            """SELECT id, inc_date, source, amount FROM incomes
               WHERE username = %s ORDER BY inc_date DESC, id DESC""",
            (user,)
        )
        rows = cur.fetchall()
    idf = pd.DataFrame(rows, columns=["id", "date", "source", "amount"])
    idf["date"] = pd.to_datetime(idf["date"]).dt.date
    return idf

def save_income_changes(user, edited):
    with db() as cur:
        for _, r in edited.iterrows():
            if r["delete"]:
                cur.execute(
                    "DELETE FROM incomes WHERE id = %s AND username = %s",
                    (int(r["id"]), user)
                )
            else:
                cur.execute(
                    """UPDATE incomes SET inc_date = %s, source = %s, amount = %s
                       WHERE id = %s AND username = %s""",
                    (str(r["date"]), str(r["source"]), float(r["amount"]),
                     int(r["id"]), user)
                )

def get_budget(user):
    with db() as cur:
        cur.execute("SELECT monthly_budget FROM budgets WHERE username = %s", (user,))
        row = cur.fetchone()
    return float(row[0]) if row and row[0] is not None else 0.0

def set_budget(user, budget_val):
    with db() as cur:
        cur.execute(
            """INSERT INTO budgets (username, monthly_budget) VALUES (%s, %s)
               ON CONFLICT (username)
               DO UPDATE SET monthly_budget = EXCLUDED.monthly_budget""",
            (user, float(budget_val))
        )

def get_cat_budgets(user):
    with db() as cur:
        cur.execute(
            "SELECT category, budget FROM category_budgets WHERE username = %s",
            (user,)
        )
        rows = cur.fetchall()
    return {r[0]: float(r[1]) for r in rows if r[1] is not None}

def set_cat_budget(user, category, val):
    with db() as cur:
        cur.execute(
            """INSERT INTO category_budgets (username, category, budget)
               VALUES (%s, %s, %s)
               ON CONFLICT (username, category)
               DO UPDATE SET budget = EXCLUDED.budget""",
            (user, category, float(val))
        )

init_db()

# --- Custom Styling (works in both Light and Dark theme) ---
st.markdown("""
<style>
.auth-title {
    font-size: 1.85rem;
    font-weight: 700;
    text-align: center;
    margin-bottom: 0.35rem;
    letter-spacing: -0.02em;
}
.auth-sub {
    font-size: 0.95rem;
    text-align: center;
    opacity: 0.7;
    margin-bottom: 1.8rem;
}
div.stButton > button {
    border-radius: 10px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
}
div.stFormSubmitButton > button {
    background-color: #2563eb !important;
    color: #ffffff !important;
    border: none !important;
    width: 100% !important;
    height: 2.75rem !important;
}
div.stFormSubmitButton > button:hover {
    background-color: #1d4ed8 !important;
    color: #ffffff !important;
}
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
                st.write("**Security Question (for password reset):**")
                sa = st.text_input("What is your favorite food or city?", placeholder="e.g. Pizza or Jaipur")
                submitted = st.form_submit_button("Sign up")
                if submitted:
                    ok, msg = signup(su, sp, sa)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

            if st.button("Already have an account? Sign in", key="back_to_login"):
                st.session_state.auth_page = "login"
                st.rerun()

        # 3. FORGOT PASSWORD
        elif st.session_state.auth_page == "reset":
            st.markdown("""
                <div class="auth-title">Reset password</div>
                <div class="auth-sub">Enter your username and your secret security answer</div>
            """, unsafe_allow_html=True)

            with st.form("reset_form", clear_on_submit=False):
                ru = st.text_input("Username", placeholder="Your username")
                ra = st.text_input("What is your favorite food or city?", placeholder="Enter your secret answer")
                np = st.text_input("New password", type="password", placeholder="At least 6 characters")
                submitted = st.form_submit_button("Update password")
                if submitted:
                    ok, msg = reset_password(ru, ra, np)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

            if st.button("Back to sign in", key="back_to_login_from_reset"):
                st.session_state.auth_page = "login"
                st.rerun()

    st.stop()

# --- Main App (Logged in) ---
user = st.session_state.user

st.sidebar.write(f"Logged in as **{user}**")
st.sidebar.caption("🎨 Theme: top-right ⋮ menu → Settings")

# Monthly Budget
current_budget = get_budget(user)
with st.sidebar.expander("🎯 Monthly Budget Settings", expanded=(current_budget == 0.0)):
    new_budget_val = st.number_input(
        "Monthly Target (Rs.)",
        min_value=0.0,
        value=current_budget,
        step=500.0,
        help="Set 0 to disable budget tracking."
    )
    if st.button("Save Budget"):
        set_budget(user, new_budget_val)
        st.success("Budget updated!")
        st.rerun()

# Category Budgets
with st.sidebar.expander("🗂️ Category Budgets"):
    cb_cur = get_cat_budgets(user)
    cb_cat = st.selectbox("Category", CATEGORIES, key="cb_cat")
    cb_val = st.number_input(
        "Limit (Rs.)",
        min_value=0.0,
        value=float(cb_cur.get(cb_cat, 0.0)),
        step=500.0,
        key=f"cb_val_{cb_cat}",
        help="Set 0 to disable this category limit.",
    )
    if st.button("Save Category Budget"):
        set_cat_budget(user, cb_cat, cb_val)
        st.success("Saved!")
        st.rerun()

if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.session_state.auth_page = "login"
    st.rerun()

st.title("💰 Expense Tracker")
tab_dash, tab_add, tab_list = st.tabs(["📊 Dashboard", "➕ Add", "📋 My records"])

with tab_add:
    add_type = st.radio(
        "What do you want to add?", ["Expense", "Income"], horizontal=True
    )

    if add_type == "Expense":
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
    else:
        with st.form("income_form", clear_on_submit=True):
            i1, i2, i3 = st.columns(3)
            inc_source = i1.selectbox("Source", INCOME_SOURCES)
            inc_amount = i2.number_input("Amount (Rs.)", min_value=0.0, step=100.0)
            inc_d = i3.date_input("Date", value=date.today())
            if st.form_submit_button("Add income"):
                if inc_amount <= 0:
                    st.error("Please enter an amount greater than 0.")
                else:
                    add_income(user, inc_source, inc_amount, inc_d)
                    st.success("Income added!")

df = load_expenses(user)
inc_df = load_income(user)

with tab_dash:
    today = date.today()

    # --- Income & Savings Section ---
    st.subheader("💵 Income & Savings (This Month)")
    if inc_df.empty:
        st.info("Income add karo (➕ Add tab → Income) to savings yahan dikhegi.")
    else:
        inc_dates = pd.to_datetime(inc_df["date"])
        month_inc = inc_df[
            (inc_dates.dt.month == today.month) & (inc_dates.dt.year == today.year)
        ]["amount"].sum()

        if df.empty:
            month_exp = 0.0
        else:
            exp_dates = pd.to_datetime(df["date"])
            month_exp = df[
                (exp_dates.dt.month == today.month) & (exp_dates.dt.year == today.year)
            ]["amount"].sum()

        savings = month_inc - month_exp
        rate = (savings / month_inc * 100) if month_inc > 0 else 0.0

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Income", f"Rs. {month_inc:,.2f}")
        s2.metric("Expenses", f"Rs. {month_exp:,.2f}")
        s3.metric("Savings", f"Rs. {savings:,.2f}")
        s4.metric("Savings rate", f"{rate:.1f}%")

        if month_inc <= 0:
            st.info("Is mahine ki koi income add nahi hui hai.")
        elif savings < 0:
            st.error(
                f"🚨 Is mahine aapne income se Rs. {abs(savings):,.2f} zyada kharch kiya hai."
            )
        elif rate >= 20:
            st.success(f"🎉 Bahut badhiya! Aap income ka {rate:.1f}% bacha rahi ho.")
        else:
            st.warning(
                f"⚠️ Savings rate {rate:.1f}% hai. Kam se kam 20% ka target rakhna achha hota hai."
            )

        inc_month = inc_df.assign(month=inc_dates.dt.strftime("%Y-%m"))
        inc_monthly = inc_month.groupby("month")["amount"].sum()
        if df.empty:
            exp_monthly = pd.Series(dtype=float)
        else:
            exp_monthly = (
                df.assign(month=pd.to_datetime(df["date"]).dt.strftime("%Y-%m"))
                .groupby("month")["amount"].sum()
            )
        comp = pd.DataFrame({"Income": inc_monthly, "Expenses": exp_monthly}).fillna(0)
        st.markdown("**Income vs Expenses (monthly)**")
        st.bar_chart(comp)

    st.markdown("---")

    if df.empty:
        st.info("No expenses yet. Add your first expense in the next tab.")
    else:
        dates = pd.to_datetime(df["date"])

        this_month_df = df[(dates.dt.month == today.month) & (dates.dt.year == today.year)]
        this_month_spent = this_month_df["amount"].sum()

        first_day_current = date(today.year, today.month, 1)
        last_day_prev = first_day_current - timedelta(days=1)
        prev_month_df = df[
            (dates.dt.month == last_day_prev.month) & (dates.dt.year == last_day_prev.year)
        ]
        prev_month_spent = prev_month_df["amount"].sum()

        diff = this_month_spent - prev_month_spent
        if prev_month_spent > 0:
            pct_change = (diff / prev_month_spent) * 100
            delta_str = f"{diff:+,.2f} ({pct_change:+.1f}% vs last mo)"
        else:
            delta_str = None

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Spent", f"Rs. {df['amount'].sum():,.2f}")
        m2.metric(
            "This Month",
            f"Rs. {this_month_spent:,.2f}",
            delta=delta_str,
            delta_color="inverse",
        )
        m3.metric("Last Month", f"Rs. {prev_month_spent:,.2f}")
        m4.metric("Expenses Count", len(df))

        # --- Smart Insights ---
        st.markdown("---")
        st.subheader("💡 Smart Spending Insights")

        total_all = df["amount"].sum()
        cat_group = df.groupby("category")["amount"].sum()
        top_cat = cat_group.idxmax()
        top_cat_amt = cat_group.max()
        top_cat_pct = (top_cat_amt / total_all) * 100
        avg_per_expense = df["amount"].mean()
        max_single = df.loc[df["amount"].idxmax()]

        top_txt = f"Rs. {top_cat_amt:,.2f}"
        avg_txt = f"Rs. {avg_per_expense:,.2f}"
        max_txt = f"Rs. {max_single['amount']:,.2f}"
        max_name = max_single["name"]

        in_col1, in_col2 = st.columns(2)
        with in_col1:
            st.info(
                f"🏆 **Top Expense Category:** **{top_cat}** accounts for "
                f"**{top_cat_pct:.1f}%** of your total spending ({top_txt})."
            )
        with in_col2:
            st.success(
                f"📊 **Averages:** Average per expense is **{avg_txt}**. "
                f"Highest single expense: **{max_name} ({max_txt})**."
            )

        # --- Spending Patterns ---
        st.markdown("---")
        st.subheader("📈 Spending Patterns")

        d_all = pd.to_datetime(df["date"])
        all_days = pd.date_range(d_all.min(), d_all.max())
        span_days = max(len(all_days), 1)
        daily_avg = df["amount"].sum() / span_days

        is_weekend = d_all.dt.dayofweek >= 5
        n_we = int((all_days.dayofweek >= 5).sum())
        n_wd = len(all_days) - n_we
        we_avg = df.loc[is_weekend, "amount"].sum() / n_we if n_we else 0.0
        wd_avg = df.loc[~is_weekend, "amount"].sum() / n_wd if n_wd else 0.0

        p1, p2, p3 = st.columns(3)
        p1.metric("Daily average", f"Rs. {daily_avg:,.2f}")
        p2.metric("Weekday avg / day", f"Rs. {wd_avg:,.2f}")
        p3.metric("Weekend avg / day", f"Rs. {we_avg:,.2f}")

        if wd_avg > 0 and we_avg > 0:
            change = ((we_avg - wd_avg) / wd_avg) * 100
            if change > 0:
                st.info(f"🗓️ Weekend par weekdays se **{change:.0f}% zyada** kharcha hota hai.")
            else:
                st.info(f"🗓️ Weekend par weekdays se **{abs(change):.0f}% kam** kharcha hota hai.")

        t_left, t_right = st.columns([1.4, 1])
        with t_left:
            st.markdown("**Last 30 days trend**")
            last30 = pd.date_range(today - timedelta(days=29), today)
            daily = (
                df.assign(d=d_all)
                .groupby("d")["amount"].sum()
                .reindex(last30, fill_value=0)
            )
            st.line_chart(daily)
        with t_right:
            st.markdown("**Top 5 biggest expenses**")
            top5 = df.nlargest(5, "amount")[["date", "name", "category", "amount"]]
            st.dataframe(top5, hide_index=True, use_container_width=True)

        # --- Monthly Budget Tracker ---
        if current_budget > 0:
            st.markdown("---")
            st.subheader("🎯 Monthly Budget Tracker")
            progress_ratio = min(this_month_spent / current_budget, 1.0)
            percent = (this_month_spent / current_budget) * 100

            st.progress(progress_ratio)

            spent_txt = f"Rs. {this_month_spent:,.2f}"
            budget_txt = f"Rs. {current_budget:,.2f}"
            if this_month_spent > current_budget:
                st.error(
                    f"🚨 **Budget Exceeded!** You have spent **{spent_txt}** "
                    f"out of your **{budget_txt}** budget ({percent:.1f}% used)."
                )
            elif percent >= 80:
                st.warning(
                    f"⚠️ **Budget Alert!** You have used **{percent:.1f}%** "
                    f"of your monthly budget ({spent_txt} / {budget_txt})."
                )
            else:
                remaining = current_budget - this_month_spent
                st.success(
                    f"✅ **On Track!** Rs. {remaining:,.2f} remaining "
                    f"for this month ({percent:.1f}% used)."
                )

        # --- Category Budgets ---
        cat_budgets = get_cat_budgets(user)
        active_cb = {c: v for c, v in cat_budgets.items() if v > 0}
        if active_cb:
            st.markdown("---")
            st.subheader("🗂️ Category Budgets (This Month)")
            month_cat = this_month_df.groupby("category")["amount"].sum()
            for cat, lim in active_cb.items():
                spent = float(month_cat.get(cat, 0.0))
                pct = spent / lim * 100
                st.write(f"**{cat}**: Rs. {spent:,.0f} / Rs. {lim:,.0f} ({pct:.0f}%)")
                st.progress(min(spent / lim, 1.0))
                if spent > lim:
                    st.error(f"{cat} limit exceeded by Rs. {spent - lim:,.0f}")
                elif pct >= 80:
                    st.warning(f"{cat}: {pct:.0f}% limit use ho chuki hai.")

        st.markdown("---")

        # --- Visual Charts ---
        c_left, c_mid, c_right = st.columns([1.1, 1.1, 1.2])

        with c_left:
            st.subheader("By Category")
            st.bar_chart(df.groupby("category")["amount"].sum())

        with c_mid:
            st.subheader("Monthly Trend")
            monthly = df.assign(month=dates.dt.strftime("%Y-%m")).groupby("month")["amount"].sum()
            st.bar_chart(monthly)

        with c_right:
            st.subheader("Spending Share")
            cat_sum = df.groupby("category")["amount"].sum().reset_index()
            if cat_sum["amount"].sum() > 0:
                pie_chart = (
                    alt.Chart(cat_sum)
                    .mark_arc(innerRadius=45)
                    .encode(
                        theta=alt.Theta(field="amount", type="quantitative"),
                        color=alt.Color(
                            field="category",
                            type="nominal",
                            legend=alt.Legend(title="Category"),
                        ),
                        tooltip=["category", "amount"],
                    )
                    .properties(height=260)
                )
                st.altair_chart(pie_chart, use_container_width=True)
            else:
                st.caption("No data for pie chart.")

with tab_list:
    if df.empty:
        st.info("No expenses yet.")
    else:
        st.subheader("🔍 Search & Filter")

        f_col1, f_col2, f_col3 = st.columns([1.5, 1.2, 1.5])

        with f_col1:
            search_query = st.text_input(
                "Search by name", placeholder="e.g. Coffee, Books..."
            ).strip().lower()

        with f_col2:
            selected_cat = st.selectbox("Filter category", ["All"] + CATEGORIES)

        with f_col3:
            min_d = df["date"].min()
            max_d = df["date"].max()
            date_range = st.date_input("Filter date range", value=(min_d, max_d))

        filtered_df = df.copy()

        if search_query:
            filtered_df = filtered_df[
                filtered_df["name"].str.lower().str.contains(search_query, regex=False)
            ]

        if selected_cat != "All":
            filtered_df = filtered_df[filtered_df["category"] == selected_cat]

        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start_d, end_d = date_range
            filtered_df = filtered_df[
                (filtered_df["date"] >= start_d) & (filtered_df["date"] <= end_d)
            ]

        st.markdown("---")

        if filtered_df.empty:
            st.warning("No expenses match the selected filters.")
        else:
            editable = filtered_df.copy()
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

            filt_total = filtered_df["amount"].sum()
            all_total = df["amount"].sum()
            st.write(
                f"**Filtered Total: Rs. {filt_total:,.2f}** (out of Rs. {all_total:,.2f})"
            )

            export_df = filtered_df.drop(columns=["id"])
            buf = io.BytesIO()
            export_df.to_excel(buf, index=False, engine="openpyxl")
            e1, e2 = st.columns(2)
            e1.download_button(
                "Download Filtered Excel",
                buf.getvalue(),
                "filtered_expenses.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            e2.download_button(
                "Download Filtered CSV",
                export_df.to_csv(index=False),
                "filtered_expenses.csv",
            )

    # --- Income records ---
    st.markdown("---")
    with st.expander("💵 Income records"):
        if inc_df.empty:
            st.caption("No income added yet.")
        else:
            inc_edit = inc_df.copy()
            inc_edit["delete"] = False
            inc_edited = st.data_editor(
                inc_edit,
                column_config={
                    "id": None,
                    "date": st.column_config.DateColumn("Date"),
                    "source": st.column_config.SelectboxColumn("Source", options=INCOME_SOURCES),
                    "amount": st.column_config.NumberColumn("Amount (Rs.)", min_value=0.0),
                    "delete": st.column_config.CheckboxColumn("Delete"),
                },
                disabled=["id"],
                hide_index=True,
                use_container_width=True,
                key="income_editor",
            )
            if st.button("Save income changes"):
                save_income_changes(user, inc_edited)
                st.success("Income changes saved!")
                st.rerun()
            st.write(f"**Total income: Rs. {inc_df['amount'].sum():,.2f}**")
