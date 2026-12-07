"""A made-up timetable. usage: trains.py <trip IRI> <from IRI> <to IRI> <YYYY-MM-DD> [maxChanges]

Prints the trains as Turtle (design D42), each saying what it was searched with.

- Direct services always.
- With maxChanges >= 1, also a one-change alternative for each: cheaper, slower, less
  reliable — so "allow a change" changes the option set (the search's criteria).
- train:onTime is a made-up reliability (0..1); train:changes how many changes.
"""
import sys

# line -> (stops in order, minutes from the first stop, departure times, reliability)
LINES = {
    "FR95": (["Milano", "Bologna", "Firenze", "Roma", "Napoli"], [0, 65, 105, 200, 270],
             ["07:00", "11:00", "17:00"], 0.9),
    "IC58": (["Milano", "Bologna", "Firenze"], [0, 130, 220], ["08:30", "14:30"], 0.8),
}


def clock(start: str, minutes: int) -> str:
    h, m = map(int, start.split(":"))
    h, m = divmod(h * 60 + m + minutes, 60)
    return f"{h % 24:02}:{m:02}"


def search(origin: str, destination: str):
    for line, (stops, at, starts, on_time) in LINES.items():
        for back in (False, True):
            order = stops[::-1] if back else stops
            times = [at[-1] - t for t in at[::-1]] if back else at
            if origin not in order or destination not in order or order.index(origin) >= order.index(destination):
                continue
            a, b = order.index(origin), order.index(destination)
            for i, start in enumerate(starts):
                number = f"{line}{2 * i + back:02}"
                price = round((times[b] - times[a]) * (0.28 if line.startswith("FR") else 0.12), 2)
                yield number, clock(start, times[a]), clock(start, times[b]), price, on_time


def main(trip: str, origin: str, destination: str, date: str, max_changes: str = "0") -> None:
    frm, to = origin.rsplit("#", 1)[-1], destination.rsplit("#", 1)[-1]
    print("@prefix train: <https://example.org/train#> .")
    print("@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .")
    what = f'train:forTrip <{trip}> ; train:from <{origin}> ; train:to <{destination}> ; train:date "{date}"'
    found = list(search(frm, to))
    options = [(number, departs, arrives, price, on_time, 0)
               for number, departs, arrives, price, on_time in found]
    if int(max_changes) >= 1:  # a one-change alternative: cheaper, slower, less reliable
        options += [(f"{number}c", departs, clock(arrives, 40), round(price * 0.8, 2),
                     round(on_time * 0.8, 2), 1)
                    for number, departs, arrives, price, on_time in found]
    for number, departs, arrives, price, on_time, changes in options:
        print(f'train:{number}_{frm}_{to}_{date} a train:Train ; {what} ;\n'
              f'  rdfs:label "{number[:2]} {number[2:]}" ; train:departs "{departs}" ; '
              f'train:arrives "{arrives}" ; train:price {price:.2f} ; '
              f'train:onTime {on_time:.2f} ; train:changes {changes} .')
    if not found:
        print(f'[] a train:NoTrains ; {what} ; rdfs:label "no direct trains" .')


if __name__ == "__main__":
    main(*sys.argv[1:6])
