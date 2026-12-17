import pandas as pd
import streamlit as st

st.title("Expense Tracker")

if "expenses" not in st.session_state:
    st.session_state.expenses = []

st.subheader("Add expense")
name = st.text_input("Expense name")
amount = st.number_input("Amount (Rs.)", min_value=0.0, step=10.0)

if st.button("Add"):
    if name.strip() == "" or amount <= 0:
        st.error("Please enter a name and an amount greater than 0.")
    else:
        st.session_state.expenses.append({"name": name.strip(), "amount": amount})
        st.success("Expense added!")

st.subheader("Your expenses")
expenses = st.session_state.expenses
if expenses:
    st.table(expenses)
    total = sum(item["amount"] for item in expenses)
    st.write(f"**Total: Rs. {total}**")
    df = pd.DataFrame(expenses)
    st.download_button("Download CSV", df.to_csv(index=False), "expenses.csv")
else:
    st.info("No expenses yet.")
