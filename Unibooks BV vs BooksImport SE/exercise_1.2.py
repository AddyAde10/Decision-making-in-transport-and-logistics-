from gurobipy import Model, GRB, quicksum
import pandas as pd
from itertools import combinations
import numpy as np
import graphviz

### 1.2 (a) ###
print("1.2 (a)")

# Load data
demand_data = pd.read_excel('demanddata.xlsx')
fixed_costs_df = pd.read_excel('fixedcosts.xlsx', index_col=0)
variable_costs_df = pd.read_excel('variablecosts.xlsx', index_col=0)

# Extract supply and demand columns
supply_columns = [col for col in demand_data.columns if "Supply book" in col]
demand_columns = [col for col in demand_data.columns if "Demand book" in col]

# Create supply and demand dictionaries
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'University'].iterrows()
}

# Convert costs to dictionaries
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Books list
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Create sets for printers, warehouses, and universities
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Warehouse']['Location'].tolist()
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist()

# Model initialization
model = Model("MultiUniversityTransport")

# Decision variables
x_pw = model.addVars(
    printers_list, warehouses_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_pw"
)

x_wu = model.addVars(
    warehouses_list, universities_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_wu"
)

y_pw = model.addVars(
    printers_list, warehouses_list,
    vtype=GRB.BINARY,
    name="y_pw"
)

y_wu = model.addVars(
    warehouses_list, universities_list,
    vtype=GRB.BINARY,
    name="y_wu"
)

# Objective function: Minimize fixed and variable costs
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

# Constraints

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

# Linking constraints between x and y for P to W
for (i, j, k) in x_pw.keys():
    model.addConstr(
        x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
    )

# Linking constraints between x and y for W to U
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

    # Output leftover supply and unmet demand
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

    # Calculate total cost per university
    university_costs = {}

    for u in universities_list:
        total_fixed_cost = sum(fixed_costs_dict[w][u] * y_wu[w, u].x for w in warehouses_list)
        total_variable_cost = sum(variable_costs_dict[w][u] * x_wu[w, u, k].x for w in warehouses_list for k in books_list)

        # Consider the costs from printers to warehouses for books received by the university
        for w in warehouses_list:
            for k in books_list:
                books_received = x_wu[w, u, k].x  # Books delivered to the university from the warehouse
                if books_received > 1e-6:  # Consider only significant amounts
                    for p in printers_list:
                        books_supplied = x_pw[p, w, k].x  # Books supplied from printer to warehouse
                        if books_supplied > 1e-6:
                            # Proportionally distribute printer to warehouse costs based on university share
                            proportion = books_received / books_supplied if books_supplied > 0 else 0
                            total_fixed_cost += fixed_costs_dict[p][w] * y_pw[p, w].x
                            total_variable_cost += proportion * variable_costs_dict[p][w] * x_pw[p, w, k].x

        # Store total cost for the university
        university_costs[u] = total_fixed_cost + total_variable_cost

    # Print the total cost per university
    print("\nTotal Cost per University (Including Printer to Warehouse Costs):")
    for u, cost in university_costs.items():
        print(f"University {u}: {cost:.2f}")

else:
    print("No optimal solution found.")


### 1.2 (c) ###
print("1.2 (c)")

def shapley_values_func(universities, total_cost, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict):
    n = len(universities)
    shapley_values = {u: 0 for u in universities}
    
    # Calculate marginal contributions for each coalition
    for coalition_size in range(1, n + 1):
        for coalition in combinations(universities, coalition_size):
            coalition_cost = calculate_cost_for_coalition(
                coalition, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
            )
            
            for u in coalition:
                smaller_coalition = tuple(x for x in coalition if x != u)
                smaller_coalition_cost = calculate_cost_for_coalition(
                    smaller_coalition, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
                )
                
                marginal_contribution = coalition_cost - smaller_coalition_cost
                shapley_values[u] += marginal_contribution / (n * np.math.comb(n - 1, len(smaller_coalition)))
    
    # Return the Shapley values
    return shapley_values

def calculate_cost_for_coalition(coalition, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict):
    # Modify demand_dict to consider only universities in the coalition
    reduced_demand_dict = {u: demand_dict[u] for u in coalition}

    # Create a temporary model
    temp_model = model.copy()
    temp_model.reset()
    
    # Update constraints for the reduced coalition
    for u in demand_dict.keys():
        if u not in coalition:
            for k in demand_dict[u].keys():
                temp_model.remove(temp_model.getConstrByName(f"Demand_{u}_{k}"))
    
    # Optimize the model
    temp_model.optimize()
    
    if temp_model.status == GRB.OPTIMAL:
        return temp_model.objVal
    else:
        return float("inf")

# Calculate shapley values
shapley_values = shapley_values_func(
    universities_list, total_cost, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
)

# Allocated costs from part (a)
allocated_costs = {
    "U1": 434.09,
    "U2": 414.65,
    "U3": 387.44,
    "U4": 253.36,
    "U5": 477.08,
}

# Output results
print("Shapley Values (Fair Distribution of Costs):")
total_shapley_value = sum(shapley_values.values())
for university, value in shapley_values.items():
    difference = value - allocated_costs[university]
    print(f"{university}: Shapley Value = {value:.2f}, Difference = {difference:.2f}")

print(f"\nSum of all Shapley Values: {total_shapley_value:.2f}")



### 1.2 (d)###
print("1.2 (d)")

# Extract supply and demand columns
supply_columns = [col for col in demand_data.columns if "Supply book" in col]
demand_columns = [col for col in demand_data.columns if "Demand book" in col]

# Create supply and demand dictionaries
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'University'].iterrows()
}

# Convert costs to dictionaries
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Books list
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Create sets for printers, warehouses, and universities
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Warehouse']['Location'].tolist()
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist()

routes_total = []

# Run the model for each university separately
for selected_university in universities_list:
    print(f"\nRunning optimization for: {selected_university}")

    # Model initialization
    model = Model("SingleUniversityTransport")

    # Decision variables
    x_pw = model.addVars(
        printers_list, warehouses_list, books_list,
        vtype=GRB.CONTINUOUS,
        name="x_pw"
    )

    x_wu = model.addVars(
        warehouses_list, [selected_university], books_list,
        vtype=GRB.CONTINUOUS,
        name="x_wu"
    )

    y_pw = model.addVars(
        printers_list, warehouses_list,
        vtype=GRB.BINARY,
        name="y_pw"
    )

    y_wu = model.addVars(
        warehouses_list, [selected_university],
        vtype=GRB.BINARY,
        name="y_wu"
    )

    # Objective function: Minimize fixed and variable costs
    model.setObjective(
        quicksum(
            variable_costs_dict[i][j] * x_pw[i, j, k]
            for (i, j, k) in x_pw.keys()
        ) + quicksum(
            variable_costs_dict[j][selected_university] * x_wu[j, selected_university, k]
            for (j, selected_university, k) in x_wu.keys()
        ) + quicksum(
            fixed_costs_dict[i][j] * y_pw[i, j]
            for (i, j) in y_pw.keys()
        ) + quicksum(
            fixed_costs_dict[j][selected_university] * y_wu[j, selected_university]
            for (j, selected_university) in y_wu.keys()
        ),
        GRB.MINIMIZE
    )

    # Constraints

    # Supply constraints
    for p in printers_list:
        for k in books_list:
            model.addConstr(
                quicksum(x_pw[p, w, k] for w in warehouses_list) <= supply_dict[p].get(k, 0),
                name=f"Supply_{p}_{k}"
            )

    # Demand constraint for the selected university
    for k in books_list:
        model.addConstr(
            quicksum(x_wu[w, selected_university, k] for w in warehouses_list) >= demand_dict[selected_university].get(k, 0),
            name=f"Demand_{selected_university}_{k}"
        )

    # Flow balance constraints for warehouses
    for w in warehouses_list:
        for k in books_list:
            model.addConstr(
                quicksum(x_pw[p, w, k] for p in printers_list) ==
                quicksum(x_wu[w, selected_university, k] for selected_university in [selected_university]),
                name=f"Flow_{w}_{k}"
            )

    # Linking constraints between x and y for P to W
    for (i, j, k) in x_pw.keys():
        model.addConstr(
            x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
        )

    # Linking constraints between x and y for W to U
    for (j, selected_university, k) in x_wu.keys():
        model.addConstr(
            x_wu[j, selected_university, k] <= y_wu[j, selected_university] * demand_dict.get(selected_university, {}).get(k, 0),
            name=f"Link_wu_{j}_{selected_university}_{k}"
        )

    # Optimize
    model.optimize()

    # Results
    if model.status == GRB.OPTIMAL:
        print("Optimal solution found:")
        total_cost = model.objVal
        print(f"\nTotal Cost for {selected_university}: {total_cost:.2f}")

        # Output route details
        routes_pw = [
            (i, j, k, x_pw[i, j, k].x)
            for (i, j, k) in x_pw.keys() if x_pw[i, j, k].x > 1e-6
        ]
        routes_wu = [
            (j, selected_university, k, x_wu[j, selected_university, k].x)
            for (j, selected_university, k) in x_wu.keys() if x_wu[j, selected_university, k].x > 1e-6
        ]

        print("\nRoutes P to W:")
        print(pd.DataFrame(routes_pw, columns=["From", "To", "Book Type", "Volume"]))

        print("\nRoutes W to U:")
        print(pd.DataFrame(routes_wu, columns=["From", "To", "Book Type", "Volume"]))

        routes_total.append(pd.DataFrame(routes_pw, columns=["From", "To", "Book Type", "Volume"])) #[["From", "To"]].drop_duplicates())
        routes_total.append(pd.DataFrame(routes_wu, columns=["From", "To", "Book Type", "Volume"])) #[["From", "To"]].drop_duplicates())


        # Output leftover supply and unmet demand
        leftover_supply = []
        unmet_demand = []

        for p in printers_list:
            for k in books_list:
                supplied = sum(x_pw[p, w, k].x for w in warehouses_list)
                available = supply_dict[p].get(k, 0)
                if supplied < available:
                    leftover_supply.append((p, k, available - supplied))

        for k in books_list:
            demanded = demand_dict[selected_university].get(k, 0)
            fulfilled = sum(x_wu[w, selected_university, k].x for w in warehouses_list)
            if fulfilled < demanded:
                unmet_demand.append((selected_university, k, demanded - fulfilled))

        if leftover_supply:
            print("\nLeftover Supply:")
            print(pd.DataFrame(leftover_supply, columns=["Printer", "Book Type", "Leftover Supply"]))

        if unmet_demand:
            print("\nUnmet Demand:")
            print(pd.DataFrame(unmet_demand, columns=["University", "Book Type", "Unmet Demand"]))

    else:
        print(f"No optimal solution found for {selected_university}.")

print(routes_total)

print("\nAll unique routes used by all universities:")
print(pd.concat(routes_total).drop_duplicates().reset_index(drop=True))


# Routes if the model is run for all universities together
routes_all_together = {
    'P1': {'W2': 1, 'W1': 1},
    'P2': {'W2': 1},
    'P3': {'W2': 1},
    'W1': {'U2': 1, 'U3': 1, 'U4': 1, 'U5': 1},
    'W2': {'U1': 1, 'U2': 1, 'U3': 1, 'U4': 1, 'U5': 1}
}

# Routes if the model is run for all universities individually
routes_individual = {
    'P1': {'W1': 4, 'W2': 1},
    'P2': {'W2': 5},
    'P3': {'W2': 5},
    'W1': {'U2': 1, 'U3': 1, 'U4': 1, 'U5': 1},
    'W2': {'U1': 1, 'U2': 1, 'U3': 1, 'U4': 1, 'U5': 1}
}

# Function to generate a flow chart
def flow_chart_func(routes_data, title):
    dot = graphviz.Digraph(comment=title)
    
    # Add nodes for P, W, and U
    for p in ['P1', 'P2', 'P3']:
        dot.node(p)
    for w in ['W1', 'W2']:
        dot.node(w)
    for u in ['U1', 'U2', 'U3', 'U4', 'U5']:
        dot.node(u)
    
    # Add edges for P -> W connections and W -> U connections
    for p, w_dict in routes_data.items():
        if p in ['P1', 'P2', 'P3']:
            for w, count in w_dict.items():
                dot.edge(p, w, label=str(count))
        if p in ['W1', 'W2']:
            for u, count in w_dict.items():
                dot.edge(p, u, label=str(count))

    # Render and display the graph
    dot.render(filename='flow_chart', view=True)

# Generate flow chart for routes_all_together
flow_chart_func(routes_all_together, 'Routes All Together')

# Generate flow chart for routes_individual
flow_chart_func(routes_individual, 'Routes Individual')



### 1.2 (e) ###
print("1.2 (e)")

# Extract supply and demand columns
supply_columns = [col for col in demand_data.columns if "Supply book" in col]
demand_columns = [col for col in demand_data.columns if "Demand book" in col]

# Create supply and demand dictionaries
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'University'].iterrows()
}

# Convert costs to dictionaries
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Books list
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Create sets for printers, warehouses, and universities
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Crossdock']['Location'].tolist()
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist()

# Model initialization
model = Model("MultiUniversityTransport")

# Decision variables
x_pw = model.addVars(
    printers_list, warehouses_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_pw"
)

x_wu = model.addVars(
    warehouses_list, universities_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_wu"
)

y_pw = model.addVars(
    printers_list, warehouses_list,
    vtype=GRB.BINARY,
    name="y_pw"
)

y_wu = model.addVars(
    warehouses_list, universities_list,
    vtype=GRB.BINARY,
    name="y_wu"
)

# Objective function: Minimize fixed and variable costs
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

# Constraints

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

# Linking constraints between x and y for P to W
for (i, j, k) in x_pw.keys():
    model.addConstr(
        x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
    )

# Linking constraints between x and y for W to U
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

    # Output leftover supply and unmet demand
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

    # Calculate total cost per university
    university_costs = {}

    for u in universities_list:
        total_fixed_cost = sum(fixed_costs_dict[w][u] * y_wu[w, u].x for w in warehouses_list)
        total_variable_cost = sum(variable_costs_dict[w][u] * x_wu[w, u, k].x for w in warehouses_list for k in books_list)

        # Consider the costs from printers to warehouses for books received by the university
        for w in warehouses_list:
            for k in books_list:
                books_received = x_wu[w, u, k].x  # Books delivered to the university from the warehouse
                if books_received > 1e-6:  # Consider only significant amounts
                    for p in printers_list:
                        books_supplied = x_pw[p, w, k].x  # Books supplied from printer to warehouse
                        if books_supplied > 1e-6:
                            # Proportionally distribute printer to warehouse costs based on university share
                            proportion = books_received / books_supplied if books_supplied > 0 else 0
                            total_fixed_cost += fixed_costs_dict[p][w] * y_pw[p, w].x
                            total_variable_cost += proportion * variable_costs_dict[p][w] * x_pw[p, w, k].x

        # Store total cost for the university
        university_costs[u] = total_fixed_cost + total_variable_cost

    # Print the total cost per university
    print("\nTotal Cost per University (Including Printer to Warehouse Costs):")
    for u, cost in university_costs.items():
        print(f"University {u}: {cost:.2f}")

else:
    print("No optimal solution found.")



# Call the function
shapley_values = shapley_values_func(
    universities_list, total_cost, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
)

# Allocated costs from new model
allocated_costs = {
    "U1": 468.21,
    "U2": 416.44,
    "U3": 221.98,
    "U4": 264.45,
    "U5": 328.68,
}


# Output results
print("Shapley Values (Fair Distribution of Costs):")
total_shapley_value = sum(shapley_values.values())
for university, value in shapley_values.items():
    difference = value - allocated_costs[university]
    print(f"{university}: Shapley Value = {value:.2f}")


### 1.2 (f) ###
print("1.2 (f)")

# Cost allocation for Uni Books B.V.
print("Uni Books B.V.")

# Extract supply and demand columns
supply_columns = [col for col in demand_data.columns if "Supply book" in col]
demand_columns = [col for col in demand_data.columns if "Demand book" in col]

# Create supply and demand dictionaries
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])}
    for _, row in demand_data[(demand_data['Type'] == 'University') & (demand_data['Location'].isin(['U2', 'U3']))].iterrows()
}

print("Demand Dictionary Keys:", demand_dict.keys())


# Convert costs to dictionaries
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Books list
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Create sets for printers, warehouses, and universities
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Warehouse']['Location'].tolist()
universities_list = ['U2', 'U3']

# Model initialization
model = Model("MultiUniversityTransport")

# Decision variables
x_pw = model.addVars(
    printers_list, warehouses_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_pw"
)

x_wu = model.addVars(
    warehouses_list, universities_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_wu"
)

y_pw = model.addVars(
    printers_list, warehouses_list,
    vtype=GRB.BINARY,
    name="y_pw"
)

y_wu = model.addVars(
    warehouses_list, universities_list,
    vtype=GRB.BINARY,
    name="y_wu"
)

# Objective function: Minimize fixed and variable costs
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

# Constraints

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

# Linking constraints between x and y for P to W
for (i, j, k) in x_pw.keys():
    model.addConstr(
        x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
    )

# Linking constraints between x and y for W to U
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

    # Output leftover supply and unmet demand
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

    # Calculate total cost per university
    university_costs = {}

    for u in universities_list:
        total_fixed_cost = sum(fixed_costs_dict[w][u] * y_wu[w, u].x for w in warehouses_list)
        total_variable_cost = sum(variable_costs_dict[w][u] * x_wu[w, u, k].x for w in warehouses_list for k in books_list)

        # Consider the costs from printers to warehouses for books received by the university
        for w in warehouses_list:
            for k in books_list:
                books_received = x_wu[w, u, k].x  # Books delivered to the university from the warehouse
                if books_received > 1e-6:  # Consider only significant amounts
                    for p in printers_list:
                        books_supplied = x_pw[p, w, k].x  # Books supplied from printer to warehouse
                        if books_supplied > 1e-6:
                            # Proportionally distribute printer to warehouse costs based on university share
                            proportion = books_received / books_supplied if books_supplied > 0 else 0
                            total_fixed_cost += fixed_costs_dict[p][w] * y_pw[p, w].x
                            total_variable_cost += proportion * variable_costs_dict[p][w] * x_pw[p, w, k].x

        # Store total cost for the university
        university_costs[u] = total_fixed_cost + total_variable_cost

    # Print the total cost per university
    print("\nTotal Cost per University (Including Printer to Warehouse Costs):")
    for u, cost in university_costs.items():
        print(f"University {u}: {cost:.2f}")

else:
    print("No optimal solution found.")


universities_list = ['U2', 'U3']
total_cost = 704.38

# Call the function
shapley_values = shapley_values_func(
    universities_list, total_cost, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
)


# Allocated costs from new model
allocated_costs = {
    "U2": 414.65,
    "U3": 387.44

}


# Output results
print("Shapley Values (Fair Distribution of Costs):")
total_shapley_value = sum(shapley_values.values())
for university, value in shapley_values.items():
    difference = value - allocated_costs[university]
    print(f"{university}: Shapley Value = {value:.2f}")

print(total_shapley_value)



# Cost allocation for Book Import SE
print("Book Import SE")
# Load data
demand_data = pd.read_excel('demanddata.xlsx')
fixed_costs_df = pd.read_excel('fixedcosts.xlsx', index_col=0)
variable_costs_df = pd.read_excel('variablecosts.xlsx', index_col=0)

# Extract supply and demand columns
supply_columns = [col for col in demand_data.columns if "Supply book" in col]
demand_columns = [col for col in demand_data.columns if "Demand book" in col]

# Create supply and demand dictionaries
supply_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(supply_columns) if not pd.isna(row[col])}
    for _, row in demand_data[demand_data['Type'] == 'Printer'].iterrows()
}
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])}
    for _, row in demand_data[(demand_data['Type'] == 'University') & (demand_data['Location'].isin(['U1', 'U4','U5']))].iterrows()
}
# Convert costs to dictionaries
fixed_costs_dict = fixed_costs_df.to_dict()
variable_costs_dict = variable_costs_df.to_dict()

# Books list
books_list = [f"book {i+1}" for i in range(len(supply_columns))]

# Create sets for printers, warehouses, and universities
printers_list = demand_data[demand_data['Type'] == 'Printer']['Location'].tolist()
warehouses_list = demand_data[demand_data['Type'] == 'Crossdock']['Location'].tolist()
universities_list = ['U1', 'U4','U5']

# Model initialization
model = Model("MultiUniversityTransport")

# Decision variables
x_pw = model.addVars(
    printers_list, warehouses_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_pw"
)

x_wu = model.addVars(
    warehouses_list, universities_list, books_list,
    vtype=GRB.CONTINUOUS,
    name="x_wu"
)

y_pw = model.addVars(
    printers_list, warehouses_list,
    vtype=GRB.BINARY,
    name="y_pw"
)

y_wu = model.addVars(
    warehouses_list, universities_list,
    vtype=GRB.BINARY,
    name="y_wu"
)

# Objective function: Minimize fixed and variable costs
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

# Constraints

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

# Linking constraints between x and y for P to W
for (i, j, k) in x_pw.keys():
    model.addConstr(
        x_pw[i, j, k] <= y_pw[i, j] * supply_dict.get(i, {}).get(k, 0), name=f"Link_pw_{i}_{j}_{k}"
    )

# Linking constraints between x and y for W to U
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

    # Output leftover supply and unmet demand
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

    # Calculate total cost per university
    university_costs = {}

    for u in universities_list:
        total_fixed_cost = sum(fixed_costs_dict[w][u] * y_wu[w, u].x for w in warehouses_list)
        total_variable_cost = sum(variable_costs_dict[w][u] * x_wu[w, u, k].x for w in warehouses_list for k in books_list)

        # Consider the costs from printers to warehouses for books received by the university
        for w in warehouses_list:
            for k in books_list:
                books_received = x_wu[w, u, k].x  # Books delivered to the university from the warehouse
                if books_received > 1e-6:  # Consider only significant amounts
                    for p in printers_list:
                        books_supplied = x_pw[p, w, k].x  # Books supplied from printer to warehouse
                        if books_supplied > 1e-6:
                            # Proportionally distribute printer to warehouse costs based on university share
                            proportion = books_received / books_supplied if books_supplied > 0 else 0
                            total_fixed_cost += fixed_costs_dict[p][w] * y_pw[p, w].x
                            total_variable_cost += proportion * variable_costs_dict[p][w] * x_pw[p, w, k].x

        # Store total cost for the university
        university_costs[u] = total_fixed_cost + total_variable_cost

    # Print the total cost per university
    print("\nTotal Cost per University (Including Printer to Warehouse Costs):")
    for u, cost in university_costs.items():
        print(f"University {u}: {cost:.2f}")

else:
    print("No optimal solution found.")


    universities_list = ['U1', 'U4','U5']
total_cost = 919.07

# Call the function
shapley_values = shapley_values_func(
    universities_list, total_cost, model, demand_dict, supply_dict, variable_costs_dict, fixed_costs_dict
)


# Allocated costs from new model
allocated_costs = {
    "U1": 468.21,
    "U4": 282.18,
    "U5": 328.68

}

# Output results
print("Shapley Values (Fair Distribution of Costs):")
total_shapley_value = sum(shapley_values.values())
for university, value in shapley_values.items():
    difference = value - allocated_costs[university]
    print(f"{university}: Shapley Value = {value:.2f}")

print(total_shapley_value)