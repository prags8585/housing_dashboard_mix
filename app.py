
import os
from flask import Flask, render_template
import pymysql

app = Flask(__name__)

# ---------------- DB CONFIG ----------------
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "123456789"),
    "database": os.environ.get("DB_NAME", "housing_schema"),
    "cursorclass": pymysql.cursors.DictCursor,
}

# ---------------- DB HELPER ----------------
def run_query(sql, params=None):
    """Run a SELECT query and return list of dict rows."""
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            if params is not None:
                cur.execute(sql, params)
            else:
                cur.execute(sql)
            rows = cur.fetchall()
    finally:
        conn.close()
    return rows

# ---------------- KPIs ----------------
def load_kpis():
    cities = run_query("SELECT COUNT(*) AS cnt FROM CityTable;")[0]["cnt"]
    props = run_query("SELECT COUNT(*) AS cnt FROM Propertiessss;")[0]["cnt"]
    listings = run_query("SELECT COUNT(*) AS cnt FROM Listingsss;")[0]["cnt"]
    amenities = run_query("SELECT COUNT(*) AS cnt FROM AmenitiesTable;")[0]["cnt"]
    return dict(cities=cities, props=props, listings=listings, amenities=amenities)

# =========================================================
# LISTINGS TAB (1 basic + 2 advanced)
# =========================================================
def load_listings_dashboard():
    kpis = load_kpis()

    # BASIC L1: Avg rent by city (simple GROUP BY)
    l1_sql = '''
        SELECT
            c.City,
            AVG(l.Rent_Price) AS avg_rent
        FROM Listingsss l
        JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
        JOIN LocationTable loc ON p.LocationID = loc.LocationID
        JOIN CityTable c       ON loc.CityID = c.CityID
        WHERE l.Rent_Price > 0
        GROUP BY c.City
        ORDER BY c.City;
    '''
    l1_rows = run_query(l1_sql)
    l1_cities = [r["City"] for r in l1_rows]
    l1_avg_rent = [float(r["avg_rent"]) for r in l1_rows]

    # ADVANCED L2: Rent price quartiles by city (window function NTILE)
    l2_sql = '''
        WITH rent_rank AS (
            SELECT
                c.City,
                l.Rent_Price,
                NTILE(4) OVER (
                    PARTITION BY c.City
                    ORDER BY l.Rent_Price
                ) AS rent_quartile
            FROM Listingsss l
            JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
            JOIN LocationTable loc ON p.LocationID = loc.LocationID
            JOIN CityTable c       ON loc.CityID = c.CityID
            WHERE l.Rent_Price > 0
        )
        SELECT
            City,
            rent_quartile,
            COUNT(*) AS listing_count
        FROM rent_rank
        GROUP BY City, rent_quartile
        ORDER BY City, rent_quartile;
    '''
    l2_rows = run_query(l2_sql)
    rq_cities = sorted({r["City"] for r in l2_rows})
    rq_quartiles = sorted({r["rent_quartile"] for r in l2_rows})
    rq_datasets = []
    for q in rq_quartiles:
        data = []
        for city in rq_cities:
            match = next((r for r in l2_rows if r["City"] == city and r["rent_quartile"] == q), None)
            data.append(match["listing_count"] if match else 0)
        rq_datasets.append({"label": f"Q{q}", "data": data})

    # ADVANCED L3: Rental yield by city (subquery / derived metric)
    l3_sql = '''
        SELECT
            v.City,
            ROUND(AVG(v.rental_yield_pct), 2) AS avg_yield_pct
        FROM (
            SELECT
                c.City,
                (l.Rent_Price * 12.0 / NULLIF(l.House_Price, 0)) * 100 AS rental_yield_pct
            FROM Listingsss l
            JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
            JOIN LocationTable loc ON p.LocationID = loc.LocationID
            JOIN CityTable c       ON loc.CityID = c.CityID
            WHERE l.Rent_Price > 0 AND l.House_Price > 0
        ) AS v
        GROUP BY v.City
        ORDER BY avg_yield_pct DESC;
    '''
    l3_rows = run_query(l3_sql)
    l3_cities = [r["City"] for r in l3_rows]
    l3_yield = [float(r["avg_yield_pct"]) for r in l3_rows]

    return {
        **kpis,
        "active_section": "listings",
        "section_title": "Listings Dashboard",
        "l1_cities": l1_cities,
        "l1_avg_rent": l1_avg_rent,
        "rq_cities": rq_cities,
        "rq_datasets": rq_datasets,
        "ry_cities": l3_cities,
        "ry_values": l3_yield,
    }

# =========================================================
# PROPERTY TAB (1 basic + 2 advanced)
# =========================================================
def load_property_dashboard():
    kpis = load_kpis()

    # BASIC P1: Average size by BHK
    p1_sql = '''
        SELECT
            BHK,
            AVG(Size) AS avg_size
        FROM Propertiessss
        WHERE Size IS NOT NULL AND Size > 0
        GROUP BY BHK
        ORDER BY BHK;
    '''
    p1_rows = run_query(p1_sql)
    p1_bhk = [r["BHK"] for r in p1_rows]
    p1_avg_size = [float(r["avg_size"]) for r in p1_rows]

    # ADVANCED P2: Property age bands vs avg rent (CTE + CASE)
    p2_sql = '''
        WITH prop_age AS (
            SELECT
                p.PropertyID,
                CASE
                    WHEN YEAR(CURDATE()) - p.Built_Year < 5 THEN '<5 yrs'
                    WHEN YEAR(CURDATE()) - p.Built_Year BETWEEN 5 AND 9 THEN '5-9 yrs'
                    WHEN YEAR(CURDATE()) - p.Built_Year BETWEEN 10 AND 19 THEN '10-19 yrs'
                    ELSE '20+ yrs'
                END AS age_band,
                l.Rent_Price
            FROM Propertiessss p
            JOIN Listingsss l ON p.PropertyID = l.PropertyID
            WHERE p.Built_Year IS NOT NULL AND p.Built_Year > 0 AND l.Rent_Price > 0
        )
        SELECT
            age_band,
            COUNT(*) AS property_count,
            AVG(Rent_Price) AS avg_rent
        FROM prop_age
        GROUP BY age_band
        ORDER BY
            CASE age_band
                WHEN '<5 yrs' THEN 1
                WHEN '5-9 yrs' THEN 2
                WHEN '10-19 yrs' THEN 3
                ELSE 4
            END;
    '''
    p2_rows = run_query(p2_sql)
    p2_labels = [r["age_band"] for r in p2_rows]
    p2_avg_rent = [float(r["avg_rent"]) for r in p2_rows]
    p2_counts = [int(r["property_count"]) for r in p2_rows]

    # ADVANCED P3: Amenity richness vs rent (CTEs + NTILE window)
    p3_sql = '''
        WITH amenity_counts AS (
            SELECT
                p.PropertyID,
                COUNT(pa.AmenityID) AS amenity_count
            FROM Propertiessss p
            LEFT JOIN PropertyAmenitiesTable pa
                   ON p.PropertyID = pa.PropertyID
            GROUP BY p.PropertyID
        ),
        amenity_terciles AS (
            SELECT
                PropertyID,
                amenity_count,
                NTILE(3) OVER (ORDER BY amenity_count) AS amenity_tercile
            FROM amenity_counts
        ),
        joined AS (
            SELECT
                CASE
                    WHEN amenity_tercile = 1 THEN 'Low amenities'
                    WHEN amenity_tercile = 2 THEN 'Medium amenities'
                    ELSE 'High amenities'
                END AS amenity_level,
                l.Rent_Price
            FROM amenity_terciles a
            JOIN Listingsss l ON a.PropertyID = l.PropertyID
            WHERE l.Rent_Price > 0
        )
        SELECT
            amenity_level,
            COUNT(*) AS listing_count,
            AVG(Rent_Price) AS avg_rent
        FROM joined
        GROUP BY amenity_level
        ORDER BY amenity_level;
    '''
    p3_rows = run_query(p3_sql)
    p3_labels = [r["amenity_level"] for r in p3_rows]
    p3_avg_rent = [float(r["avg_rent"]) for r in p3_rows]
    p3_counts = [int(r["listing_count"]) for r in p3_rows]

    return {
        **kpis,
        "active_section": "property",
        "section_title": "Property Dashboard",
        "p1_bhk": p1_bhk,
        "p1_avg_size": p1_avg_size,
        "p2_labels": p2_labels,
        "p2_avg_rent": p2_avg_rent,
        "p2_counts": p2_counts,
        "p3_labels": p3_labels,
        "p3_avg_rent": p3_avg_rent,
        "p3_counts": p3_counts,
    }

# =========================================================
# LOCATION TAB (1 basic + 2 advanced)
# =========================================================
def load_location_dashboard():
    kpis = load_kpis()

    # BASIC LOC1: Average rent by zone
    loc1_sql = '''
        SELECT
            Zone,
            AVG(Rent_Price) AS avg_rent
        FROM Listingsss
        WHERE Rent_Price > 0
        GROUP BY Zone
        ORDER BY Zone;
    '''
    loc1_rows = run_query(loc1_sql)
    loc1_zones = [r["Zone"] for r in loc1_rows]
    loc1_avg_rent = [float(r["avg_rent"]) for r in loc1_rows]

    # ADVANCED LOC2: City avg rent vs overall avg (CTEs + window rank)
    loc2_sql = '''
        WITH city_avg AS (
            SELECT
                c.City,
                AVG(l.Rent_Price) AS city_avg_rent
            FROM Listingsss l
            JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
            JOIN LocationTable loc ON p.LocationID = loc.LocationID
            JOIN CityTable c       ON loc.CityID = c.CityID
            WHERE l.Rent_Price > 0
            GROUP BY c.City
        ),
        overall AS (
            SELECT AVG(city_avg_rent) AS overall_avg_rent FROM city_avg
        )
        SELECT
            ca.City,
            ca.city_avg_rent,
            (ca.city_avg_rent - o.overall_avg_rent) AS rent_diff_from_avg,
            DENSE_RANK() OVER (ORDER BY ca.city_avg_rent DESC) AS rent_rank
        FROM city_avg ca
        CROSS JOIN overall o
        ORDER BY ca.city_avg_rent DESC;
    '''
    loc2_rows = run_query(loc2_sql)
    loc2_cities = [r["City"] for r in loc2_rows]
    loc2_avg_rent = [float(r["city_avg_rent"]) for r in loc2_rows]
    loc2_diff = [float(r["rent_diff_from_avg"]) for r in loc2_rows]

    # ADVANCED LOC3: Top 5 localities per city by avg rent (CTE + DENSE_RANK)
    loc3_sql = '''
        WITH locality_rent AS (
            SELECT
                c.City,
                p.Area_Locality,
                AVG(l.Rent_Price) AS avg_rent
            FROM Listingsss l
            JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
            JOIN LocationTable loc ON p.LocationID = loc.LocationID
            JOIN CityTable c       ON loc.CityID = c.CityID
            WHERE l.Rent_Price > 0
            GROUP BY c.City, p.Area_Locality
        ),
        ranked AS (
            SELECT
                City,
                Area_Locality,
                avg_rent,
                DENSE_RANK() OVER (
                    PARTITION BY City
                    ORDER BY avg_rent DESC
                ) AS rent_rank
            FROM locality_rent
        )
        SELECT
            City,
            Area_Locality,
            avg_rent,
            rent_rank
        FROM ranked
        WHERE rent_rank <= 5
        ORDER BY City, rent_rank;
    '''
    loc3_rows = run_query(loc3_sql)

    return {
        **kpis,
        "active_section": "location",
        "section_title": "Location Dashboard",
        "loc1_zones": loc1_zones,
        "loc1_avg_rent": loc1_avg_rent,
        "loc2_cities": loc2_cities,
        "loc2_avg_rent": loc2_avg_rent,
        "loc2_diff": loc2_diff,
        "top_localities": loc3_rows,
    }

# =========================================================
# AMENITIES TAB (1 basic + 2 advanced)
# =========================================================
def load_amenities_dashboard():
    kpis = load_kpis()

    # BASIC A1: Number of properties per amenity
    a1_sql = '''
        SELECT
            a.Code,
            COUNT(*) AS property_count
        FROM PropertyAmenitiesTable pa
        JOIN AmenitiesTable a ON pa.AmenityID = a.Amenity_id
        GROUP BY a.Code
        ORDER BY property_count DESC;
    '''
    a1_rows = run_query(a1_sql)
    a1_labels = [r["Code"] for r in a1_rows]
    a1_counts = [int(r["property_count"]) for r in a1_rows]

    # ADVANCED A2: Amenity popularity ranking (CTE + window)
    a2_sql = '''
        WITH amenity_counts AS (
            SELECT
                a.Code,
                COUNT(*) AS property_count
            FROM PropertyAmenitiesTable pa
            JOIN AmenitiesTable a ON pa.AmenityID = a.Amenity_id
            GROUP BY a.Code
        )
        SELECT
            Code,
            property_count,
            DENSE_RANK() OVER (ORDER BY property_count DESC) AS popularity_rank
        FROM amenity_counts
        ORDER BY property_count DESC;
    '''
    a2_rows = run_query(a2_sql)
    a2_labels = [r["Code"] for r in a2_rows]
    a2_ranks = [int(r["popularity_rank"]) for r in a2_rows]

    # ADVANCED A3: Amenity co-occurrence pairs (self-join analytics)
    a3_sql = '''
        SELECT
            a1.Code AS amenity_1,
            a2.Code AS amenity_2,
            COUNT(*) AS cooccurrence_count
        FROM PropertyAmenitiesTable pa1
        JOIN PropertyAmenitiesTable pa2
          ON pa1.PropertyID = pa2.PropertyID
         AND pa1.AmenityID < pa2.AmenityID
        JOIN AmenitiesTable a1 ON pa1.AmenityID = a1.Amenity_id
        JOIN AmenitiesTable a2 ON pa2.AmenityID = a2.Amenity_id
        GROUP BY a1.Code, a2.Code
        HAVING cooccurrence_count >= 50
        ORDER BY cooccurrence_count DESC
        LIMIT 50;
    '''
    a3_rows = run_query(a3_sql)

    return {
        **kpis,
        "active_section": "amenities",
        "section_title": "Amenities Dashboard",
        "a1_labels": a1_labels,
        "a1_counts": a1_counts,
        "a2_labels": a2_labels,
        "a2_ranks": a2_ranks,
        "cooccurrence_pairs": a3_rows,
    }

# ---------------- ROUTES ----------------

@app.route("/")
def home():
    return listings_dashboard()

@app.route("/listings")
def listings_dashboard():
    ctx = load_listings_dashboard()
    return render_template("listings.html", **ctx)

@app.route("/property")
def property_dashboard():
    ctx = load_property_dashboard()
    return render_template("property.html", **ctx)

@app.route("/location")
def location_dashboard():
    ctx = load_location_dashboard()
    return render_template("location.html", **ctx)

@app.route("/amenities")
def amenities_dashboard():
    ctx = load_amenities_dashboard()
    return render_template("amenities.html", **ctx)

if __name__ == "__main__":
    app.run(debug=True)
