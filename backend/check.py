from fastapi.testclient import TestClient
from .db import database, migrate, sqlite_database
from .main import create_app


def check(engine):
    with TestClient(create_app(engine)) as client:
        assert client.get("/docs").status_code == 200
        rows = client.get("/laptops").json()
        assert len(rows) == 16
        assert client.get("/laptops?max_price=20000").json() == []
        assert len(client.get("/laptops?max_price=49999").json()) == 6
        assert client.get("/laptops?max_price=-1").status_code == 422
        assert client.get("/laptops/999").status_code == 404
        assert all(client.get(f"/laptops/{r['id']}").json() == r for r in rows)
        games = client.get("/laptops?use=gaming").json()
        assert games and all("RTX" in r["graphics"] for r in games)
        assert client.get("/laptops?use=gaming&max_price=50000").json() == []
        assert len(client.get("/laptops?use=study&max_price=50000").json()) == 6
        print(engine.dialect.name, "API checks passed")
        return rows


if __name__ == "__main__":
    original = check(sqlite_database())
    migrate()
    assert check(database()) == original
