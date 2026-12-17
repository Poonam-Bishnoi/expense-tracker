
import json
import os

FILE = "expenses.json"

def load():
    if os.path.exists(FILE):
        with open(FILE) as f:
            return json.load(f)
    return []

def save(data):
    with open(FILE, "w") as f:
        json.dump(data, f, indent=2)

def add(data):
    name = input("Expense name: ")
    amount = float(input("Amount: "))
    data.append({"name": name, "amount": amount})
    save(data)
    print("Added!")

def show(data):
    if not data:
        print("No expenses yet.")
        return
    for i, e in enumerate(data, 1):
        print(i, e["name"], "-", e["amount"])
    print("Total:", sum(e["amount"] for e in data))

def main():
    data = load()
    while True:
        print("\n1. Add  2. View  3. Exit")
        choice = input("Choose: ")
        if choice == "1":
            add(data)
        elif choice == "2":
            show(data)
        elif choice == "3":
            break
        else:
            print("Invalid choice")

main()