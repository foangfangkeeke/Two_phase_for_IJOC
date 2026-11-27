"""Redraw the R28 map with BusRouter SG's vector basemap and route styling.

Inputs are the Singapore archive from assets.busrouter.sg/tiles/singapore.pmtiles
and the routes and stops from sgbusdata revision 2845a9b82150be62706a50f9d7b58d0046126904.
The map uses public OSM/Protomaps basemap data and requires pmtiles and
mapbox-vector-tile in addition to Matplotlib and NumPy.
"""

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

import mapbox_vector_tile
import matplotlib as mpl
from pmtiles.reader import Reader

mpl.use("Agg")
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.colors import to_rgb
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath


ROOT = Path(__file__).resolve().parents[2]
ZOOM = 14
MERCATOR_KM = 2 * np.pi * 6378.137 * np.array([1, -1])
MAP_PADDING_KM = np.array([.70, .45])
WIDTH = 280.8  # PostScript points at 0.6 of the manuscript text width

LAND = "#f8f8f3"
WATER = "#bee8f9"
GREEN = "#deecd5"
SCHOOL = "#fbf0ea"
STOP = "#f01b48"
MID_ROUTE = "#972ffe"
HUB_COLOR = "#a71d39"
GREEN_KINDS = frozenset(("forest", "wood", "park", "grass", "grassland", "scrub",
                         "garden", "meadow", "farmland", "nature_reserve", "recreation_ground",
                         "cemetery", "golf_course", "pitch", "wetland"))
LOCALITIES = (
    "Choa Chu Kang", "Teck Whye", "Peng Siang", "Dairy Farm", "Hillview", "Hong Kah",
    "Wenya", "Jurong West", "Joo Koon", "Boon Lay", "Taman Jurong", "West Coast",
    "Bukit Timah", "Ghim Moh", "Pasir Panjang", "one-north",
)
HUBS = (
    ("41009", "Tengah Int", (-7, 8), "right"),
    ("43009", "Bukit Batok Int", (10, 9), "left"),
    ("28009", "Jurong East Int", (-10, 9), "right"),
    ("29009", "Jurong Town Hall Int", (11, -10), "left"),
    ("17009", "Clementi Int", (10, -6), "left"),
)


def mercator(lonlat):
    """Convert longitude and latitude to fractional XYZ tile coordinates at zoom 0."""
    longitude, latitude = np.asarray(lonlat, dtype=float).T
    return np.stack(((longitude + 180) / 360,
                     (1 - np.arcsinh(np.tan(np.deg2rad(latitude))) / np.pi) / 2), axis=-1)


ORIGIN = mercator((103.74, 1.33))


def local_xy(world):
    return (world - ORIGIN) * MERCATOR_KM


def draw_basemap(ax, archive_path, lower, upper):
    tile_count = 2 ** ZOOM
    world_bounds = ORIGIN + np.array([lower, upper]) / MERCATOR_KM
    left_tile, top_tile = np.floor(world_bounds.min(axis=0) * tile_count).astype(int)
    right_tile, bottom_tile = np.floor(world_bounds.max(axis=0) * tile_count).astype(int)
    areas = defaultdict(list)
    lines = defaultdict(list)
    places = {}
    with archive_path.open("rb") as archive:
        def read(offset, length):
            archive.seek(offset)
            return archive.read(length)

        tiles = Reader(read)
        for tile_x in range(left_tile, right_tile + 1):
            for tile_y in range(top_tile, bottom_tile + 1):
                tile = tiles.get(ZOOM, tile_x, tile_y)
                layers = mapbox_vector_tile.decode(gzip.decompress(tile),
                                                   default_options={"y_coord_down": True})
                tile_origin = np.array([tile_x, tile_y])
                for layer_name in ("earth", "landuse", "water", "roads", "places"):
                    layer = layers.get(layer_name)
                    if not layer:
                        continue

                    def project_tile(coords):
                        world = (tile_origin + np.asarray(coords) / layer["extent"]) / tile_count
                        return local_xy(world)

                    for feature in layer["features"]:
                        attributes = feature["properties"]
                        geometry = feature["geometry"]
                        kind = attributes["kind"]
                        form, coordinates = geometry["type"], geometry["coordinates"]
                        if form in ("Polygon", "MultiPolygon"):
                            fill = surface_group(layer_name, kind)
                            if fill:
                                polygons = [coordinates] if form == "Polygon" else coordinates
                                for rings in polygons:
                                    paths = [MplPath(project_tile(ring), closed=True) for ring in rings]
                                    areas[fill].append(PathPatch(MplPath.make_compound_path(*paths)))
                        elif form in ("LineString", "MultiLineString"):
                            group = "water" if layer_name == "water" else kind
                            parts = [coordinates] if form == "LineString" else coordinates
                            lines[group].extend(project_tile(part) for part in parts)
                        elif layer_name == "places" and form == "Point":
                            name = attributes.get("name:en", attributes.get("name"))
                            if name in LOCALITIES:
                                places[name] = project_tile(coordinates)

    for zorder, (name, color) in enumerate((("earth", LAND), ("green", GREEN),
                                            ("school", SCHOOL), ("water", WATER)), start=1):
        ax.add_collection(PatchCollection(areas[name], facecolor=color, edgecolor="none",
                                          antialiased=False, zorder=zorder))
    for name, color, width, zorder in (
        ("water", "#addbec", .38, 5),
        ("minor_road", "#ddddd8", .46, 6),
        ("minor_road", "white", .23, 7),
        ("major_road", "#d7d8d4", .75, 8),
        ("major_road", "white", .49, 9),
        ("highway", "#d9dad5", 1.06, 10),
        ("highway", "#fffdf3", .74, 11),
    ):
        ax.add_collection(LineCollection(lines[name], colors=color, linewidths=width,
                                         capstyle="round", joinstyle="round", zorder=zorder))
    return places


def surface_group(layer, kind):
    if layer == "earth":
        return "earth"
    if layer == "water" and kind not in {"swimming_pool", "fountain"}:
        return "water"
    if layer == "landuse" and kind in GREEN_KINDS:
        return "green"
    if layer == "landuse" and kind in {"school", "university", "hospital"}:
        return "school"
    return None


def distances(path):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]


def draw_routes(ax, paths):
    segments = []
    colors = []
    start, middle = np.array(to_rgb(STOP)), np.array(to_rgb(MID_ROUTE))
    for path in paths:
        cumulative = distances(path)
        progress = (cumulative[:-1] + cumulative[1:]) / (2 * cumulative[-1])
        weight = 1 - np.abs(2 * progress - 1)
        rgb = start + weight[:, None] * (middle - start)
        segments.append(np.stack((path[:-1], path[1:]), axis=1))
        colors.append(rgb * .76 + .24)

    ax.add_collection(LineCollection(paths, colors="white", linewidths=1.24, capstyle="round",
                                     joinstyle="round", zorder=13))
    ax.add_collection(LineCollection(np.concatenate(segments), colors=np.concatenate(colors),
                                     linewidths=.77, capstyle="round", zorder=14))


def label_map(fig, ax, hub_points, places):
    hub_labels = []
    for (_, name, offset, alignment), point in zip(HUBS, hub_points, strict=True):
        style = dict(xytext=offset, textcoords="offset points", ha=alignment, va="center",
                     fontsize=8.1, fontweight="bold", color=HUB_COLOR)
        ax.annotate(name, point, zorder=19, **style,
                    path_effects=[effects.Stroke(linewidth=2.1, foreground="white")])
        label = ax.annotate(name, point, **style,
                            arrowprops={"arrowstyle": "-", "color": HUB_COLOR, "lw": .48,
                                        "shrinkA": 2, "shrinkB": 1.1}, zorder=20)
        hub_labels.append(label)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    occupied = [label.get_window_extent(renderer).padded(2) for label in hub_labels]
    style = dict(ha="center", va="center", color="#616760", fontsize=6.5)
    for name in LOCALITIES:
        if name not in places:
            continue
        point = places[name]
        label = ax.text(*point, name, zorder=18, **style)
        bounds = label.get_window_extent(renderer).padded(1.55)
        if not (ax.bbox.contains(bounds.x0, bounds.y0) and ax.bbox.contains(bounds.x1, bounds.y1)):
            label.remove()
            continue
        if any(bounds.overlaps(previous) for previous in occupied):
            label.remove()
            continue
        ax.text(*point, name, zorder=17, **style,
                path_effects=[effects.Stroke(linewidth=1.5, foreground=LAND)])
        occupied.append(bounds)


def draw_figure(snapshot, stops, archive_path):
    service_ids = snapshot["source"]["selected_services"]
    features = snapshot["features"]
    if set(service_ids) != {feature["properties"]["number"] for feature in features}:
        raise ValueError("The selected BusRouter services and route geometries differ.")
    paths = [local_xy(mercator(feature["geometry"]["coordinates"])) for feature in features]
    hub_points = local_xy(mercator([stops[code][:2] for code, *_ in HUBS]))
    map_points = np.concatenate([*paths, hub_points])
    lower = map_points.min(axis=0) - MAP_PADDING_KM
    upper = map_points.max(axis=0) + MAP_PADDING_KM
    fig_margin, footer = 3, 10
    map_width = WIDTH - 2 * fig_margin
    map_height = map_width * (upper[1] - lower[1]) / (upper[0] - lower[0])
    height = map_height + footer + fig_margin
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    ax = fig.add_axes((fig_margin / WIDTH, footer / height, map_width / WIDTH, map_height / height))
    ax.set(xlim=(lower[0], upper[0]), ylim=(lower[1], upper[1]), xticks=[], yticks=[],
           facecolor=WATER, aspect="equal")
    for spine in ax.spines.values():
        spine.set(color="#afafa8", linewidth=.4)

    places = draw_basemap(ax, archive_path, lower, upper)
    draw_routes(ax, paths)
    ax.scatter(*hub_points.T, s=1.8, marker="o", facecolor="white", edgecolor=STOP,
               linewidth=.33, zorder=16)
    label_map(fig, ax, hub_points, places)
    fig.text(.5, 4.8 / height, "© OpenStreetMap contributors · Protomaps · BusRouter SG (LTA/SLA/Citymapper)",
             ha="center", va="center", fontsize=6.3, color="#40443e")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiles", type=Path, default=ROOT / "manuscript/data/figure_inputs/busrouter-singapore.pmtiles")
    parser.add_argument("--routes", type=Path, default=ROOT / "manuscript/data/figure_inputs/busrouter-r28-2026-11-06.geojson")
    parser.add_argument("--stops", type=Path, default=ROOT / "manuscript/data/figure_inputs/busrouter-2026-11-06-stops.json")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_suffix(".pdf"))
    args = parser.parse_args()
    snapshot = json.loads(args.routes.read_text(encoding="utf-8"))
    stops = json.loads(args.stops.read_text(encoding="utf-8"))
    with mpl.rc_context({"font.family": "Times New Roman", "pdf.fonttype": 42,
                         "figure.facecolor": "white"}):
        fig = draw_figure(snapshot, stops, args.tiles)
        fig.savefig(args.output, metadata={
            "Title": "Geographic coverage of the 28 selected bus services in western Singapore",
            "Subject": (
                "BusRouter SG route and stop snapshot dated 6 November 2026. The five existing "
                "charging stations are marked, and the frame is centered on the route network. The vector basemap "
                "uses the Protomaps Singapore archive served by BusRouter SG."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
