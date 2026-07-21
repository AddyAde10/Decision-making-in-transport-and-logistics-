# --------------------------------------------------
# MAKE sure to restart and then press run. IF the code gives index error, Restart and run all Again.
# Also, make sure to have the data files in the same directory as the code.
# --------------------------------------------------
# Make sure to have all imports installed

# Copyright 2024, Gurobi Optimization, LLC

# Imports
import gurobipy as gp
from gurobipy import GRB
import numpy as np
import copy
import pandas as pd


# --------------------------------------------------
# Exercise 2
# --------------------------------------------------
# Data Inputs
printers = {"P1": [100, 100, 0, 0, 0, 0], 
            "P2": [0, 0, 100, 100, 100, 0], 
            "P3": [0, 0, 0, 0, 0, 100]}  # Supply for each book type
warehouse_capacities = {"W1": 400, "W2": 300} # Warehouse capacities
crossdock_capacities = {"C1": 200, "C2": 300, "C3": 200} # Crossdock capacities
universities = {"U1": [30, 0, 100, 0, 5, 20], 
                "U2": [20, 10, 0, 50, 15, 20], 
                "U3": [0, 10, 0, 50, 10, 20], 
                "U4": [10, 10, 0, 0, 25, 20], 
                "U5": [40, 20, 0, 0, 40, 20]}  # Demand for each book type

# Fixed costs
file_path_fc = "fixedcosts.xlsx"
fixed_costs_df = pd.read_excel(file_path_fc, index_col=0)

# Convert the dataframe to a dictionary (eg, ('P1', 'P1'): 0.0, ('P1', 'P2'): 1.711...) [fij]
fixed_costs = {
    (row_label, col_label): fixed_costs_df.loc[row_label, col_label]
    for row_label in fixed_costs_df.index
    for col_label in fixed_costs_df.columns
}

# Variable costs
file_path_vc = "variablecosts.xlsx"
variable_costs_df = pd.read_excel(file_path_vc, index_col=0)

# Convert the dataframe to a dictionary (eg, ('P1', 'P1'): 0.0, ('P1', 'P2'): 1.711...) [cij]
variable_costs = {
    (row_label, col_label): variable_costs_df.loc[row_label, col_label]
    for row_label in variable_costs_df.index
    for col_label in variable_costs_df.columns
}


K = 1,2,3,4,5,6 # types of books

# --------------------------------------------------
# Ex 2.1b
# When the two firms collaborate, we treat them as a single entity. 
# The demand is split exactly 50-50. (x1,y1) -> UniBooks. (x2,y2) -> BookImports.
# --------------------------------------------------

K = list(range(6))  # Book types
P = list(printers.keys())  # Printers
W = list(warehouse_capacities.keys())  # Warehouses (used by Company 1)
C = list(crossdock_capacities.keys())  # Cross-docks (used by Company 2)
U = list(universities.keys())  # Universities

# Combine nodes for each company
N1 = P + W + U  # Company 1: Printers, Warehouses, Universities
N2 = P + C + U  # Company 2: Printers, Cross-docks, Universities

# Create Gurobi model
m = gp.Model("Collaborative_Profit")

# Decision variables
# Company 1
x1_pw = m.addVars(P, W, K, vtype=GRB.INTEGER, name="x1_pw")
x1_wu = m.addVars(W, U, K, vtype=GRB.INTEGER, name="x1_wu")

x2_pc = m.addVars(P, C, K, vtype=GRB.INTEGER, name="x2_pc")
x2_cu = m.addVars(C, U, K, vtype=GRB.INTEGER, name="x2_cu")

# Company 2
y1_pw = m.addVars(P, W, vtype=GRB.BINARY, name="y1_pw")
y1_wu = m.addVars(W, U, vtype=GRB.BINARY, name="y1_wu")

y2_pc = m.addVars(P, C, vtype=GRB.BINARY, name="y2_pc")
y2_cu = m.addVars(C, U, vtype=GRB.BINARY, name="y2_cu")

# Objective function: Maximize profits
total_revenue = gp.quicksum(6 * universities[u][k - 1] for u in U for k in K) # cost per book is 6

company1_cost = gp.quicksum(
    variable_costs[(p, w)] * x1_pw[p, w, k]
    for p in P for w in W for k in K
) + gp.quicksum(
    fixed_costs[(p, w)] * y1_pw[p, w]
    for p in P for w in W 
) + gp.quicksum(
    variable_costs[(w, u)] * x1_wu[w, u, k]
    for w in W for u in U for k in K 
) + gp.quicksum(
    fixed_costs[(w, u)] * y1_wu[w, u]
    for w in W for u in U
)

company2_cost = gp.quicksum(
    variable_costs[(p, c)] * x2_pc[p, c, k]
    for p in P for c in C for k in K
) + gp.quicksum(
    fixed_costs[(p, c)] * y2_pc[p, c]
    for p in P for c in C
) + gp.quicksum(
    variable_costs[(c, u)] * x2_cu[c, u, k]
    for c in C for u in U for k in K 
) + gp.quicksum(
    fixed_costs[(c, u)] * y2_cu[c, u]
    for c in C for u in U
)

m.setObjective(total_revenue - (company1_cost + company2_cost), GRB.MAXIMIZE)

# Constraints
# Supply constraints
for i in P:
    for k in K:
        m.addConstr(gp.quicksum(x1_pw[i, j, k] for j in W) <= printers[i][k - 1]) # k-1 because k starts from book 1
        m.addConstr(gp.quicksum(x2_pc[i, j, k] for j in C) <= printers[i][k - 1])

# Demand constraints
for u in U:
    for k in K:
        demand = universities[u][k - 1]
        if demand % 2 == 0:
            # Even demand: Split equally
            m.addConstr(
                gp.quicksum(x1_wu[i, u, k] for i in W) >=  0.5 * demand
            )
            m.addConstr(
                gp.quicksum(x2_cu[i, u, k] for i in C) >= 0.5 * demand
            )
        else: # To handle odd demand
            # Odd demand: Company 1 takes the extra book
            m.addConstr(
                gp.quicksum(x1_wu[i, u, k] for i in W) >= demand // 2 + 1
            )
            m.addConstr(
                gp.quicksum(x2_cu[i, u, k] for i in C) >= demand // 2
            )



# Flow conservation
for i in W:
    for k in K:
        m.addConstr(gp.quicksum(x1_pw[j, i, k] for j in P) == gp.quicksum(x1_wu[i, j, k] for j in U))
for i in C:
    for k in K:
        m.addConstr(gp.quicksum(x2_pc[j, i, k] for j in P) == gp.quicksum(x2_cu[i, j, k] for j in U))

# Capacity constraints for printer-to-warehouse connections
#  (it does not make significant difference,
#  so we can remove it as well)
for i in P:
    for j in W:
        m.addConstr(gp.quicksum(x1_pw[i, j, k] for k in K) <=
            min(sum(printers[i]), warehouse_capacities[j]) * y1_pw[i, j]
        )

for i in P:
    for j in C:
        m.addConstr(gp.quicksum(x2_pc[i, j, k] for k in K) <=
            min(sum(printers[i]), crossdock_capacities[j]) * y2_pc[i, j]
        )

# Capacity constraints for warehouse-to-university connections
for i in W:
    for u in U:
        m.addConstr(
            gp.quicksum(x1_wu[i, u, k] for k in K) <=
            min(warehouse_capacities[i], sum(universities[u])) * y1_wu[i, u]
        )

for i in C:
    for u in U:
        m.addConstr(
            gp.quicksum(x2_cu[i, u, k] for k in K) <=
            min(crossdock_capacities[i], sum(universities[u])) * y2_cu[i, u]
        )


# Linking flow to route usage
M = 10000  # Large constant
for i in P:
    for j in W:
        m.addConstr(gp.quicksum(x1_pw[i, j, k] for k in K) <= M * y1_pw[i, j])
for i in W:
    for j in U:
        m.addConstr(gp.quicksum(x1_wu[i, j, k] for k in K) <= M * y1_wu[i, j])

for i in P:
    for j in C:
        m.addConstr(gp.quicksum(x2_pc[i, j, k] for k in K) <= M * y2_pc[i, j])
for i in C:
    for j in U:
        m.addConstr(gp.quicksum(x2_cu[i, j, k] for k in K) <= M * y2_cu[i, j])

# Optimize the model
m.optimize()
profit_joint = m.objVal

# Output results
if m.status == GRB.OPTIMAL:
    print(f"Optimal Joint profit: {m.objVal}")
    print(f"(x1,y1) -> UniBooks. (x2,y2) -> BookImports.")
    for var in m.getVars():
        if var.X > 1e-6:  # Display only non-zero values
            print(f"{var.VarName}: {var.X}")



# --------------------------------------------------
# Ex 2.1.3
# To calculate marginal contributions of each company, we need to calculate 
# standalone profits for both companies first, then we would use shapely's 
# formulation to calculate individual contributions to the joint profit that was calculated in the previous exercise.
# --------------------------------------------------
# Create Gurobi model for standalone profits
m1 = gp.Model("UniBooks_BV_Standalone")

# Decision variables for Company 1
x1_pw = m1.addVars(P, W, K, vtype=GRB.INTEGER, name="x1_pw")  
x1_wu = m1.addVars(W, U, K, vtype=GRB.INTEGER, name="x1_wu")  
y1_pw = m1.addVars(P, W, vtype=GRB.BINARY, name="y1_pw")  
y1_wu = m1.addVars(W, U, vtype=GRB.BINARY, name="y1_wu")  

# Objective function: Maximize Company 1's profits
total_revenue = gp.quicksum(6 * universities[u][k - 1] for u in U for k in K)  # Revenue per book = 6
company1_cost = (
    gp.quicksum(
        variable_costs[(p, w)] * x1_pw[p, w, k]
        for p in P for w in W for k in K
    ) +
    gp.quicksum(
        fixed_costs[(p, w)] * y1_pw[p, w]
        for p in P for w in W
    ) +
    gp.quicksum(
        variable_costs[(w, u)] * x1_wu[w, u, k]
        for w in W for k in K for u in U
    ) +
    gp.quicksum(
        fixed_costs[(w, u)] * y1_wu[w, u]
        for w in W for u in U
    )
)
m1.setObjective(total_revenue - company1_cost, GRB.MAXIMIZE)

# Constraints
# Supply constraints for printers
for i in P:
    for k in K:
        m1.addConstr(gp.quicksum(x1_pw[i, j, k] for j in W) <= printers[i][k - 1])

# Demand satisfaction for universities
for u in U:
    for k in K:
        m1.addConstr(
            gp.quicksum(x1_wu[i, u, k] for i in W) >= universities[u][k - 1]
        )

# Flow conservation for warehouses
for i in W:
    for k in K:
        m1.addConstr(
            gp.quicksum(x1_pw[j, i, k] for j in P) == gp.quicksum(x1_wu[i, j, k] for j in U)
        )

# Capacity constraints for warehouse-to-university connections
for i in W:
    for u in U:
        m1.addConstr(
            gp.quicksum(x1_wu[i, u, k] for k in K) <=
            min(warehouse_capacities[i], sum(universities[u])) * y1_wu[i, u]
        )

# Linking flow to route usage
M = 10000  # Large constant
for i in P:
    for j in W:
        m1.addConstr(gp.quicksum(x1_pw[i, j, k] for k in K) <= M * y1_pw[i, j])
for i in W:
    for j in U:
        m1.addConstr(gp.quicksum(x1_wu[i, j, k] for k in K) <= M * y1_wu[i, j])

# Optimize the model
m1.optimize()

# Output results
if m1.status == GRB.OPTIMAL:
    print(f"Standalone Profit - UniBooks BV: {m1.objVal}")
    for var in m1.getVars():
        if var.X > 1e-6:  # Display only non-zero values
            print(f"{var.VarName}: {var.X}")
else:
    print("Model is infeasible.")

profit_company1_standalone = m1.objVal


# --------------------------------------------------
# Standalone Company 2
# --------------------------------------------------
# Create Gurobi model for standalone Company 2
m2 = gp.Model("BookImport_SE_Standalone")

# Decision variables for Company 2
x2_pc = m2.addVars(P, C, K, vtype=GRB.INTEGER, name="x2_pc")  
x2_cu = m2.addVars(C, U, K, vtype=GRB.INTEGER, name="x2_cu")  
y2_pc = m2.addVars(P, C, vtype=GRB.BINARY, name="y2_pc")  
y2_cu = m2.addVars(C, U, vtype=GRB.BINARY, name="y2_cu")  

# Objective function: Maximize profit for Company 2
total_revenue_2 = gp.quicksum(6 * universities[u][k - 1] for u in U for k in K)  # Revenue per book = 6
company2_cost = (
    gp.quicksum(
        variable_costs[(p, c)] * x2_pc[p, c, k]
        for p in P for c in C for k in K
    ) +
    gp.quicksum(
        fixed_costs[(p, c)] * y2_pc[p, c]
        for p in P for c in C
    ) +
    gp.quicksum(
        variable_costs[(c, u)] * x2_cu[c, u, k]
        for c in C for k in K for u in U
    ) +
    gp.quicksum(
        fixed_costs[(c, u)] * y2_cu[c, u]
        for c in C for u in U
    )
)
m2.setObjective(total_revenue_2 - company2_cost, GRB.MAXIMIZE)

# Constraints
# Supply constraints for printers
for i in P:
    for k in K:
        m2.addConstr(gp.quicksum(x2_pc[i, j, k] for j in C) <= printers[i][k - 1])

# Demand satisfaction for universities
for u in U:
    for k in K:
        m2.addConstr(gp.quicksum(x2_cu[i, u, k] for i in C) == universities[u][k - 1])

# Flow conservation for cross-docks
for i in C:
    for k in K:
        m2.addConstr(gp.quicksum(x2_pc[j, i, k] for j in P) == gp.quicksum(x2_cu[i, j, k] for j in U))

# Capacity constraints for printer-to-cross-dock connections
for i in P:
    for j in C:
        m2.addConstr(gp.quicksum(x2_pc[i, j, k] for k in K) <= crossdock_capacities[j] * y2_pc[i, j])

# Capacity constraints for cross-dock-to-university connections
for i in C:
    for u in U:
        m2.addConstr(
            gp.quicksum(x2_cu[i, u, k] for k in K) <=
            min(crossdock_capacities[i], sum(universities[u])) * y2_cu[i, u]
        )

# Linking flow to route usage
M = 10000  # Large constant
for i in P:
    for j in C:
        m2.addConstr(gp.quicksum(x2_pc[i, j, k] for k in K) <= M * y2_pc[i, j])
for i in C:
    for j in U:
        m2.addConstr(gp.quicksum(x2_cu[i, j, k] for k in K) <= M * y2_cu[i, j])

# Optimize the model
m2.optimize()

# Output results
if m2.status == GRB.OPTIMAL:
    print(f"Standalone Profit for BooksImport SE: {m2.objVal}")
    for var in m2.getVars():
        if var.X > 1e-6:  # Display only non-zero values
            print(f"{var.VarName}: {var.X}")

profit_company2_standalone = m2.objVal

# --------------------------------------------------
# Ex 2.1c
# --------------------------------------------------
MC_1 = 0.5 * (profit_joint - profit_company2_standalone) + 0.5 * (profit_company1_standalone - 0)
MC_2 = 0.5 * (profit_joint - profit_company1_standalone) + 0.5 * (profit_company2_standalone - 0)

# Output results
print("\n=== Results ===")
print(f"Standalone Profit - Company 1 (Uni Books BV): {profit_company1_standalone}")
print(f"Standalone Profit - Company 2 (Book Import SE): {profit_company2_standalone}")
print(f"Joint Profit (Collaboration): {profit_joint}")
print(f"Shapley Value Allocation (Share of joint profit) - UniBooks BV: {MC_1}")
print(f"Shapley Value Allocation (Share of joint profit) - BookImport SE: {MC_2}")

# --------------------------------------------------
# Ex 2.2b
# --------------------------------------------------
revenue_per_book = 6.0  # Revenue per book

# --------------------------------------------------
# Iterated best response algorithm (IBR) 
# --------------------------------------------------
# Initialize remaining supplies, capacities, and demand
remaining_supply = {p: {k: printers[p][k] for k in K} for p in P}
remaining_warehouse_cap = {w: warehouse_capacities[w] for w in W}
remaining_crossdock_cap = {c: crossdock_capacities[c] for c in C}
remaining_demand = {u: {k: universities[u][k] for k in K} for u in U}

# Track profits
profits_company1 = []
profits_company2 = []

def find_best_route_company1():
    best_profit = 0
    best_route = None
    for p in P:
        for w in W:
            for u in U:
                for k in K:
                    if remaining_demand[u][k] <= 0 or remaining_supply[p][k] <= 0 or remaining_warehouse_cap[w] <= 0:
                        continue
                    # Calculate max units possible
                    units = min(
                        remaining_supply[p][k],
                        remaining_warehouse_cap[w],
                        remaining_demand[u][k]
                    )
                    # Fixed costs
                    fixed_cost = fixed_costs.get((p, w), 0) + fixed_costs.get((w, u), 0)
                    # Variable costs
                    var_cost = (variable_costs.get((p, w), 0) + variable_costs.get((w, u), 0)) * units
                    # Revenue and profit
                    revenue = units * revenue_per_book
                    profit = revenue - fixed_cost - var_cost
                    if profit > best_profit:
                        best_profit = profit
                        best_route = (p, w, u, k, units)
    return best_route, best_profit

def find_best_route_company2():
    best_profit = 0
    best_route = None
    for p in P:
        for c in C:
            for u in U:
                for k in K:
                    if remaining_demand[u][k] <= 0 or remaining_supply[p][k] <= 0 or remaining_crossdock_cap[c] <= 0:
                        continue
                    # Calculate max units possible
                    units = min(
                        remaining_supply[p][k],
                        remaining_crossdock_cap[c],
                        remaining_demand[u][k]
                    )
                    # Fixed costs
                    fixed_cost = fixed_costs.get((p, c), 0) + fixed_costs.get((c, u), 0)
                    # Variable costs
                    var_cost = (variable_costs.get((p, c), 0) + variable_costs.get((c, u), 0)) * units
                    # Revenue and profit
                    revenue = units * revenue_per_book
                    profit = revenue - fixed_cost - var_cost
                    if profit > best_profit:
                        best_profit = profit
                        best_route = (p, c, u, k, units)
    return best_route, best_profit

# Run IBR iterations
iteration = 0
print("\n=== Iterated Best Response Algorithm (IBR) ===")
while True:
    iteration += 1
    print(f"\n=== Iteration {iteration} ===")
    company1_acted, company2_acted = False, False

    # Company 1's turn
    best_route1, profit1 = find_best_route_company1()
    if profit1 > 0:
        p, w, u, k, units = best_route1
        remaining_supply[p][k] -= units
        remaining_warehouse_cap[w] -= units
        remaining_demand[u][k] -= units
        profits_company1.append(profit1)
        company1_acted = True
        print(f"Company 1: {p}→{w}→{u} for Book {k+1}, Units: {units}, Profit: {profit1:.2f}")

    # Company 2's turn
    best_route2, profit2 = find_best_route_company2()
    if profit2 > 0:
        p, c, u, k, units = best_route2
        remaining_supply[p][k] -= units
        remaining_crossdock_cap[c] -= units
        remaining_demand[u][k] -= units
        profits_company2.append(profit2)
        company2_acted = True
        print(f"Company 2: {p}→{c}→{u} for Book {k+1}, Units: {units}, Profit: {profit2:.2f}")

    # Termination check
    if not company1_acted and not company2_acted:
        print("\nNo more profitable routes/Demand Satisfied Algorithm terminated.")
        break

# Results
print("\n=== Results (IBR) ===")
print(f"UniBooks BV Total Profit: {sum(profits_company1):.2f}")
print(f"BookImport SE Total Profit: {sum(profits_company2):.2f}")

# --------------------------------------------------
# 2.2d
# We are creating 3 different starting points for IBR, 
# based on shared demands
# --------------------------------------------------

# Define the scenarios to test: (Company1_split, Company2_split)
scenarios = [
    (0.5, 0.5),   # 50-50
    (0.7, 0.3),   # 70-30
    (0.3, 0.7)    # 30-70
]

def run_ibr_scenario(split_company1, split_company2):
    # Initialize remaining resources
    remaining_supply = {p: {k: printers[p][k] for k in K} for p in P}
    remaining_warehouse_cap = {w: warehouse_capacities[w] for w in W}
    remaining_crossdock_cap = {c: crossdock_capacities[c] for c in C}
    original_demand = {u: {k: universities[u][k] for k in K} for u in U}
    remaining_demand = copy.deepcopy(original_demand)
    
    # Initialize allowed demand for each company
    allowed_demand_company1 = {u: {k: original_demand[u][k] * split_company1 for k in K} for u in U}
    allowed_demand_company2 = {u: {k: original_demand[u][k] * split_company2 for k in K} for u in U}
    
    # Track taken demand per company
    taken_company1 = {u: {k: 0 for k in K} for u in U}
    taken_company2 = {u: {k: 0 for k in K} for u in U}
    
    # Track activated routes
    activated_pw = set()
    activated_wu = set()
    activated_pc = set()
    activated_cu = set()
    
    # Track profits
    profits_company1 = []
    profits_company2 = []
    
    iteration = 0
    while True:
        iteration += 1
        company1_acted = False
        company2_acted = False
        
        # Company 1's turn
        best_profit1 = 0
        best_route1 = None
        for p in P:
            for w in W:
                for u in U:
                    for k in K:
                        if (remaining_demand[u][k] <= 0 or 
                            remaining_supply[p][k] <= 0 or 
                            remaining_warehouse_cap[w] <= 0):
                            continue
                        # Calculate allowed units for Company 1
                        max_allowed = allowed_demand_company1[u][k] - taken_company1[u][k]
                        if max_allowed <= 0:
                            continue
                        units = min(
                            remaining_supply[p][k],
                            remaining_warehouse_cap[w],
                            remaining_demand[u][k],
                            max_allowed
                        )
                        # Calculate costs
                        fixed_cost = 0
                        if (p, w) not in activated_pw:
                            fixed_cost += fixed_costs.get((p, w), 0)
                        if (w, u) not in activated_wu:
                            fixed_cost += fixed_costs.get((w, u), 0)
                        var_cost = (variable_costs.get((p, w), 0) + variable_costs.get((w, u), 0)) * units
                        revenue = units * revenue_per_book
                        profit = revenue - fixed_cost - var_cost
                        if profit > best_profit1:
                            best_profit1 = profit
                            best_route1 = (p, w, u, k, units)
        
        if best_route1 and best_profit1 > 0:
            p, w, u, k, units = best_route1
            # Update resources
            remaining_supply[p][k] -= units
            remaining_warehouse_cap[w] -= units
            remaining_demand[u][k] -= units
            taken_company1[u][k] += units
            activated_pw.add((p, w))
            activated_wu.add((w, u))
            profits_company1.append(best_profit1)
            company1_acted = True
        
        # Company 2's turn
        best_profit2 = 0
        best_route2 = None
        for p in P:
            for c in C:
                for u in U:
                    for k in K:
                        if (remaining_demand[u][k] <= 0 or 
                            remaining_supply[p][k] <= 0 or 
                            remaining_crossdock_cap[c] <= 0):
                            continue
                        # Calculate allowed units for Company 2
                        max_allowed = allowed_demand_company2[u][k] - taken_company2[u][k]
                        if max_allowed <= 0:
                            continue
                        units = min(
                            remaining_supply[p][k],
                            remaining_crossdock_cap[c],
                            remaining_demand[u][k],
                            max_allowed
                        )
                        # Calculate costs
                        fixed_cost = 0
                        if (p, c) not in activated_pc:
                            fixed_cost += fixed_costs.get((p, c), 0)
                        if (c, u) not in activated_cu:
                            fixed_cost += fixed_costs.get((c, u), 0)
                        var_cost = (variable_costs.get((p, c), 0) + variable_costs.get((c, u), 0)) * units
                        revenue = units * revenue_per_book
                        profit = revenue - fixed_cost - var_cost
                        if profit > best_profit2:
                            best_profit2 = profit
                            best_route2 = (p, c, u, k, units)
        
        if best_route2 and best_profit2 > 0:
            p, c, u, k, units = best_route2
            # Update resources
            remaining_supply[p][k] -= units
            remaining_crossdock_cap[c] -= units
            remaining_demand[u][k] -= units
            taken_company2[u][k] += units
            activated_pc.add((p, c))
            activated_cu.add((c, u))
            profits_company2.append(best_profit2)
            company2_acted = True
        
        # Termination check
        if not company1_acted and not company2_acted:
            break
    
    total_profit1 = sum(profits_company1)
    total_profit2 = sum(profits_company2)
    return total_profit1, total_profit2

print(f"\n{'='*50}")
print("Starting IBR from 3 different scenarios")
print(f"{'='*50}")
# Run all scenarios and print results
for split1, split2 in scenarios:
    print(f"\n{'='*50}")
    print(f"Scenario: UniBooks BV sees {split1*100}%, BookImport SE sees {split2*100}%")
    profit1, profit2 = run_ibr_scenario(split1, split2)
    print(f"UniBooks BV Total Profit: {profit1:.2f}")
    print(f"BookImport SE Total Profit: {profit2:.2f}")
    print(f"{'='*50}")

