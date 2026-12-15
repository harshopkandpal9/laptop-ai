"""Apply manually matched product-page observations to existing databases and fresh seeds."""
from collections import Counter
from urllib.parse import urlsplit
import json
from pathlib import Path

OFFERS = json.loads((Path(__file__).parents[1]/"data/offers.json").read_text("utf-8-sig"))


def product(item):
    entry = OFFERS.get(item["sku"])
    if not entry or entry["model"] != item["model"]:
        return dict(item, product_url=None, source_url=None)
    sites = {}
    for offer in entry["offers"]:
        link = urlsplit(offer["url"])
        if link.scheme != "https" or not link.hostname or item["model"].lower() not in link.path.lower():
            raise ValueError(f"Invalid product link for {item['sku']}")
        sites.setdefault(link.hostname.removeprefix("www."),offer)
    # Each site votes once. A tie falls back to the first preferred direct listing.
    counts = Counter(o["price"] for o in sites.values())
    price, votes = counts.most_common(1)[0]
    mode = votes > 1 and list(counts.values()).count(votes)==1
    if not mode:
        price = entry["offers"][0]["price"]
    url = next(o["url"] for o in sites.values() if o["price"]==price)
    return dict(item, source_url=url,product_url=url,price_inr=price,
                price_basis="mode" if mode else "listing",price_checked=entry["checked"],
                price_sources=list(sites.values()))


def refresh(engine):
    from .db import laptops
    with engine.begin() as db:
        for row in db.execute(laptops.select()).all():
            if row.sku not in OFFERS:
                continue
            item=product(row.details)
            if not item["product_url"] or item["sku"]!=row.sku:
                raise ValueError(row.sku)
            db.execute(laptops.update().where(laptops.c.id==row.id).values(
                price_inr=item["price_inr"],details=item))
            print(row.sku, item["price_inr"], item["price_basis"])


if __name__=="__main__":
    from .db import database, sqlite_database
    refresh(database())
    refresh(sqlite_database())
