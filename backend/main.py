import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from .tools import Catalogue
from .chat import Message, answer
from .db import database, laptops, seed, uses


def create_app(engine=None):
    @asynccontextmanager
    async def lifespan(app):
        nonlocal engine
        if engine is None:
            engine = database()
        seed(engine)
        yield
        engine.dispose()

    api = FastAPI(title="Orbit laptop catalogue", lifespan=lifespan)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            *os.getenv("FRONTEND_ORIGIN", "").split(),
        ],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    def records(query):
        with engine.connect() as conn:
            return [
                dict(row.details, id=row.id, price_inr=row.price_inr, sku=row.sku)
                for row in conn.execute(query)
            ]

    @api.get("/laptops")
    def list_laptops(
        max_price: int | None = Query(
            None, ge=0, description="Maximum inclusive price in INR"
        ),
        use: str | None = Query(
            None,
            description="Estimated uses: study or office (8+ GB), coding (16+ GB), gaming (RTX)",
        ),
    ):
        query = select(laptops)
        if max_price is not None:
            query = query.where(laptops.c.price_inr <= max_price)
        if use:
            category = use.strip().lower()
            category = {
                "student": "study",
                "work": "office",
                "programming": "coding",
            }.get(category, category)
            query = query.where(
                laptops.c.id.in_(
                    select(uses.c.laptop_id).where(uses.c.category == category)
                )
            )
        return records(query.order_by(laptops.c.price_inr, laptops.c.id))

    @api.get("/laptops/{id}")
    def get_laptop(id: int):
        rows = records(select(laptops).where(laptops.c.id == id))
        if not rows:
            raise HTTPException(status_code=404, detail="Laptop not found")
        return rows[0]

    @api.post("/laptops/{id}/chat")
    def chat(id: int, message: Message):
        tools = Catalogue(engine)
        selected = tools.get_laptop(id)
        if selected is None:
            raise HTTPException(404, "Laptop not found")
        return answer(message, selected, tools)

    return api


app = create_app()
