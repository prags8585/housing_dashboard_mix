
# EstateIQ (Smart Insight into property features and Market trends) 

This Flask project implements a housing analytics dashboard backed by a MySQL database (`housing_schema`).

There are **4 tabs** and **3 visualizations per tab** (12 total).  
Each tab has:
- **1 basic query** (simple GROUP BY / aggregate)
- **2 advanced queries** using **Subqueries, CTEs, Window functions, Views, Indexes, or advanced analytics.**

## Setup

1. Make sure the database `housing_schema` exists and you have these tables:
   - CityTable
   - LocationTable
   - Propertiessss
   - Listingsss
   - AmenitiesTable
   - PropertyAmenitiesTable

   Load your CSV data into these tables.

2. (Recommended) run the SQL in `sql/views_and_indexes.sql` in MySQL Workbench
   to create helper views and performance indexes.

3. Create a virtual environment and install dependencies:

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

4. Set env variables if needed (optional):

```bash
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=housing_schema
```

5. Run the app:

```bash
python app.py
```

6. Open `http://127.0.0.1:5000` in your browser.

## Tabs and Queries Overview

### Listings Tab
- **Basic L1:** Average rent by city  
  - Simple GROUP BY query.
- **Advanced L2:** Rent price quartiles by city  
  - Uses `WITH` CTE + `NTILE(4) OVER (PARTITION BY City ORDER BY Rent_Price)`.
- **Advanced L3:** Rental yield by city  
  - Uses a **subquery** with derived metric: `(Rent_Price * 12 / House_Price) * 100`.

### Property Tab
- **Basic P1:** Average size by BHK  
  - Simple GROUP BY on Propertiessss.
- **Advanced P2:** Property age bands vs avg rent  
  - Uses CTE + `CASE` bucketing by age.
- **Advanced P3:** Amenity richness vs rent  
  - Uses multiple CTEs + `NTILE(3)` window to create low/medium/high amenity buckets.

### Location Tab
- **Basic LOC1:** Average rent by zone  
  - Simple GROUP BY query on Listingsss.
- **Advanced LOC2:** City avg rent vs overall avg  
  - Uses CTEs + `DENSE_RANK()` window to rank cities and compute diff from overall.
- **Advanced LOC3:** Top 5 localities per city by avg rent  
  - Uses CTE + `DENSE_RANK() OVER (PARTITION BY City ORDER BY avg_rent DESC)`.

### Amenities Tab
- **Basic A1:** Properties per amenity  
  - Simple GROUP BY on PropertyAmenitiesTable + AmenitiesTable.
- **Advanced A2:** Amenity popularity rank  
  - Uses CTE + `DENSE_RANK()` window.
- **Advanced A3:** Amenity co-occurrence pairs  
  - Uses a **self-join** on PropertyAmenitiesTable to find frequent amenity pairs.

### Views & Indexes
- `sql/views_and_indexes.sql` defines:
  - `vw_property_listings`
  - `vw_property_amenity_counts`
  - Indexes on foreign key / join columns to improve performance.

This project satisfies:
- ≥ 6 advanced queries (actually 8 advanced visual queries + 2 extra views)
- ≥ 4 advanced categories: **Subqueries, CTEs, Window functions, Views, Indexes, self-join analytics.**
