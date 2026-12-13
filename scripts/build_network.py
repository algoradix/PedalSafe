"""Build the Street Network from the source street data and save it.

Usage: python -m scripts.build_network [--source road_data/nyc_road_data.geojson]
                                       [--output road_data/street_network.pickle]

Run once (and again whenever the source data changes); the web app loads the
saved file at startup.
"""
import argparse
import time

import geopandas

from scripts.routing import NETWORK_PATH, SOURCE_PATH, build_network, save_network

SOURCE_COLUMNS = ["geometry", "bike_lane", "bike_trafd", "trafdir", "shape_leng", "rw_type"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=SOURCE_PATH)
    parser.add_argument("--output", default=NETWORK_PATH)
    args = parser.parse_args(argv)

    started = time.perf_counter()
    segments = geopandas.read_file(args.source, columns=SOURCE_COLUMNS)
    network = build_network(segments)
    save_network(network, args.output)
    print(
        f"Street Network: {network.graph.number_of_nodes()} points, "
        f"{network.graph.number_of_edges()} directed Segments -> {args.output} "
        f"({time.perf_counter() - started:.0f}s)"
    )


if __name__ == "__main__":
    main()
