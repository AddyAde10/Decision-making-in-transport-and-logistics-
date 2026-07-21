import gurobipy as gp
from gurobipy import GRB

def model():

    # Units and compositions data
    unit_types = ["PL3", "PL4"]
    capacity_per_unit = {"PL3": 400, "PL4": 600}   # seats per unit
    cost_per_unit     = {"PL3": 310000, "PL4": 380000}  # annual cost per unit
    length_per_unit   = {"PL3": 70,     "PL4": 100}     # length in meters per unit

    # All possible compositions p in P
    # found out from 2.1a and 2.1b
    compositions_data = {
        "PL3-PL3": {
            "units": (2, 0), # number of PL3 and PL4 units in the composition
            "length": 140,   # total length of the composition
        },
        "PL3-PL4": {
            "units": (1, 1),
            "length": 170,
        },
        "PL4-PL4": {
            "units": (0, 2),
            "length": 200,
        },
        "PL3-PL3-PL3": {
            "units": (3, 0),
            "length": 210,
        },
        "PL3-PL3-PL4": {
            "units": (2, 1),
            "length": 240,
        },
        "PL3-PL4-PL4": {
            "units": (1, 2),
            "length": 270,
        },
        "PL4-PL4-PL4": {
            "units": (0, 3),
            "length": 300,
        }
    }

    # Compute cost and capacity from the unit composition
    for comp, dat in compositions_data.items():
        nPL3, nPL4 = dat["units"]
        comp_cost     = nPL3 * cost_per_unit["PL3"] + nPL4 * cost_per_unit["PL4"]
        comp_capacity = nPL3 * capacity_per_unit["PL3"] + nPL4 * capacity_per_unit["PL4"]
        compositions_data[comp]["cost"]     = comp_cost
        compositions_data[comp]["capacity"] = comp_capacity

    # Maximum platform length for each line (same for North/South).
    platform_length = {
        "500":  300,
        "600":  300,
        "700":  300,
        "1700": 200,
        "1800": 300
    }

    # Demand and number of trains per line-direction
    total_demand = {
        "500_South":   810,
        "500_North":  1235,
        "600_South":   890,
        "600_North":  1055,
        "700_South":   780,
        "700_North":   850,
        "1700_South":  540,
        "1700_North":  750,
        "1800_South":  670,
        "1800_North":  900,
    }

    num_trips = {
        "500_South": 3,
        "500_North": 3,
        "600_South": 2,
        "600_North": 3,
        "700_South": 1,
        "700_North": 1,
        "1700_South": 1,
        "1700_North": 1,
        "1800_South": 1,
        "1800_North": 1,
    }

    # Solving
    T = []
    train_demand = {}   
    train_platform = {} 

    # Construct a unique train ID for each trip of each line-direction so that T is the union of all individual train runs.
    train_id = 0
    for ld, n_trains in num_trips.items():
        line_str = ld.split("_")[0]    
        # For each repeated train
        for i in range(n_trains):
            t_name = f"{ld}_{i+1}"  # a label for the train
            T.append(t_name)
            # Each train has the same demand (per the problem statement)
            train_demand[t_name] = total_demand[ld]
            # Platform length constraint for that line
            train_platform[t_name] = platform_length[line_str]

    # GUROBI MODEL

    model = gp.Model("Train_Composition_Implementation")

    # Decision variables: X[t,p] in {0,1}
    # For each train t in T and composition p in P
    X = {}
    for t in T:
        for p in compositions_data:
            X[t, p] = model.addVar(vtype=GRB.BINARY, name=f"X_{t}_{p}") # binary constraint

    model.update()

    # For line "1700", only allow {PL3-PL3, PL3-PL4, PL4-PL4}.
    # Force X[t,p] = 0 for any other composition if line is 1700.
    for t in T:
        line_str = t.split("_")[0]  # e.g. '1700'
        if line_str == "1700":
            for p in compositions_data:
                if p not in ["PL3-PL3", "PL3-PL4", "PL4-PL4"]:
                    X[t, p].ub = 0  # disallow

    # OBJECTIVE FUNCTION
    obj = gp.quicksum(compositions_data[p]["cost"] * X[t, p] for t in T for p in compositions_data)
    model.setObjective(obj, GRB.MINIMIZE)

    # CONSTRAINTS

    # Composition constraints
    for t in T:
        model.addConstr(gp.quicksum(X[t, p] for p in compositions_data) == 1,
                        name=f"SingleComposition_{t}")

    # Seating capacity constraint
    for t in T:
        model.addConstr(gp.quicksum(compositions_data[p]["capacity"] * X[t, p] for p in compositions_data)
                        >= train_demand[t],
                        name=f"Capacity_{t}")

    # Platform length constraint
    for t in T:
        model.addConstr(gp.quicksum(compositions_data[p]["length"] * X[t, p] for p in compositions_data)
                        <= train_platform[t],
                        name=f"PlatformLength_{t}")

    # Rolling stock balance constraint:

    # Create expressions for NPL3 and NPL4
    NPL3 = gp.LinExpr()
    NPL4 = gp.LinExpr()

    for t in T:
        for p, dat in compositions_data.items():
            nPL3, nPL4 = dat["units"]
            NPL3.addTerms(nPL3, X[t, p])
            NPL4.addTerms(nPL4, X[t, p])

    model.addConstr(NPL3 <= 1.25 * NPL4, name="Balance_PL3_le_125pct_PL4")
    model.addConstr(NPL4 <= 1.25 * NPL3, name="Balance_PL4_le_125pct_PL3")

    # solve the model
    model.setParam("OutputFlag", 1)  # set to 0 to suppress solver output
    model.optimize()

    # Print results
    if model.status == GRB.OPTIMAL:
        print(f"\nOptimal objective value (Total Annual Cost): {model.objVal:,.0f} EUR\n")
        
        # Calculate the final count of PL3 and PL4 used
        pl3_used = 0
        pl4_used = 0
        
        # Print solution details
        for t in T:
            for p in compositions_data:
                if X[t, p].x > 0.5:  # chosen composition
                    print(f"Train {t} assigned composition {p}")
                    nPL3, nPL4 = compositions_data[p]["units"]
                    pl3_used += nPL3
                    pl4_used += nPL4
        
        print(f"\nTotal PL3 units used: {pl3_used}")
        print(f"Total PL4 units used: {pl4_used}")

    else:
        print("No optimal solution found. Model status:", model.status)


if __name__ == "__main__":
    model()
