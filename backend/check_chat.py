"""Run with python -m backend.check_chat. Exercise catalogue logic without requiring Ollama."""

from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from .main import create_app
from .chat import QUESTIONS
from .db import database


def check():
    with (
        TestClient(create_app(database())) as client,
        patch("backend.chat.httpx.post", side_effect=httpx.ConnectError("offline")),
    ):

        def ask(question, ident=1, history=None):
            payload = {"question": question, "history": history or []}
            result = client.post(f"/laptops/{ident}/chat", json=payload)
            assert result.status_code == 200, (question, result.text)
            data = result.json()
            assert data["answer"] and len(data["picks"]) <= 6
            return data

        rows = client.get("/laptops").json()
        for row in rows:
            assert row["graphics"] in ask("GPU", row["id"])["answer"]
            assert row["memory"] in ask("ram", row["id"])["answer"]
            for prompt in QUESTIONS.values():
                ask(prompt, row["id"])
        picks = ask("best laptop under 50k")["picks"]
        assert len(picks) == 6 and all(r["price_inr"] < 50000 for r in picks)
        assert ask("under 20k")["picks"][0]["price_inr"] == 27999
        assert ask("batery")["status"] == "Not available"
        assert (
            "Nitro V"
            in ask(
                "What's its battery?",
                history=[
                    {"question": "Tell me about Nitro V", "answer": "Not available"}
                ],
            )["answer"]
        )
        assert (
            "RTX"
            in ask(
                "What is its GPU?",
                history=[{"question": "Tell me about Acer ALG", "answer": "Acer ALG"}],
            )["answer"]
        )
        assert (
            client.post("/laptops/999/chat", json={"question": "CPU"}).status_code
            == 404
        )
        assert client.post("/laptops/1/chat", json={"question": " "}).status_code == 422
        print(
            f"Passed {len(QUESTIONS)} prompts across {len(rows)} laptops plus filter and context checks."
        )


if __name__ == "__main__":
    check()
