import math
from gurobipy import Model, GRB, quicksum

# Total demand for each line and direction (D_ld) 
total_demand = {
    "500_South": 810,
    "500_North": 1235,
    "600_South": 890,
    "600_North": 1055,
    "700_South": 780,
    "700_North": 850,
    "1700_South": 540,
    "1700_North": 750,
    "1800_South": 670,
    "1800_North": 900,
}

# Number of cross-trains in each line and direction (n_ld) 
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

# Demand for each train (D_t)
demand_per_trip = {}
for line_direction, demand in total_demand.items():
    if line_direction in num_trips:
        # Dividing total demand by number of trips
        demand_per_trip[line_direction] = math.ceil(demand / num_trips[line_direction]) # Round up to the nearest interger

# Associating each train with the respective demand
trips = {}
for line_direction, demand in demand_per_trip.items():
    line, direction = line_direction.split("_")
    for trip_num in range(1, num_trips[line_direction] + 1):
        trip_name = f"{line}_{direction}_{trip_num}"
        trips[trip_name] = demand

# Print the trip and demand associations
for trip, demand in trips.items():
    print(f"{trip}: {demand:.2f}")


import math

# Input Data
U = ["PL3", "PL4"]  # Train unit types
C = {"PL3": 400, "PL4": 600}  # Capacity
f = {"PL3": 310000, "PL4": 380000}  # Annual cost
L_u = {"PL3": 70, "PL4": 100}  # Length
L_l = {"500": 300, "600": 300, "700": 300, "1700": 200, "1800": 300}  # Platform length

# Total demand for each line and direction (D_ld) 
total_demand = {
    "500_South": 810,
    "500_North": 1235,
    "600_South": 890,
    "600_North": 1055,
    "700_South": 780,
    "700_North": 850,
    "1700_South": 540,
    "1700_North": 750,
    "1800_South": 670,
    "1800_North": 900,
}

# Number of cross-trains in each line and direction (n_ld)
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

# Demand for each train (D_t)
demand_per_trip = {}
for line_direction, demand in total_demand.items():
    if line_direction in num_trips:
        # Dividing total demand by number of trips
        demand_per_trip[line_direction] = math.ceil(demand / num_trips[line_direction])  # Round up to the nearest integer

# Associating each train with the respective demand
trips = {}
for line_direction, demand in demand_per_trip.items():
    line, direction = line_direction.split("_")
    for trip_num in range(1, num_trips[line_direction] + 1):
        trip_name = f"{line}_{direction}_{trip_num}"
        trips[trip_name] = demand

# Print the trip and demand associations
for trip, demand in trips.items():
    print(f"{trip}: {demand:.2f}")

# Set P
P = {}

# Length of each composition
P["PL3-PL3"] = L_u["PL3"] + L_u["PL3"]  
P["PL3-PL4"] = L_u["PL3"] + L_u["PL4"]  
P["PL4-PL4"] = L_u["PL4"] + L_u["PL4"] 
P["PL3-PL3-PL3"] = L_u["PL3"] + L_u["PL3"] + L_u["PL3"]  
P["PL3-PL3-PL4"] = L_u["PL3"] + L_u["PL3"] + L_u["PL4"]  
P["PL3-PL4-PL4"] = L_u["PL3"] + L_u["PL4"] + L_u["PL4"] 
P["PL4-PL4-PL4"] = L_u["PL4"] + L_u["PL4"] + L_u["PL4"]  

# Print the compositions and their lengths
for composition, length in P.items():
    print(f"Composition {composition}: Length {length} meters")

# Final composition set P
print(f"\nFinal set P: {P}")

