"""A made-up supplier list. usage: suppliers.py <request IRI> <item IRI> <quantity> <needed-by>

Prints quotes as Turtle (design D42), each recording the request it answers. Three suppliers
with different unit prices and lead times, so the order key changes the choice: fastest (short
lead) vs cheapest (low total). This is the *other* lookup command shape — a purchase, not a trip.
"""
import sys

# name -> (unit price, lead days)
SUPPLIERS = [("A", 10.0, 5), ("B", 8.5, 9), ("C", 12.0, 2)]


def main(request: str, item: str, quantity: str, needed_by: str) -> None:
    n = int(quantity)
    rid = request.rsplit(":", 1)[-1].rsplit("#", 1)[-1]  # short, per-request
    print("@prefix buy: <https://example.org/buy#> .")
    # Each quote records what it was searched with (the lookup's cr:needs), so a later search
    # can tell it is stale — the same discipline trains.py follows.
    for name, unit, lead in SUPPLIERS:
        print(f"buy:quote{name}_{rid} a buy:Quote ; buy:forRequest <{request}> ; "
              f"buy:item <{item}> ; buy:quantity {n} ; buy:neededBy \"{needed_by}\" ; "
              f"buy:fromSupplier buy:Supplier{name} ; buy:leadDays {lead} ; "
              f"buy:unitPrice {unit:.2f} ; buy:total {unit * n:.2f} .")


if __name__ == "__main__":
    main(*sys.argv[1:5])
