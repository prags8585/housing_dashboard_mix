
-- Optional helper views & indexes for the housing_schema.
-- Run this file once in MySQL Workbench.

-- View: combined property + listing + city info
CREATE OR REPLACE VIEW vw_property_listings AS
SELECT
    l.ListingID,
    l.PropertyID,
    l.Posted_On,
    l.Rent_Price,
    l.House_Price,
    l.Region,
    l.Zone,
    l.Furnishing AS Listing_Furnishing,
    l.Listing_Type,
    l.Contact_Method,
    p.BHK,
    p.Size,
    p.Bathroom,
    p.Furnishing_Status AS Property_Furnishing,
    p.Tenant_Preferred,
    p.House_Condition_Rating,
    p.Resale,
    p.Area_Locality,
    loc.LocationID,
    c.CityID,
    c.City
FROM Listingsss l
JOIN Propertiessss p   ON l.PropertyID = p.PropertyID
JOIN LocationTable loc ON p.LocationID = loc.LocationID
JOIN CityTable c       ON loc.CityID = c.CityID;

-- View: property amenity counts
CREATE OR REPLACE VIEW vw_property_amenity_counts AS
SELECT
    p.PropertyID,
    COUNT(pa.AmenityID) AS amenity_count
FROM Propertiessss p
LEFT JOIN PropertyAmenitiesTable pa
       ON p.PropertyID = pa.PropertyID
GROUP BY p.PropertyID;

-- Helpful indexes for performance
CREATE INDEX idx_listings_propertyid
  ON Listingsss(PropertyID);

CREATE INDEX idx_properties_locationid
  ON Propertiessss(LocationID);

CREATE INDEX idx_propertyamenities_propertyid
  ON PropertyAmenitiesTable(PropertyID);

CREATE INDEX idx_location_cityid
  ON LocationTable(CityID);
