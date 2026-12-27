"""Independent uptown return, first express then local at 96 St or local throughout."""

import pandas as pd

from .alternatives import arrival, build, connection
from .prepare import BINS, DESTS, ORIGINS, WALKS, board, six


def north(day, trains):
    t = six(day) + 60 * (BINS - 360)
    local = trains[trains.route_id == "1"]
    express = trains[trains.route_id.isin(["2", "3"])]
    for start in DESTS:
        origin = start[:3] + "N"
        stay = board(local, origin, t)
        fast = board(express, origin, t)
        choices = {s: connection(fast, local, origin, "120N", s) for s in WALKS}
        for terminal in ORIGINS:
            dest = terminal[:3] + "N"
            out = dict(
                date=day,
                minute=BINS,
                origin=origin,
                dest=dest,
                local=arrival(stay, origin, dest) - t,
            )
            for seconds, final in choices.items():
                out["via" + str(seconds)] = arrival(final, "120N", dest) - t
            yield pd.DataFrame(out)


if __name__ == "__main__":
    build(north, "N")
