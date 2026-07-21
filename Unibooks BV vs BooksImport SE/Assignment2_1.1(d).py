#!/usr/bin/env python
# coding: utf-8

# In[1]:


# Import important packages
from gurobipy import Model, GRB, quicksum
import pandas as pd

# Load the given data from excel files
demand_data = pd.read_excel('demanddata.xlsx')
fixed_costs_df = pd.read_excel('fixedcosts.xlsx', index_col=0)
variable_costs_df = pd.read_excel('variablecosts.xlsx', index_col=0)

# Since the books are split into supply and demand, extract respectively
supply_columns = [col for col in demand_data.columns if "Supply book" in col] # Supply books here
demand_columns = [col for col in demand_data.columns if "Demand book" in col] # Demand books here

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

# Books list (K)
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Define sets
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Warehouse']['Location'].tolist()
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist()

# Model initialization
model = Model("MultiUniversityTransport")

# Decision variables
# Printer to warehouse
x_pw = model.addVars(
    printers_list, warehouses_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_pw"
)

# Warehouse to university
x_wu = model.addVars(
    warehouses_list, universities_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_wu"
)

# Rout selected? printer to warehouse
y_pw = model.addVars(
    printers_list, warehouses_list,
    vtype=GRB.BINARY,
    name="y_pw"
)

# Rout selected? warehouse to printer
y_wu = model.addVars(
    warehouses_list, universities_list,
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
    for k in books_list:
        model.addConstr(
            quicksum(x_pw[p, w, k] for w in warehouses_list) <= supply_dict[p].get(k, 0),
            name=f"Supply_{p}_{k}"
        )

# Demand constraints
for u in universities_list:
    for k in books_list:
        model.addConstr(
            quicksum(x_wu[w, u, k] for w in warehouses_list) >= demand_dict[u].get(k, 0),
            name=f"Demand_{u}_{k}"
        )

# Flow balance constraints for warehouses
for w in warehouses_list:
    for k in books_list:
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

# Results
if model.status == GRB.OPTIMAL:
    print("Optimal solution found:")
    total_cost = model.objVal
    print(f"\nTotal Cost: {total_cost}")

    # Output route details
    routes_pw = [
        (i, j, k, x_pw[i, j, k].x)
        for (i, j, k) in x_pw.keys() if x_pw[i, j, k].x > 1e-6
    ]
    routes_wu = [
        (j, u, k, x_wu[j, u, k].x)
        for (j, u, k) in x_wu.keys() if x_wu[j, u, k].x > 1e-6
    ]

    print("\nRoutes P to W:")
    print(pd.DataFrame(routes_pw, columns=["From", "To", "Book Type", "Volume"]))

    print("\nRoutes W to U:")
    print(pd.DataFrame(routes_wu, columns=["From", "To", "Book Type", "Volume"]))

    # Leftover supply and unmet demand
    leftover_supply = []
    unmet_demand = []

    for p in printers_list:
        for k in books_list:
            supplied = sum(x_pw[p, w, k].x for w in warehouses_list)
            available = supply_dict[p].get(k, 0)
            if supplied < available:
                leftover_supply.append((p, k, available - supplied))

    for u in universities_list:
        for k in books_list:
            demanded = demand_dict[u].get(k, 0)
            fulfilled = sum(x_wu[w, u, k].x for w in warehouses_list)
            if fulfilled < demanded:
                unmet_demand.append((u, k, demanded - fulfilled))

    if leftover_supply:
        print("\nLeftover Supply:")
        print(pd.DataFrame(leftover_supply, columns=["Printer", "Book Type", "Leftover Supply"]))

    if unmet_demand:
        print("\nUnmet Demand:")
        print(pd.DataFrame(unmet_demand, columns=["University", "Book Type", "Unmet Demand"]))
else:
    print("No optimal solution found.")

