import os
from flask import Flask, render_template
import pymysql

app = Flask(__name__)

# ---------------- DB CONFIG ----------------
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "root"),
    "database": os.environ.get("DB_NAME", "location_data"),
    "cursorclass": pymysql.cursors.DictCursor,
}

# ---------------- DB HELPER ----------------
def run_query(sql, params=None):
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            cur.execute(sql) if params is None else cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()
    return rows

# ---------------- KPIs ----------------
def load_kpis():
    cities = run_query("SELECT COUNT(*) AS cnt FROM city;")[0]["cnt"]
    props = run_query("SELECT COUNT(*) AS cnt FROM properties;")[0]["cnt"]
    listings = run_query("SELECT COUNT(*) AS cnt FROM listings;")[0]["cnt"]
    amenities = run_query("SELECT COUNT(*) AS cnt FROM amenities;")[0]["cnt"]
    return dict(cities=cities, props=props, listings=listings, amenities=amenities)

# =========================================================
# LISTINGS TAB
# =========================================================
def load_listings_dashboard():
    kpis = load_kpis()

    l1_sql = '''
        SELECT c.City, AVG(l.Rent_Price) AS avg_rent
        FROM listings l
        JOIN properties p ON l.PropertyID = p.PropertyID
        JOIN location loc ON p.LocationID = loc.LocationID
        JOIN city c ON loc.CityID = c.CityID
        WHERE l.Rent_Price > 0
        GROUP BY c.City
        ORDER BY c.City;
    '''
    l1_rows = run_query(l1_sql)
    l1_cities = [r["City"] for r in l1_rows]
    l1_avg_rent = [float(r["avg_rent"]) for r in l1_rows]

    # ---------------- L2 ADVANCED ----------------
    l2_sql = '''
        WITH property_locations AS (
            SELECT p.PropertyID, c.City
            FROM properties p
            JOIN location loc ON p.LocationID = loc.LocationID
            JOIN city c ON loc.CityID = c.CityID
        ),

        valid_listings AS (
            SELECT l.ListingID, l.PropertyID, l.Rent_Price
            FROM listings l
            WHERE l.Rent_Price > 0
        ),

        ranked_rents AS (
            SELECT
                pl.City,
                vl.Rent_Price,
                NTILE(5) OVER (ORDER BY vl.Rent_Price) AS rent_bucket
            FROM valid_listings vl
            JOIN property_locations pl ON vl.PropertyID = pl.PropertyID
        ),

        city_bucket_summary AS (
            SELECT
                rr.City,
                rr.rent_bucket,
                COUNT(*) AS listing_count,
                AVG(rr.Rent_Price) AS avg_price_in_bucket,
                COUNT(*) * 1.0 / (
                    SELECT COUNT(*)
                    FROM ranked_rents rr2
                    WHERE rr2.City = rr.City
                ) AS share_of_city_listings
            FROM ranked_rents rr
            GROUP BY rr.City, rr.rent_bucket
        )

        SELECT City, rent_bucket, listing_count, avg_price_in_bucket, share_of_city_listings
        FROM city_bucket_summary
        ORDER BY City, rent_bucket;
    '''
    l2_rows = run_query(l2_sql)

    rq_cities = sorted({r["City"] for r in l2_rows})
    rq_buckets = sorted({r["rent_bucket"] for r in l2_rows})

    rq_datasets = []
    for b in rq_buckets:
        data = []
        for city in rq_cities:
            match = next((r for r in l2_rows if r["City"] == city and r["rent_bucket"] == b), None)
            data.append(match["listing_count"] if match else 0)
        rq_datasets.append({"label": f"Q{b}", "data": data})

    # ---------------- L3 ADVANCED — RENTAL YIELD ----------------
    l3_sql = '''
        SELECT v.City, ROUND(AVG(v.rental_yield_pct), 2) AS avg_yield_pct
        FROM (
            SELECT
                c.City,
                (l.Rent_Price * 12.0 / NULLIF(l.House_Price, 0)) * 100 AS rental_yield_pct
            FROM listings l
            JOIN properties p ON l.PropertyID = p.PropertyID
            JOIN location loc ON p.LocationID = loc.LocationID
            JOIN city c ON loc.CityID = c.CityID
            WHERE l.Rent_Price > 0 AND l.House_Price > 0
        ) v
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
# PROPERTY TAB
# =========================================================
def load_property_dashboard():
    kpis = load_kpis()

    p1_sql = '''
        SELECT BHK, AVG(Size) AS avg_size
        FROM Properties
        WHERE Size IS NOT NULL AND Size > 0
        GROUP BY BHK
        ORDER BY BHK;
    '''
    p1_rows = run_query(p1_sql)
    p1_bhk = [r["BHK"] for r in p1_rows]
    p1_avg_size = [float(r["avg_size"]) for r in p1_rows]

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
            FROM Properties p
            JOIN listings l ON p.PropertyID = l.PropertyID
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

    # ---------------------------------------------------------------
    # UPDATED P3: K-Means Clustering (MySQL-safe initialization)
    # ---------------------------------------------------------------
    p3_sql = '''
        WITH amenity_counts AS (
            SELECT
                p.PropertyID,
                COUNT(pa.AmenityID) AS amenity_count
            FROM Properties p
            LEFT JOIN property_amenities pa ON p.PropertyID = pa.PropertyID
            GROUP BY p.PropertyID
        ),

        -- Initial centroids using MIN, AVG, MAX (MySQL-safe)
        initial_centroids AS (
            SELECT
                MIN(amenity_count) AS c1,
                AVG(amenity_count) AS c2,
                MAX(amenity_count) AS c3
            FROM amenity_counts
        ),

        -- Assign to nearest centroid
        first_assignment AS (
            SELECT
                ac.PropertyID,
                ac.amenity_count,
                CASE
                    WHEN ABS(ac.amenity_count - ic.c1) =
                         LEAST(
                             ABS(ac.amenity_count - ic.c1),
                             ABS(ac.amenity_count - ic.c2),
                             ABS(ac.amenity_count - ic.c3)
                         )
                        THEN 1
                    WHEN ABS(ac.amenity_count - ic.c2) =
                         LEAST(
                             ABS(ac.amenity_count - ic.c1),
                             ABS(ac.amenity_count - ic.c2),
                             ABS(ac.amenity_count - ic.c3)
                         )
                        THEN 2
                    ELSE 3
                END AS cluster_id
            FROM amenity_counts ac
            CROSS JOIN initial_centroids ic
        ),

        -- Compute updated centroids
        updated_centroids AS (
            SELECT
                cluster_id,
                AVG(amenity_count) AS centroid
            FROM first_assignment
            GROUP BY cluster_id
        ),

        -- Final assignment using updated centroids
        final_segments AS (
            SELECT
                fa.PropertyID,
                fa.amenity_count,
                CASE
                    WHEN ABS(fa.amenity_count - uc1.centroid) =
                         LEAST(
                             ABS(fa.amenity_count - uc1.centroid),
                             ABS(fa.amenity_count - uc2.centroid),
                             ABS(fa.amenity_count - uc3.centroid)
                         )
                        THEN 'Low amenities'
                    WHEN ABS(fa.amenity_count - uc2.centroid) =
                         LEAST(
                             ABS(fa.amenity_count - uc1.centroid),
                             ABS(fa.amenity_count - uc2.centroid),
                             ABS(fa.amenity_count - uc3.centroid)
                         )
                        THEN 'Medium amenities'
                    ELSE
                        'High amenities'
                END AS amenity_level
            FROM first_assignment fa
            CROSS JOIN updated_centroids uc1
            CROSS JOIN updated_centroids uc2
            CROSS JOIN updated_centroids uc3
            WHERE uc1.cluster_id = 1
              AND uc2.cluster_id = 2
              AND uc3.cluster_id = 3
        ),

        joined AS (
            SELECT
                fs.amenity_level,
                l.Rent_Price
            FROM final_segments fs
            JOIN Listings l ON fs.PropertyID = l.PropertyID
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


    # ---------------------------------------------------------------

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
# LOCATION TAB
# =========================================================
def load_location_dashboard():
    kpis = load_kpis()

    loc1_sql = '''
        SELECT Zone, AVG(Rent_Price) AS avg_rent
        FROM Listings
        WHERE Rent_Price > 0
        GROUP BY Zone
        ORDER BY Zone;
    '''
    loc1_rows = run_query(loc1_sql)
    loc1_zones = [r["Zone"] for r in loc1_rows]
    loc1_avg_rent = [float(r["avg_rent"]) for r in loc1_rows]

    loc2_sql = '''
        WITH city_avg AS (
            SELECT c.City, AVG(l.Rent_Price) AS city_avg_rent
            FROM listings l
            JOIN properties p ON l.PropertyID = p.PropertyID
            JOIN location loc ON p.LocationID = loc.LocationID
            JOIN city c ON loc.CityID = c.CityID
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

    loc3_sql = '''
        WITH locality_rent AS (
            SELECT
                c.City,
                p.Area_Locality,
                AVG(l.Rent_Price) AS avg_rent
            FROM listings l
            JOIN properties p ON l.PropertyID = p.PropertyID
            JOIN location loc ON p.LocationID = loc.LocationID
            JOIN city c ON loc.CityID = c.CityID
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
        SELECT City, Area_Locality, avg_rent, rent_rank
        FROM ranked
        WHERE rent_rank <= 5
        ORDER BY City, rent_rank;
    '''
    loc3_rows = run_query(loc3_sql)
    loc3_labels = [f"{r['City']} - {r['Area_Locality']}" for r in loc3_rows]
    loc3_avg_rent = [float(r["avg_rent"]) for r in loc3_rows]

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
        "loc3_labels": loc3_labels,
        "loc3_avg_rent": loc3_avg_rent,
    }

# =========================================================
# AMENITIES TAB
# =========================================================
def load_amenities_dashboard():
    kpis = load_kpis()

    a1_sql = '''
        SELECT a.Code, COUNT(*) AS property_count
        FROM property_amenities pa
        JOIN amenities a ON pa.AmenityID = a.Amenity_id
        GROUP BY a.Code
        ORDER BY property_count DESC;
    '''
    a1_rows = run_query(a1_sql)
    a1_labels = [r["Code"] for r in a1_rows]
    a1_counts = [int(r["property_count"]) for r in a1_rows]

    a2_sql = '''
        WITH amenity_counts AS (
            SELECT a.Code, COUNT(*) AS property_count
            FROM property_amenities pa
            JOIN amenities a ON pa.AmenityID = a.Amenity_id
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

    a3_sql = '''
        SELECT
            a1.Code AS amenity_1,
            a2.Code AS amenity_2,
            COUNT(*) AS cooccurrence_count
        FROM property_amenities pa1
        JOIN property_amenities pa2
          ON pa1.PropertyID = pa2.PropertyID
         AND pa1.AmenityID < pa2.AmenityID
        JOIN amenities a1 ON pa1.AmenityID = a1.Amenity_id
        JOIN amenities a2 ON pa2.AmenityID = a2.Amenity_id
        GROUP BY a1.Code, a2.Code
        HAVING cooccurrence_count >= 50
        ORDER BY cooccurrence_count DESC
        LIMIT 50;
    '''
    a3_rows = run_query(a3_sql)
    a3_labels = [f"{r['amenity_1']} + {r['amenity_2']}" for r in a3_rows]
    a3_counts = [int(r["cooccurrence_count"]) for r in a3_rows]

    return {
        **kpis,
        "active_section": "amenities",
        "section_title": "Amenities Dashboard",
        "a1_labels": a1_labels,
        "a1_counts": a1_counts,
        "a2_labels": a2_labels,
        "a2_ranks": a2_ranks,
        "cooccurrence_pairs": a3_rows,
        "a3_labels": a3_labels,
        "a3_counts": a3_counts,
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
