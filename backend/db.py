import json
import os
from sqlalchemy import (JSON, Column, Integer, MetaData, String, Table, URL,
                        create_engine, select)
from .offers import product
from .local_pg import LOCAL, PASSWORD, PORT, ROOT

metadata = MetaData()
laptops = Table("laptops", metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("sku", String, unique=True, nullable=False),
    Column("price_inr", Integer, nullable=False, index=True),
    Column("details", JSON, nullable=False))
uses = Table("laptop_uses", metadata,
    Column("laptop_id", Integer, primary_key=True),
    Column("category", String, primary_key=True))


def database():
    url = os.getenv("DATABASE_URL")
    if not url:
        url = URL.create("postgresql+psycopg", username="orbit",
                         password=PASSWORD.read_text(encoding="ascii").strip(),
                         host="127.0.0.1", port=PORT, database="postgres")
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return create_engine(url, pool_pre_ping=True)


def sqlite_database():
    LOCAL.mkdir(exist_ok=True)
    return create_engine(URL.create("sqlite", database=str(LOCAL / "laptops.sqlite3")))


def categories(item):
    ram = int(item["memory"].split()[0])
    if ram >= 8:
        yield from ("study", "office")
    if ram >= 16:
        yield "coding"
    if "RTX" in item["graphics"]:
        yield "gaming"


def seed(engine):
    metadata.create_all(engine)
    with engine.begin() as conn:
        if conn.scalar(select(laptops.c.id).limit(1)) is not None:
            return
        data = json.loads((ROOT.parent / "data/laptops.json").read_text(encoding="utf-8-sig"))
        for i, item in enumerate(data["laptops"], 1):
            item = product(item)
            ident = item.get("id", i)
            conn.execute(laptops.insert().values(id=ident, sku=item["sku"],
                         price_inr=item["price_inr"], details=item))
            for tag in categories(item):
                conn.execute(uses.insert().values(laptop_id=ident, category=tag))


def migrate():
    source = sqlite_database()
    seed(source)
    target = database()
    if target.dialect.name != "postgresql":
        raise ValueError("Migration requires a PostgreSQL destination")
    metadata.create_all(target)
    with source.connect() as src, target.begin() as dest:
        for table in (laptops, uses):
            query = select(table).order_by(*table.primary_key.columns)
            rows = [dict(r) for r in src.execute(query).mappings()]
            if not dest.execute(query.limit(1)).first() and rows:
                dest.execute(table.insert(), rows)
            if list(dest.execute(query).mappings()) != rows:
                raise ValueError(f"{table.name} differs. Existing data preserved.")
            print(f"Verified {len(rows)} {table.name} rows")


if __name__ == "__main__":
    migrate()
