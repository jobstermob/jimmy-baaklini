import pulp as pl

def solve_ecobags_problem(index):
    
    num_months = 6
    bag_sizes = ["small", "medium", "large"]
    num_suppliers = 3

    # Data from Excel file
    demand = {
        "small": [600, 350, 500, 350, 350, 500],
        "medium": [300, 320, 400, 250, 300, 400],
        "large": [200, 210, 300, 350, 300, 420]
    }
    
    supplier_costs = {
        "small": [2.5, 2.0, 1.5],
        "medium": [3.0, 2.5, 2.0],
        "large": [3.5, 3.0, 2.5]
    }
    supplier_capacities = [500, 400, 1000]
    shipping_costs = {
        "A": [0.5, 0.4, 0.3],
        "B": [0.55, 0.3, 0.25]
    }
    storage_costs = {
        "A": [0.3, 0.3, 0.35, 0.35, 0.4, 0.4],
        "B": [0.45, 0.4, 0.3, 0.3, 0.35, 0.35]
    }
    warehouse_capacity = {"A": 350, "B": 10000}
    backorder_cost = 0.2

    if index == 1:
        # Single warehouse (Warehouse A only)
        print("\n--- Solving EcoBags Problem with Single Warehouse (A) ---\n")
        
        # Defining the LP problem
        model = pl.LpProblem("EcoBags_Single_Warehouse", pl.LpMinimize)
        
        # Decision variables
        x = pl.LpVariable.dicts("x", ((i, j, m) for i in bag_sizes for j in range(num_suppliers) for m in range(num_months)), lowBound=0, cat='Continuous')
        inventory = pl.LpVariable.dicts("Inventory", ((i, m) for i in bag_sizes for m in range(num_months)), lowBound=0, cat='Continuous')
        backorder = pl.LpVariable.dicts("Backorder", ((i, m) for i in bag_sizes for m in range(num_months - 1)), lowBound=0, cat='Continuous')
        
        # Objective function: sourcing, storage, and backorder costs
        model += (
            pl.lpSum(supplier_costs[i][j] * x[(i, j, m)] + shipping_costs["A"][j] * x[(i, j, m)]
                     for i in bag_sizes for j in range(num_suppliers) for m in range(num_months)) +
            pl.lpSum(storage_costs["A"][m] * inventory[(i, m)] for i in bag_sizes for m in range(num_months)) +
            pl.lpSum(backorder_cost * backorder[(i, m)] for i in bag_sizes for m in range(num_months - 1))
        )
        
        # Demand and inventory constraints for each month and bag type
        for i in bag_sizes:
            for m in range(num_months):
                if m == 0:
                    model += (pl.lpSum(x[(i, j, m)] for j in range(num_suppliers)) == demand[i][m] + inventory[(i, m)] - backorder[(i, m)])
                elif m < num_months - 1:
                    model += (inventory[(i, m - 1)] + pl.lpSum(x[(i, j, m)] for j in range(num_suppliers)) - backorder[(i, m - 1)]
                              == demand[i][m] + inventory[(i, m)] - backorder[(i, m)])
                else:
                    model += (inventory[(i, m - 1)] + pl.lpSum(x[(i, j, m)] for j in range(num_suppliers)) - backorder[(i, m - 1)]
                              == demand[i][m] + inventory[(i, m)])

        # Supplier and warehouse capacity constraints
        for j in range(num_suppliers):
            for m in range(num_months):
                model += pl.lpSum(x[(i, j, m)] for i in bag_sizes) <= supplier_capacities[j]
        
        for m in range(num_months):
            model += pl.lpSum(inventory[(i, m)] for i in bag_sizes) <= warehouse_capacity["A"]

        # End-of-period inventory requirements
        model += inventory["small", 5] >= 200
        model += inventory["medium", 5] + inventory["large", 5] >= 150
        
        # Solve the model
        model.solve()
        print("Single Warehouse Solution Cost:", pl.value(model.objective))
        for v in model.variables():
            print(f"{v.name} = {v.varValue}")

    elif index == 2:
        # Dual warehouses (Warehouses A and B)
        print("\n--- Solving EcoBags Problem with Dual Warehouses A and B ---\n")

        model = pl.LpProblem("EcoBags_Dual_Warehouses", pl.LpMinimize)

        x = pl.LpVariable.dicts("x", ((i, j, m,w) for i in bag_sizes for j in range(num_suppliers) for m in range(num_months) for w in ["A", "B"]), lowBound=0, cat='Continuous')
        inventory = pl.LpVariable.dicts("Inventory", ((i, m, w) for i in bag_sizes for m in range(num_months) for w in ["A", "B"]), lowBound=0, cat='Continuous')
        backorder = pl.LpVariable.dicts("Backorder", ((i, m) for i in bag_sizes for m in range(num_months - 1)), lowBound=0, cat='Continuous')

        model += (
            pl.lpSum(supplier_costs[i][j] * x[(i, j,m,w)] + shipping_costs[w][j] * x[(i, j, m,w)] for i in bag_sizes for j in range(num_suppliers) for m in range(num_months) for w in ["A", "B"]) +
            pl.lpSum(storage_costs[w][m] * inventory[(i, m, w)] for i in bag_sizes for m in range(num_months) for w in ["A", "B"]) +
            pl.lpSum(backorder_cost * backorder[(i, m)] for i in bag_sizes for m in range(num_months - 1))
        )

        # Demand and inventory constraints
        for i in bag_sizes:
            for m in range(num_months):
                if m == 0:
                    model += (pl.lpSum(x[(i, j, m,w)] for j in range(num_suppliers) for w in ["A", "B"]) ==
                              demand[i][m] + (pl.lpSum(inventory[(i, m, w)] for w in ["A", "B"])) - backorder[(i, m)])
                elif m < num_months - 1:
                    model += (pl.lpSum(inventory[(i, m - 1, w)] for w in ["A", "B"]) + pl.lpSum(x[(i, j, m,w)] for j in range(num_suppliers) for w in ["A", "B"]) - backorder[(i, m - 1)]
                              == demand[i][m] + pl.lpSum(inventory[(i, m, w)] for w in ["A", "B"]) - backorder[(i, m)])
                else:
                    model += (pl.lpSum(inventory[(i, m - 1, w)] for w in ["A", "B"]) + pl.lpSum(x[(i, j, m,w)]for j in range(num_suppliers) for w in ["A", "B"]) - backorder[(i, m - 1)]
                              == demand[i][m] + pl.lpSum(inventory[(i, m, w)] for w in ["A", "B"]))

        # Capacity constraints
        for j in range(num_suppliers):
            for m in range(num_months):
                model += pl.lpSum(x[(i, j, m,w)] for i in bag_sizes for w in ["A", "B"]) <= supplier_capacities[j]

        for m in range(num_months):
            model += pl.lpSum(inventory[(i, m, "A")] for i in bag_sizes) <= warehouse_capacity["A"]
            model += pl.lpSum(inventory[(i, m, "B")] for i in bag_sizes) <= warehouse_capacity["B"]

        # End-of-period inventory requirements
        model += pl.lpSum(inventory["small", 5, w] for w in ["A", "B"]) >= 200
        model += pl.lpSum(inventory["medium", 5, w] for w in ["A", "B"]) + pl.lpSum(inventory["large", 5, w] for w in ["A", "B"]) >= 150
        
        # Solving the model
        model.solve()

        # Output the results
        print("Dual Warehouse Solution Cost:", pl.value(model.objective))
        for v in model.variables():
            print(f"{v.name} = {v.varValue}")

# Run the function with either `solve_ecobags_problem(1)` for the single warehouse scenario
# or `solve_ecobags_problem(2)` for the dual warehouse scenario


solve_ecobags_problem(1)

