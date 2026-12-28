import random
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import matplotlib.pyplot as plt
from shapely.geometry import Point


class RandomRegion:
    """Generate random WGS84 points inside a polygon or multipolygon."""

    def __init__(self, boundary):
        if boundary is None or boundary.is_empty:
            raise ValueError("The selected region has no valid geometry.")
        self.boundary = boundary
        self.min_lon, self.min_lat, self.max_lon, self.max_lat = boundary.bounds

    def generate_random_point(self):
        # Rejection sampling: points are accepted only if they fall inside
        # the selected administrative boundaries.
        while True:
            latitude = random.uniform(self.min_lat, self.max_lat)
            longitude = random.uniform(self.min_lon, self.max_lon)
            point = Point(longitude, latitude)
            if self.boundary.covers(point):
                return latitude, longitude


class BavariaDistricts:
    """Load Bavarian municipality geometries and combine them by district key."""

    def __init__(self, geojson_path="data/bavaria.geojson",
                 config_path="data/bavarian_districts.json"):
        self.gdf = gpd.read_file(geojson_path)
        with open(config_path, encoding="utf-8") as f:
            self.districts = json.load(f)

        # The first five digits of the AGS are the Bavarian district key:
        # 09 (Bavaria) + the three-digit Kreiskennziffer.
        self.gdf["_district_key"] = self.gdf["AGS"].astype(str).str[:5]

        # Pre-compute one geometry per Bavarian district for map rendering
        # and point-in-polygon lookup after a map click.
        self.district_geometries = {}
        for key, group in self.gdf.groupby("_district_key"):
            if key in self.districts:
                self.district_geometries[key] = group.geometry.union_all()

        # A much lighter copy is used only for drawing the interactive map.
        # The full-resolution geometries above remain untouched for accurate
        # point-in-polygon checks and random-coordinate generation.
        self.district_map_geometries = {
            key: geometry.simplify(0.001, preserve_topology=True)
            for key, geometry in self.district_geometries.items()
        }

    def get_district_at(self, longitude, latitude):
        """Return the district key containing a clicked WGS84 map position."""
        point = Point(longitude, latitude)
        for key, geometry in self.district_geometries.items():
            if geometry.covers(point):
                return key
        return None

    def get_region(self, selected_keys):
        selected_keys = list(selected_keys)
        if not selected_keys:
            raise ValueError("Please select at least one district.")

        selected = self.gdf[self.gdf["_district_key"].isin(selected_keys)]
        found_keys = set(selected["_district_key"].unique())
        missing = set(selected_keys) - found_keys
        if missing:
            raise ValueError(
                "No geometry found for district key(s): " + ", ".join(sorted(missing))
            )

        boundary = selected.geometry.union_all()
        return RandomRegion(boundary)


# Backwards-compatible class for the original predefined regions.
class region(RandomRegion):
    def __init__(self, gdf_name):
        gdf_file = Path("data") / f"{gdf_name}.geojson"
        gdf = gpd.read_file(gdf_file)
        super().__init__(gdf.geometry.union_all())

        limits_file = Path("data") / f"{gdf_name}.txt"
        if limits_file.exists():
            limits = np.loadtxt(limits_file)
            self.lat_range = [limits[0, 0], limits[0, 1]]
            self.lon_range = [limits[1, 0], limits[1, 1]]
        else:
            self.lat_range = [self.min_lat, self.max_lat]
            self.lon_range = [self.min_lon, self.max_lon]

    def get_extremes(self):
        return self.lat_range, self.lon_range

    def recalculate_limits(self):
        self.lat_range = [self.min_lat, self.max_lat]
        self.lon_range = [self.min_lon, self.max_lon]

    def test_generation(self, n):
        lats, lons = zip(*(self.generate_random_point() for _ in range(n)))
        plt.plot(lons, lats, ".")
        plt.show()
