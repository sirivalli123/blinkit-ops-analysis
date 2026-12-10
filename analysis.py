from generate_data import build_dataset
data = build_dataset()

def day_part(hour):
    if hour <= 10:
        return "Morning"
    elif hour <= 15:
        return "Afternoon"
    elif hour <= 20:
        return "Evening"
    else:
        return "Late night"


def segment_stats(rows):
    n = len(rows)
    if n == 0:
        return (0, 0.0, 0.0, 0.0, None)
    compliant = 0
    total = 0
    counts = {}
    for row in rows:
        value = row["delivery_minutes"]
        total += value
        if value <= 10:
            compliant += 1
        counts[value] = counts.get(value, 0) + 1
    mean = total / n
    squared = 0
    for row in rows:
        squared += (row["delivery_minutes"] - mean) ** 2
    std_dev = (squared / n) ** 0.5
    highest_frequency = max(counts.values())
    mode = min(value for value, frequency in counts.items()
               if frequency == highest_frequency)
    return (n, 100.0 * compliant / n, mean, std_dev, mode)


def print_stats_table(title, groups):
    print("\n" + title)
    print("{:<32} {:>7} {:>12} {:>13} {:>12} {:>6}".format(
        "Segment", "Orders", "Compliance%", "Mean(min)", "Std dev", "Mode"))
    for name in sorted(groups, key=lambda x: str(x)):
        n, comp, mean, std, mode = segment_stats(groups[name])
        print("{:<32} {:>7} {:>12.1f} {:>13.2f} {:>12.2f} {:>6}".format(
            str(name), n, comp, mean, std, mode))


clusters = {x["cluster_id"]: x for x in data["clusters"]}
stores = {x["store_id"]: x for x in data["dark_stores"]}
categories = {x["category_id"]: x["category_name"] for x in data["categories"]}
store_lookup = {}
for store in data["dark_stores"]:
    cluster = clusters[store["cluster_id"]]
    store_lookup[store["store_id"]] = (
        store["store_name"], cluster["cluster_name"], cluster["city"])

orders = data["orders"]

print("TASK 1 - DAY PART BOUNDARIES")
for hour in [6, 10, 11, 15, 16, 20, 21, 23]:
    print("Hour {}: {}".format(hour, day_part(hour)))
day_part_mismatches = 0
for order in orders:
    if order["day_part"] != day_part(order["order_hour"]):
        day_part_mismatches += 1
print("Stored day_part mismatches:", day_part_mismatches)

print("\nTASK 2 - LOOKUPS AND STORE WITH NO ORDERS")
stores_with_orders = set()
for order in orders:
    stores_with_orders.add(order["store_id"])
for store_id, details in sorted(store_lookup.items()):
    if store_id not in stores_with_orders:
        print("Store with no orders: {} | {} | {} | {}".format(
            store_id, details[0], details[1], details[2]))
print("Total orders loaded:", len(orders))

print("\nTASK 3 - ALL-ORDER STATISTICS")
all_stats = segment_stats(orders)
print("All orders (n, compliance%, mean, population std dev, mode):", all_stats)
flag_disagreements = 0
for order in orders:
    computed_flag = 1 if order["delivery_minutes"] <= 10 else 0
    if computed_flag != order["within_10_min"]:
        flag_disagreements += 1
print("Computed compliant-flag disagreements:", flag_disagreements)

by_hour, by_cluster, by_category, by_day_part = {}, {}, {}, {}
by_cell = {}
for order in orders:
    store_name, cluster_name, city = store_lookup[order["store_id"]]
    category_name = categories[order["category_id"]]
    groupings = [
        (by_hour, order["order_hour"]),
        (by_cluster, cluster_name),
        (by_category, category_name),
        (by_day_part, order["day_part"]),
        (by_cell, (cluster_name, order["day_part"]))
    ]
    for grouping, key in groupings:
        grouping.setdefault(key, []).append(order)

print_stats_table("TASK 4A - BY HOUR", by_hour)
eligible_hours = []
for hour, rows in by_hour.items():
    if len(rows) >= 100:
        eligible_hours.append((segment_stats(rows)[1], hour))
print("Lowest-compliance hour (>=100 orders):", min(eligible_hours))
print("Highest-compliance hour (>=100 orders):", max(eligible_hours))

print_stats_table("TASK 4B - BY CLUSTER", by_cluster)
print_stats_table("TASK 4C - BY CATEGORY", by_category)
print_stats_table("TASK 4D - BY DAY PART", by_day_part)

print("\nTASK 5 - ALL CLUSTER / DAY-PART CELLS")
print_stats_table("32 CELL STATISTICS", by_cell)
qualifying = []
non_qualifying = []
for cell, rows in by_cell.items():
    if len(rows) >= 100:
        qualifying.append((segment_stats(rows)[1], cell, rows))
    else:
        non_qualifying.append((segment_stats(rows)[1], cell, rows))
print("Qualifying cells:", len(qualifying))
qualifying.sort(key=lambda x: (x[0], x[1][0], x[1][1]))
bottlenecks = qualifying[:3]
for rank, (comp, cell, rows) in enumerate(bottlenecks, 1):
    late = sum(1 for row in rows if row["delivery_minutes"] > 10)
    print("Bottleneck rank {}: {} | orders={} | compliance={:.1f}% | late_orders={}".format(
        rank, cell, len(rows), comp, late))
if non_qualifying:
    worst_small = min(non_qualifying, key=lambda x: (x[0], x[1]))
    print("Worst non-qualifying cell: {} | orders={} | compliance={:.1f}%".format(
        worst_small[1], len(worst_small[2]), worst_small[0]))

print("\nTASK 6 - SQL RECONCILIATION TEMPLATE")
print("After running C5 and C9 in MySQL, enter the SQL counts and compliance in README.")
for rank, (comp, cell, rows) in enumerate(bottlenecks, 1):
    late = sum(1 for row in rows if row["delivery_minutes"] > 10)
    print("Rank {} | {} | Python orders={} | Python compliance={:.1f}% | Python late={}".format(
        rank, cell, len(rows), comp, late))

print("\nTASK 7 - STAGE AND CATEGORY DIAGNOSIS")
all_pick_mean = sum(x["pick_minutes"] for x in orders) / len(orders)
all_ride_mean = sum(x["ride_minutes"] for x in orders) / len(orders)
print("All-order mean pick={:.2f}; mean ride={:.2f}".format(all_pick_mean, all_ride_mean))
for rank, (comp, cell, rows) in enumerate(bottlenecks, 1):
    pick_mean = sum(x["pick_minutes"] for x in rows) / len(rows)
    ride_mean = sum(x["ride_minutes"] for x in rows) / len(rows)
    pick_excess = pick_mean - all_pick_mean
    ride_excess = ride_mean - all_ride_mean
    if pick_excess >= 0.5 and pick_excess > ride_excess:
        stage = "picking"
    elif ride_excess >= 0.5 and ride_excess > pick_excess:
        stage = "riding"
    else:
        stage = "neither"
    print("\nRank {} {}: pick_mean={:.2f}, pick_excess={:.2f}, ride_mean={:.2f}, ride_excess={:.2f}, stage={}".format(
        rank, cell, pick_mean, pick_excess, ride_mean, ride_excess, stage))
    cell_comp = segment_stats(rows)[1]
    cat_groups = {}
    for row in rows:
        cat_groups.setdefault(categories[row["category_id"]], []).append(row)
    category_driven = False
    qualifying_categories = []
    for cat_name, cat_rows in sorted(cat_groups.items()):
        if len(cat_rows) >= 20:
            cat_comp = segment_stats(cat_rows)[1]
            gap = cell_comp - cat_comp
            print("  Category {}: orders={}, compliance={:.1f}%, gap={:.1f} points".format(
                cat_name, len(cat_rows), cat_comp, gap))
            if gap >= 20:
                category_driven = True
                qualifying_categories.append((cat_name, cat_rows))
    print("category-driven:", "yes" if category_driven else "no")
    for cat_name, cat_rows in qualifying_categories:
        selected_ids = set(x["order_id"] for x in cat_rows)
        other_rows = [x for x in rows if x["order_id"] not in selected_ids]
        cat_pick = sum(x["pick_minutes"] for x in cat_rows) / len(cat_rows)
        other_pick = (sum(x["pick_minutes"] for x in other_rows) / len(other_rows)
                      if other_rows else 0)
        print("  Category pick comparison {}: category={:.2f}, other cell orders={:.2f}".format(
            cat_name, cat_pick, other_pick))

print("\nTASK 8 - CITY WEEK COMPARISON")
bottleneck_keys = set(item[1] for item in bottlenecks)
for city in sorted(set(x["city"] for x in data["clusters"])):
    city_orders = [o for o in orders
                   if store_lookup[o["store_id"]][2] == city]
    outside = [o for o in city_orders
               if (store_lookup[o["store_id"]][1], o["day_part"]) not in bottleneck_keys]
    def period_stats(rows, weeks):
        selected = [x for x in rows if x["order_week"] in weeks]
        return len(selected), segment_stats(selected)[1] if selected else 0.0
    early_all = period_stats(city_orders, [1, 2])
    late_all = period_stats(city_orders, [7, 8])
    early_out = period_stats(outside, [1, 2])
    late_out = period_stats(outside, [7, 8])
    print("{} all orders: weeks1-2 n={} comp={:.1f}%; weeks7-8 n={} comp={:.1f}%; fall={:.1f} points".format(
        city, early_all[0], early_all[1], late_all[0], late_all[1], early_all[1]-late_all[1]))
    print("{} outside patterns: weeks1-2 n={} comp={:.1f}%; weeks7-8 n={} comp={:.1f}%; fall={:.1f} points".format(
        city, early_out[0], early_out[1], late_out[0], late_out[1], early_out[1]-late_out[1]))
