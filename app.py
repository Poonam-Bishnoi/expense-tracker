import json
import os
import streamlit as st

FILE = "expenses.json"


def load_expenses():
    if os.path.exists(FILE):
        with open(FILE, "r") as f:
            return json.load(f)
    return []


def save_expenses(expenses):
    with open(FILE, "w") as f:
        json.dump(expenses, f)


st.title("Expense Tracker")

expenses = load_expenses()

st.subheader("Add expense")
name = st.text_input("Expense name")
amount = st.number_input("Amount (Rs.)", min_value=0.0, step=10.0)

if st.button("Add"):
    if name.strip() == "" or amount <= 0:
        st.error("Please enter a name and an amount greater than 0.")
    else:
        expenses.append({"name": name.strip(), "amount": amount})
        save_expenses(expenses)
        st.success("Expense added!")
        st.rerun()

st.subheader("Your expenses")
if expenses:
    st.table(expenses)
    total = sum(item["amount"] for item in expenses)
    st.write(f"**Total: Rs. {total}**")
else:
    st.info("No expenses yet.")
