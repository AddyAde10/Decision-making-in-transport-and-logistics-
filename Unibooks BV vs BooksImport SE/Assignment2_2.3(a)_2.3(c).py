#!/usr/bin/env python
# coding: utf-8

# In[2]:


# Import important packages
from gurobipy import Model, GRB, quicksum
import pandas as pd

# # Load the given data from excel files
demand_data = pd.read_excel('demanddata.xlsx')
fixed_costs_df = pd.read_excel('fixedcosts.xlsx', index_col=0)
variable_costs_df = pd.read_excel('variablecosts.xlsx', index_col=0)

# Since the books are split into supply and demand, extract respectively
supply_columns = [col for col in demand_data.columns if "Supply book" in col] # Supply books here
demand_columns = [col for col in demand_data.columns if "Demand book" in col] # Supply books here

# Create important dictionaries that will be needed to iterate during optimization
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])} # This format of extraction does not give 'Key error'!
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])} # This format of extraction does not give 'Key error'!
    for _, row in demand_data[demand_data['Type'] == 'University'].iterrows()
}

# Dict conversion for var and fixed costs
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Define sets
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Warehouse']['Location'].tolist()
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist()

# Model initialization
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Acquire the net demand for each book type (This is part of question 2.3(c))
total_demand_per_book = {
    f"book {i+1}": sum(demand_dict[u].get(f"book {i+1}", 0) for u in universities_list)
    for i in range(len(demand_columns))
}

# Function to calculate total cost and revenue for a given warehouse list and book list
def calculate_cost_revenue(selected_warehouses, selected_books):
    # Model initialization
    model = Model("Optimization")

    # Decision variables
    # Printer to warehouse
    x_pw = model.addVars(
        printers_list, selected_warehouses, selected_books,
        vtype=GRB.CONTINUOUS,
        name="x_pw"
    )

    # Warehouse to university
    x_wu = model.addVars(
        selected_warehouses, universities_list, selected_books,
        vtype=GRB.CONTINUOUS,
        name="x_wu"
    )

    # Rout selected? printer to warehouse
    y_pw = model.addVars(
        printers_list, selected_warehouses,
        vtype=GRB.BINARY,
        name="y_pw"
    )

    # Rout selected? warehouse to printer
    y_wu = model.addVars(
        selected_warehouses, universities_list,
        vtype=GRB.BINARY,
        name="y_wu"
    )

    # Define Objective, minimize transportation cost (fixed + var)
    model.setObjective(
        quicksum(
            variable_costs_dict[i][j] * x_pw[i, j, k]
            for (i, j, k) in x_pw.keys()
        ) + quicksum(
            variable_costs_dict[j][u] * x_wu[j, u, k]
            for (j, u, k) in x_wu.keys()
        ) + quicksum(
            fixed_costs_dict[i][j] * y_pw[i, j]
            for (i, j) in y_pw.keys()
        ) + quicksum(
            fixed_costs_dict[j][u] * y_wu[j, u]
            for (j, u) in y_wu.keys()
        ),
        GRB.MINIMIZE
    )

    # Define constraints

    # Supply constraints
    for p in printers_list:
        for k in selected_books:
            model.addConstr(
                quicksum(x_pw[p, w, k] for w in selected_warehouses) <= supply_dict[p].get(k, 0),
                name=f"Supply_{p}_{k}"
            )

    # Demand constraints
    for u in universities_list:
        for k in selected_books:
            model.addConstr(
                quicksum(x_wu[w, u, k] for w in selected_warehouses) >= demand_dict[u].get(k, 0),
                name=f"Demand_{u}_{k}"
            )

    # Flow balance constraints for warehouses
    for w in selected_warehouses:
        for k in selected_books:
            model.addConstr(
                quicksum(x_pw[p, w, k] for p in printers_list) ==
                quicksum(x_wu[w, u, k] for u in universities_list),
                name=f"Flow_{w}_{k}"
            )

    # Linking constraints between x and y for printer to warehouse routes
    for (i, j, k) in x_pw.keys():
        model.addConstr(
            x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
        )

    # Linking constraints between x and y for warehouse to university routes
    for (j, u, k) in x_wu.keys():
        model.addConstr(
            x_wu[j, u, k] <= y_wu[j, u] * demand_dict.get(u, {}).get(k, 0), name=f"Link_wu_{j}_{u}_{k}"
        )

    # Optimize
    model.optimize()

    # Return total cost and revenue
    if model.status == GRB.OPTIMAL:
        total_cost = model.objVal
        total_revenue = sum(
            sum(demand_dict[u].get(k, 0) for u in universities_list) * 1  # Since we do not know the actual cost of the book, asuuming 1 as the price
            for k in selected_books
        )
        return total_cost, total_revenue
    else:
        return float('inf'), 0

# Use function to calculate baseline cost and revenue, all books and all warehouses in action
baseline_cost, baseline_revenue = calculate_cost_revenue(warehouses_list, books_list)

# Part 2.3(a): Closing a warehouse
costs_with_warehouses_removed = {}
for w_to_remove in warehouses_list:
    active_warehouses = [w for w in warehouses_list if w != w_to_remove]
    costs_with_warehouses_removed[w_to_remove] = calculate_cost_revenue(active_warehouses, books_list)

# Part 2.3(c): Reducing the offer strategy, book types with high demand taken into consideration
top_books_by_demand = sorted(total_demand_per_book.keys(), key=lambda k: total_demand_per_book[k], reverse=True)[:5]
reduced_offer_cost, reduced_offer_revenue = calculate_cost_revenue(warehouses_list, top_books_by_demand)

# Results
print("Baseline (All Warehouses, All Books):")
print(f"  Total Cost: {baseline_cost}, Total Revenue: {baseline_revenue}")

print("Costs with a Warehouse Removed:")
for warehouse, (cost, _) in costs_with_warehouses_removed.items():
    print(f"  Removing {warehouse}: Total Cost = {cost}")

print("Cost and Revenue with Reduced Offer (Top 5 Books):")
print(f"  Total Cost: {reduced_offer_cost}, Total Revenue: {reduced_offer_revenue}")

