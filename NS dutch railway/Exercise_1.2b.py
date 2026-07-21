# Exercise 1.2 (b)

def main():
    import gurobipy as gp
    from gurobipy import GRB

    # Given Data

    T = 240  # Period of 4hrs in minutes

    # Lines and their stops
    # Southbound
    lines = {
        "500_sb": ["Gn", "Zl", "Amf", "Gd", "Rtd"],
        "600_sb": ["Lw", "Zl", "Amf", "Gd", "Rtd"],
        "700_sb": ["Gn", "Zl", "Gvc"],
        "1700_sb_1": ["Es", "Amf", "Gd", "Gvc"], # 1700 Southbound with 2 trains
        "1700_sb_2": ["Es", "Amf", "Gd", "Gvc"],
        "1800_sb": ["Lw", "Zl", "Gvc"],
        # Northbound
        "500_nb": ["Rtd", "Gd", "Amf", "Zl", "Gn"],
        "600_nb": ["Rtd", "Gd", "Amf", "Zl", "Lw"],
        "700_nb": ["Gvc", "Zl", "Gn"],
        "1700_nb_1": ["Gvc", "Gd", "Amf", "Es"], # 1700 Northbound with 2 trains
        "1700_nb_2": ["Gvc", "Gd", "Amf", "Es"],
        "1800_nb": ["Gvc", "Zl", "Lw"],
    }

    # Running time bounds
    # Key as (From, To)
    min_run = {
        ("Gn","Zl"):54, ("Zl","Amf"):35, ("Amf","Gd"):33, ("Gd","Rtd"):17,
        ("Gd","Gvc"):18, ("Lw","Zl"):52, ("Zl","Gvc"):90, ("Es","Amf"):75,
        ("Zl","Gn"):54, ("Amf","Zl"):35, ("Gd","Amf"):33, ("Rtd","Gd"):17,
        ("Gvc","Gd"):18, ("Zl","Lw"):52, ("Gvc","Zl"):90, ("Amf","Es"):75
    }

    max_run = {
        ("Gn","Zl"):60, ("Zl","Amf"):35, ("Amf","Gd"):40, ("Gd","Rtd"):22,
        ("Gd","Gvc"):22, ("Lw","Zl"):59, ("Zl","Gvc"):105, ("Es","Amf"):85,
        ("Zl","Gn"):60, ("Amf","Zl"):35, ("Gd","Amf"):40, ("Rtd","Gd"):22,
        ("Gvc","Gd"):22, ("Zl","Lw"):59, ("Gvc","Zl"):105, ("Amf","Es"):85
    }

    # Define weights based on the minimum running time
    w = {}
    for seg, t_min in min_run.items():
        if t_min > 45:
            w[seg] = 2 # Change weights as needed
        else:
            w[seg] = 1
            
    # Create a model
    m = gp.Model("Train_Timetable")

    # Create event sets: arrival and departure events for each line at each station.
    # Store events as tuples: (line, station, 'arr') or (line, station, 'dep')
    events = []
    for line_name, stations in lines.items():
        for s in stations:
            events.append((line_name, s, "arr"))
            events.append((line_name, s, "dep"))

    # Create variables for event times (mod T)
    t = m.addVars(events, lb=0, ub=T, vtype=GRB.CONTINUOUS, name="time")

    # Constraints
    # Dwell time constraints
    # For each station in a line: dep_time - arr_time between 1 and 7
    for line_name, stations in lines.items():
        for s in stations:
            m.addConstr(t[line_name, s, "dep"] - t[line_name, s, "arr"] >= 1)
            m.addConstr(t[line_name, s, "dep"] - t[line_name, s, "arr"] <= 7)

    # Running time constraints
    # Create p variables to handle the mod aspect for each running segment.
    p_vars = {}
    for line_name, stations in lines.items():
        for i in range(len(stations)-1):
            A = stations[i]
            B = stations[i+1]
            if (A,B) in min_run:
                # Create an integer variable for this activity
                p_vars[(line_name, A, B)] = m.addVar(vtype=GRB.INTEGER, name=f"z_{line_name}_{A}_{B}")

    # Now add constraints using the p variable:
    for line_name, stations in lines.items():
        for i in range(len(stations)-1):
            A = stations[i]
            B = stations[i+1]
            if (A,B) in min_run:
                # t(arr(B)) - t(dep(A)) - p*T in [min_run, max_run]
                m.addConstr(
                    t[line_name, B, "arr"] - t[line_name, A, "dep"] 
                    - p_vars[(line_name, A, B)]*T 
                    >= min_run[(A,B)],
                    name=f"run_min_{line_name}_{A}_{B}"
                )
                m.addConstr(
                    t[line_name, B, "arr"] - t[line_name, A, "dep"] 
                    - p_vars[(line_name, A, B)]*T 
                    <= max_run[(A,B)],
                    name=f"run_max_{line_name}_{A}_{B}"
                )
            else:
                pass

    # Departure time constraint for 700_nb at Gvc
    m.addConstr(t["700_nb", "Gvc", "dep"] == 21.6, name="fix_depart_700_Gvc") # 21.6 = 240x0.09 (Tx0.09)

    # Headway constraints
    # Constraints for common routes
    common_segment_sb = [
        ("500_sb","Gn","Zl","700_sb","Gn","Zl"),
        ("500_sb","Zl","Amf","600_sb","Zl","Amf"),
        ("500_sb","Gd","Rtd","600_sb","Gd","Rtd"),
        ("500_sb","Amf","Gd","600_sb","Amf","Gd"),
        ("500_sb","Amf","Gd","1700_sb_1","Amf","Gd"),
        ("500_sb","Amf","Gd","1700_sb_2","Amf","Gd"),
        # ("600_sb","Lw","Zl","1800_sb","Lw","Zl") # This line creates infeasibility, due to transfer constraints
    ]  # (lineA, A, B, lineB, A, B)

    common_segment_nb = [
        ("700_nb","Zl","Gn","500_nb","Zl","Gn"),
        ("600_nb","Amf","Zl","500_nb","Amf","Zl"),
        ("600_nb","Rtd","Gd","500_nb","Rtd","Gd"),
        ("600_nb","Gd","Amf","500_nb","Gd","Amf"),
        ("1700_nb_1","Gd","Amf","500_nb","Gd","Amf"),
        ("1700_nb_2","Gd","Amf","500_nb","Gd","Amf"),
        # ("1800_nb","Zl","Lw","600_nb","Zl","Lw") # This line creates infeasibility, due to transfer constraints
    ] # (lineB, B, A, lineA, A, B)

    for seg in common_segment_sb:
        lA, A1, B1, lB, A2, B2 = seg
        # Ensure headway in one direction:
        # t(lB, A2, "dep") >= t(lA, A1, "dep") + min_run(A1,B1) + 3
        m.addConstr(t[lB, A2, "dep"] >= t[lA, A1, "dep"] + min_run[(A1,B1)] + 3)

    for seg in common_segment_nb:
        lB, B1, A1, lA, A2, B2 = seg
        m.addConstr(t[lA, A2, "dep"] >= t[lB, B1, "dep"] + min_run[(B1,A1)] + 3)

    # Synchronization constraints 
    # We have frequency=2, so we need to ensure 30 minutes between trains at each station.
    # Add synchronization constraints for line 1700, each station:
    for station in lines["1700_nb_1"]:
        m.addConstr(
            t["1700_nb_2", station, "dep"] - t["1700_nb_1", station, "dep"] == 30,
            name=f"sync_1700_{station}"
        )

    # Similarly for southbound train
    for station in lines["1700_sb_1"]:
        m.addConstr(
            t["1700_sb_2", station, "dep"] - t["1700_sb_1", station, "dep"] == 30,
            name=f"sync_1700_sb_{station}"
        )
    
    # Additional synchronizzation constraints as per exercise 1.2b
    # 15 mins between Gd and Amf
    lines_gd_amf = [line for line in lines if "amf" in lines[line] and "Gd" in lines[line]] # check for respective stations in the lines data
    for line1 in lines_gd_amf:
        for line2 in lines_gd_amf:
            if line1 != line2: # This is added to ensure we are not checking the same lines.
                for station in ["Gd", "Amf"]:
                    k1 = m.addVar(vtype=GRB.INTEGER)
                    m.addConstr(t[line2, station, "dep"] - t[line1, station, "dep"] + k1 * T >= 15)
    
    # 30 mins between other stations in the network
    station_network = set(s for line in lines for s in lines[line]) # Creation of a small network of stations
    for station in station_network:
        lines_station = [line for line in lines if station in lines[line]]
        for line1 in lines_station:
            for line2 in lines_station:
                if line1 != line2:
                    k2 = m.addVar(vtype=GRB.INTEGER)
                    m.addConstr(t[line2, station, "dep"] - t[line1, station, "dep"] + k2 * T >= 30)
        
        
    # Transfer Constraints 
    # 1) Transfer at Zl from line 500 SB → 1800 SB
    k_500_1800_sb = m.addVar(vtype=GRB.INTEGER, name="k_500_1800_nb")
    m.addConstr(
        t["1800_sb","Zl","dep"] - t["500_sb","Zl","arr"] + k_500_1800_sb*T >= 2,
        name="transfer_500N_1800N_min"
    )
    m.addConstr(
        t["1800_sb","Zl","dep"] - t["500_sb","Zl","arr"] + k_500_1800_sb*T <= 10,
        name="transfer_500N_1800N_max"
    )

    # 2) Transfer at Zl from line 1800 NB → 500 NB (opposite direction)
    k_1800_500_nb = m.addVar(vtype=GRB.INTEGER, name="k_1800_500_sb")
    m.addConstr(
        t["500_nb","Zl","dep"] - t["1800_nb","Zl","arr"] + k_1800_500_nb*T >= 2,
        name="transfer_1800S_500S_min"
    )
    m.addConstr(
        t["500_nb","Zl","dep"] - t["1800_nb","Zl","arr"] + k_1800_500_nb*T <= 10,
        name="transfer_1800S_500S_max"
    )

    # 3) Transfer at Zl from line 700 SB → 600 SB
    k_700_600_sb = m.addVar(vtype=GRB.INTEGER, name="k_700_600_nb")
    m.addConstr(
        t["600_sb","Zl","dep"] - t["700_sb","Zl","arr"] + k_700_600_sb*T >= 2,
        name="transfer_700N_600N_min"
    )
    m.addConstr(
        t["600_sb","Zl","dep"] - t["700_sb","Zl","arr"] + k_700_600_sb*T <= 10,
        name="transfer_700N_600N_max"
    )

    # 4) Transfer at Zl from line 600 NB → 700 NB (opposite direction)
    k_600_700_nb = m.addVar(vtype=GRB.INTEGER, name="k_600_700_sb")
    m.addConstr(
        t["700_nb","Zl","dep"] - t["600_nb","Zl","arr"] + k_600_700_nb*T >= 2,
        name="transfer_600S_700S_min"
    )
    m.addConstr(
        t["700_nb","Zl","dep"] - t["600_nb","Zl","arr"] + k_600_700_nb*T <= 10,
        name="transfer_600S_700S_max"
    )

    # Objective function:
    # Minimize total time travelled by trains and weighted passenger time
    obj_expr = gp.quicksum(
        (t[line_name, s, "dep"] - t[line_name, s, "arr"]) 
        for line_name, stations in lines.items() 
        for s in stations
    )

    # We multiply it by w[(A,B)] defined earlier.
    obj_expr += gp.quicksum(
        w[(A,B)] * (t[line_name, B, "arr"] - t[line_name, A, "dep"])
        for line_name, stations in lines.items()
        for i in range(len(stations)-1)
        for (A,B) in [(stations[i], stations[i+1])]
        if (A,B) in w
    )

    m.setObjective(obj_expr, GRB.MINIMIZE)

    # Solve the model
    m.optimize()

    optimized_timetable = []

    # Print solution
    if m.status == GRB.OPTIMAL:
        print("Optimal timetable found:")
        for e in events:
            train, station, event_type = e
            time = t[e].X
            optimized_timetable.append((train, station, event_type, time))
        
        for entry in optimized_timetable:
            print(entry)
    else:
        print("No optimal solution found.")
        m.computeIIS()
        m.write("model.ilp")
        for c in m.getConstrs():
            if c.IISConstr:
                print(f"Infeasible constraint: {c.ConstrName}")
    
    # Exercise 1.2 (c)
    # Checking feasible transfers
    station_zl = {} # Dict to store the stations
    for train, station, event_type, time in optimized_timetable: # looping through the optimal time table found.
        if station == 'Zl' and train.endswith("_nb"): # Because we want to capture northbound trains from 'Zl'
            if train not in station_zl:
                station_zl[train] = {}
            station_zl[train][event_type] = time
    
    trans_min = 2 # Min tansfer time
    trans_max = 10 # Max transfer time
    results = []
    total_feasible_trans = 0 # counter to count the transfer opprtunities
    for from_train, from_times in station_zl.items():
        for to_train, to_times in station_zl.items():
            if from_train != to_train:
                transfer_time = (to_times["dep"] - from_times["arr"]) % T
                feasible_transfer = trans_min <= transfer_time <= trans_max # checking for feasible transfer time
                if feasible_transfer:
                    total_feasible_trans = total_feasible_trans + 1 # update counter
                results.append({
                    "from_train": from_train,
                    "to_train": to_train,
                    "arrival": from_times["arr"],
                    "departure": to_times["dep"],
                    "transfer_time": transfer_time,
                    "transfer_feasible": feasible_transfer
                })
    
    print("Transfer possibilities")
    for r in results:
        print(
            f"From {r['from_train']} to {r['to_train']}:"
            f"Arrival at Zl = {r['arrival']:.2f}, Departure at Zl = {r['departure']:.2f},"
            f"Transfer Time = {r['transfer_time']:.2f}, transfer_feasible = {r['transfer_feasible']}"
        )

    # Travel frequency based on the given stations in the question
    print("\nTravel Frequency from Rtd/Gvc to Lw/Gn:")
    trains_from_rtd_gvc = ["500_nb", "600_nb", "700_nb", "1800_nb"]
    trains_to_lw_gn = ["500_nb", "600_nb", "700_nb", "1800_nb"]

    # Determine direct feasible travel options
    direct_travel_count = len(trains_from_rtd_gvc)  # Direct trains available
    travel_frequency_per_hour = direct_travel_count / 4 # Since T we have assumed is 4

    print(f"Direct Travel Options: {direct_travel_count} trains")
    print(f"Travel Frequency per Hour: {travel_frequency_per_hour:.2f} trips/hour")
    print(f"Total Feasible transfers at Zl: {total_feasible_trans}")
    

if __name__ == "__main__":
    main()
