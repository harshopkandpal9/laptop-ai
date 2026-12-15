"""Read-only tools for model requests. Filter in SQL before returning up to six picks."""

from sqlalchemy import select
from .db import laptops


def record(row):
    return dict(row.details, id=row.id, price_inr=row.price_inr, sku=row.sku)


class Catalogue:
    def __init__(self, engine):
        self.engine = engine

    def get_laptop(self, ident):
        with self.engine.connect() as conn:
            row = conn.execute(select(laptops).where(laptops.c.id == ident)).first()
            return record(row) if row else None

    def search_laptops(
        self,
        max_price=None,
        min_price=0,
        rtx=False,
        coding=False,
        student=False,
        best=False,
        nearest=False,
    ):
        query = select(laptops).where(laptops.c.price_inr >= min_price)
        if max_price is not None:
            query = query.where(laptops.c.price_inr <= max_price)
        with self.engine.connect() as conn:
            pool = [
                record(row)
                for row in conn.execute(
                    query.order_by(laptops.c.price_inr, laptops.c.id)
                )
            ]
        pool = [
            r
            for r in pool
            if r["availability"] == "In stock"
            and (not rtx or "RTX" in r["graphics"])
            and (not coding or int(r["memory"].split()[0]) >= 16)
            and (not student or r["weight_kg"] <= 1.5)
        ]
        if best:
            pool.sort(
                key=lambda r: (
                    -int(r["memory"].split()[0]),
                    -int(r["storage"].split()[0]),
                    r["price_inr"],
                )
            )
        return pool[: 1 if nearest else 6]

    def get_price(self, id):
        return self.get_laptop(id)["price_inr"]

    def matching(self, question):
        with self.engine.connect() as conn:
            rows = [
                record(r)
                for r in conn.execute(select(laptops).order_by(laptops.c.price_inr))
            ]
        for key in ("sku", "model", "series"):
            matches = [
                r
                for r in rows
                if r[key].lower().replace("-", " ").replace(".", " ") in question
            ]
            if matches:
                return matches
        return []
