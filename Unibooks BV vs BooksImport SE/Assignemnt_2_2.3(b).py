#!/usr/bin/env python
# coding: utf-8

# In[ ]:


# Import important packages required
from gurobipy import Model, GRB, quicksum
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Load data from excel files given to us
demand_data = pd.read_excel('demanddata.xlsx')
fixed_costs_df = pd.read_excel('fixedcosts.xlsx', index_col=0)
variable_costs_df = pd.read_excel('variablecosts.xlsx', index_col=0)

# Since the books are split into supply and demand, extract respectively
supply_columns = [col for col in demand_data.columns if "Supply book" in col] # Supply books here
demand_columns = [col for col in demand_data.columns if "Demand book" in col] # Demand books here

# Create important dictionaries that will be needed to iterate during optimization
universities_list = demand_data[demand_data['Type'] == 'University']['Location'].tolist() # We need only demand here!
demand_dict = {
    row['Location']: {f"book {i+1}": row[col] for i, col in enumerate(demand_columns) if not pd.isna(row[col])} # This format of extraction does not give 'Key error'!
    for _, row in demand_data[demand_data['Type'] == 'University'].iterrows()
}

# Aggregate total demand for each university
total_demand_per_university = {
    u: sum(demand_dict[u].values()) for u in universities_list
}

# Sensitivity analysis for delivery fee fraction z
def sensitivity_analysis(z_values, total_demand_per_university):
    results = []
    for z in z_values:
        total_revenue = 0
        for u, demand in total_demand_per_university.items():
            market_share = 0.5 + (1 - z) / 2  # Market share for Uni Books as given
            revenue = market_share * demand * z  # Revenue for Uni Books calculated, logic explained in report!
            total_revenue += revenue
        results.append((z, total_revenue))
    return results

# Range of 'z' defined here
z_values = np.arange(0.5, 1.05, 0.05)  # From 0.5 to 1.0 in steps of 0.05
results = sensitivity_analysis(z_values, total_demand_per_university)

# Plot
z_values, revenues = zip(*results)
plt.figure(figsize=(8, 5))
plt.plot(z_values, revenues, marker='o', label="Total Revenue")
plt.title("Sensitivity Analysis", fontsize=14)
plt.xlabel("Delivery Fee Fraction (z)", fontsize=12)
plt.ylabel("Total Revenue (Euros)", fontsize=12)
plt.grid(True)
plt.legend()
plt.show()

# Results
print("Sensitivity Analysis Results:")
for z, revenue in results:
    print(f"z = {z:.2f}: Total Revenue = {revenue:.2f}")

