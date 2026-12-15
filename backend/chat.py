"""English, catalogue-grounded chat. Ollama classifies free text, never supplies facts."""

import json
import os
import re
from difflib import get_close_matches
from pathlib import Path

import httpx
from pydantic import BaseModel, Field

QUESTIONS = json.loads(
    (Path(__file__).parents[1] / "data/questions.json").read_text("utf-8")
)
MODEL = os.getenv("ORBIT_MODEL", "qwen2.5:0.5b")


class Turn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=5000)


class Message(BaseModel):
    question: str = Field(min_length=1, max_length=500, pattern=r"\S")
    history: list[Turn] = Field(default_factory=list)

    def messages(self):
        return [
            item
            for turn in self.history
            for item in (
                {"role": "user", "content": turn.question},
                {"role": "assistant", "content": turn.answer},
            )
        ]


def clean(q):
    return " ".join(re.findall(r"[a-z0-9]+", q.lower().replace(",", "")))


PROMPTS = {clean(v): k for k, v in QUESTIONS.items()}
TOPICS = {
    "battery": "battery charge charging runtime backup unplugged",
    "weight": "weight weigh weighs heavy carry portability lightweight",
    "gpu": "gpu graphics graphic video-card",
    "cpu": "cpu processor chipset cores",
    "ram": "ram memory ddr4 ddr5",
    "display": "screen display resolution panel brightness hz size",
    "storage": "ssd storage disk drive nvme",
    "price": "price cost costs rupees mrp",
    "ports": "ports usb hdmi thunderbolt",
    "wireless": "wifi wireless bluetooth",
    "os": "os windows linux",
    "color": "color colour",
    "stock": "stock availability available",
    "specs": "specs specifications details configuration features",
    "warranty": "warranty guarantee",
    "editing": "editing premiere rendering",
    "gaming": "gaming games fps gta valorant cyberpunk minecraft fortnite",
    "heat": "heat thermal hot overheating temperature",
    "coding": "programming coding development",
    "student": "student students school college",
    "cheaper": "cheaper alternatives",
    "vram": "vram",
}
ALIASES = {w: key for key, words in TOPICS.items() for w in words.split()}


def classify(q, history):
    options = [*TOPICS, "upgrade", "slot", "unknown"]
    try:
        response = httpx.post(
            "http://127.0.0.1:11434/api/generate",
            timeout=14,
            json={
                "model": MODEL,
                "stream": False,
                "keep_alive": "2m",
                "options": {"num_ctx": 1024, "num_predict": 24, "temperature": 0},
                "format": {
                    "type": "object",
                    "properties": {"topic": {"type": "string", "enum": options}},
                    "required": ["topic"],
                },
                "prompt": (
                    "Classify this laptop question. Return JSON with topic only. "
                    "If unrelated or unclear use unknown. Options: "
                    + ", ".join(options)
                    + "\nPrevious: "
                    + json.dumps(history, ensure_ascii=False)
                    + "\nQuestion: "
                    + q
                ),
            },
        )
        topic = json.loads(response.json()["response"])["topic"]
        return topic if topic in options else "unknown"
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return "unknown"


def intent(q, history):
    if q in ("whats its battery", "how long can i go without plugging it in"):
        return "battery"
    if re.search(r"\b(tell me about|describe|tell me more about)\b", q):
        return "specs"
    if re.search(r"\bun [a-z0-9]+ [a-z0-9]+\b", q) and len(q.split()) == 3:
        return "specs"
    if q in PROMPTS:
        return PROMPTS[q]
    if re.search(r"\b(nitro|lenovo|loq|aspire 7|macbook|dell|asus|hp)\b", q):
        return "compare"
    if re.search(
        r"\b(under|below|between|budget|within|cheapest|up to|less than)\b", q
    ):
        return "budget"
    if (
        re.search(
            r"\b(ram|memory|storage|gpu|cpu|weight|price|battery|display|graphics)\b", q
        )
        and "how much" in q
        and "vram" not in q
    ):
        direct = [ALIASES[w] for w in q.split() if w in ALIASES]
        if direct:
            return ",".join(dict.fromkeys(direct))
    if "cheaper" in q:
        return "cheaper"
    if "solder" in q:
        return "soldered"
    if "upgrade" in q or "expand" in q or "slot" in q:
        return "slot" if re.search("ssd|storage|disk", q) else "upgrade"
    if re.search(r"\b(fps|run|gaming|games)\b", q) and "coding" not in q:
        return "gaming"
    if re.search("offer|sale|amazon|flipkart|discount|deal", q):
        return "stores"
    if re.search(r"\b(vs|versus|compare)\b", q):
        return "compare"
    words = q.split()
    hits = []
    for word in words:
        if word in ALIASES:
            hits.append(ALIASES[word])
        elif len(word) >= 5:
            match = get_close_matches(word, ALIASES, n=1, cutoff=0.81)
            if match:
                hits.append(ALIASES[match[0]])
    if hits:
        for specific in (
            "battery",
            "warranty",
            "heat",
            "gaming",
            "editing",
            "coding",
            "vram",
        ):
            if specific in hits:
                return specific
        if len(hits) > 1 and "ram" in hits and "gpu" in hits and "vram" in q:
            return "vram"
        return ",".join(dict.fromkeys(hits))
    near = get_close_matches(q, PROMPTS, n=1, cutoff=0.84)
    if near:
        return PROMPTS[near[0]]
    if q in ("what about it", "and this", "this one", "tell me more", "more"):
        return intent(clean(history[-2]["content"]), []) if history else "specs"
    return classify(q, history)


def money(n):
    return f"₹{n:,}"


def call_tool(tool, arguments, execute, msg):
    """Constrain the model to the validated tool and arguments for this intent.
    If the local runner is unavailable use the same deterministic lookup."""
    schema = {
        "type": "object",
        "properties": {
            k: {"type": "boolean" if isinstance(v, bool) else "integer", "enum": [v]}
            for k, v in arguments.items()
        },
        "required": list(arguments),
    }
    try:
        result = httpx.post(
            "http://127.0.0.1:11434/api/chat",
            timeout=8,
            json={
                "model": MODEL,
                "stream": False,
                "keep_alive": "2m",
                "options": {"num_ctx": 1024, "temperature": 0, "num_predict": 100},
                "messages": [
                    {
                        "role": "system",
                        "content": "Call the catalogue tool. Use only tool results. Never invent laptop facts.",
                    },
                    *msg.messages(),
                    {"role": "user", "content": msg.question},
                ],
                "tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": tool,
                            "description": "Look up Acer catalogue records",
                            "parameters": schema,
                        },
                    }
                ],
            },
        ).json()
        call = result["message"]["tool_calls"][0]["function"]
        if call["name"] == tool and call["arguments"] == arguments:
            return execute(**call["arguments"])
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        pass
    return execute(**arguments)


def answer(msg, selected, tools):
    q = clean(msg.question)
    original_id = selected["id"]
    topic = intent(q, msg.messages()) if q else "unknown"
    # A named laptop stays in focus for pronoun follow-ups. A new search resets it.
    search = topic in (
        "budget",
        "student",
        "rtx",
        "range",
        "cheaper",
        "extra",
    ) or q.startswith("best ")
    if not search:
        reference = q
        if (
            re.search(r"\b(its|it|that one|that model|this one|this laptop)\b", q)
            or len(q.split()) <= 4
        ):
            for turn in reversed(msg.history):
                prior = clean(turn.question)
                if re.search(
                    r"\b(best|under|cheaper|between|selected|original)\b", prior
                ):
                    break
                if re.search(r"\b(nitro|aspire|swift|alg|loq|lenovo|un)\b", prior):
                    reference = prior
                    break
        if re.search(
            r"\b(nitro|aspire|swift|alg|loq|lenovo|un|original|selected)\b", q
        ):
            reference = q
        absent = re.search(
            r"\b(nitro v|nitro|aspire 7|lenovo loq|lenovo|loq)\b", reference
        )
        if absent:
            return dict(
                status="Not available",
                source=selected["source_url"],
                picks=[],
                answer=f"I don’t know. {absent[0].title()} isn’t in this catalogue. The closest I can find here is your selected {selected['name']} with {selected['processor']} and {selected['graphics']}. Those specs apply only to the selected laptop.",
            )
        if topic != "compare":
            matches = tools.matching(reference)
            if matches:
                if len(matches) > 1 and not any(
                    r["id"] == selected["id"] for r in matches
                ):
                    return dict(
                        answer="Several configurations match. Please type the SKU you mean.",
                        status="Listed",
                        source=matches[0]["source_url"],
                        picks=matches[:6],
                    )
                selected = next(
                    (r for r in matches if r["id"] == selected["id"]), matches[0]
                )
                if topic == "unknown":
                    topic = "specs"
        if topic != "price":
            selected = call_tool(
                "get_laptop", {"ident": selected["id"]}, tools.get_laptop, msg
            )

    if topic == "price":
        value = call_tool("get_price", {"id": selected["id"]}, tools.get_price, msg)
        return dict(
            answer=f"{selected['name']} is listed at {money(value)}. This is a catalogue price, not a live quote.",
            status="Listed",
            source=selected["source_url"],
            picks=[],
        )
    name = selected["name"]
    cpu, gpu, ram, disk, display = (
        selected[k] for k in ("processor", "graphics", "memory", "storage", "display")
    )
    price = selected["price_inr"]
    summary = f"{name} · {money(price)}\n{cpu} · {gpu}\n{ram} RAM · {disk} SSD\n{display} · {selected['weight_kg']} kg"

    def reply(text, status="Listed", picks=None):
        if original_id != selected["id"]:
            text = f"{name} · {selected['sku']}\n" + text
        return dict(
            answer=text,
            status=status,
            source=selected["source_url"],
            picks=[
                {
                    k: r[k]
                    for k in (
                        "name",
                        "sku",
                        "price_inr",
                        "processor",
                        "memory",
                        "graphics",
                        "source_url",
                    )
                }
                for r in (picks or [])
            ],
        )

    def missing(reason, closest=summary):
        return reply(
            f"I don’t know. {reason}\nThe closest I can find is this: {closest}",
            "Not available",
        )

    if search:
        amounts = [
            int(number) * (1000 if k else 1)
            for number, k in re.findall(r"\b(\d+)\s*(k\b)?", q)
            if k or int(number) >= 10000
        ]
        args = {}
        if "rtx" in q or "gaming" in q:
            args["rtx"] = True
        if "coding" in q:
            args["coding"] = True
        if topic == "student" or "student" in q:
            args["student"] = True
        if topic == "cheaper":
            args["max_price"] = price - 1
        elif topic == "extra":
            args.update(min_price=price + 1, max_price=price + 10000)
        elif amounts:
            args["max_price"] = max(amounts) - int("under" in q or "below" in q)
            if len(amounts) > 1:
                args["min_price"] = min(amounts)
        if "best" in q or topic == "extra":
            args["best"] = True
        pool = call_tool("search_laptops", args, tools.search_laptops, msg)
        if not pool and amounts and topic not in ("extra", "cheaper"):
            hi = args.pop("max_price")
            args.pop("best", None)
            args["min_price"] = hi + 1
            nearest = tools.search_laptops(**args, nearest=True)
            if nearest:
                return reply(
                    "No match in that budget. This option is above your limit.",
                    "Listed",
                    nearest,
                )
        if not pool:
            return missing("No matching alternative is listed.")
        reason = (
            "I prioritised installed RAM, then SSD capacity, then lower price. This is a spec comparison, not a speed test."
            if args.get("best")
            else "Matching listings, lowest price first."
        )
        if args.get("student"):
            reason += " For students, I included models weighing up to 1.5 kg."
        return reply(
            introduce(msg, pool, reason),
            "Estimated" if args.get("best") else "Listed",
            pool,
        )

    if topic == "i5" or topic == "ryzen":
        return missing(
            "I need the exact CPU models and workload for that comparison.",
            f"This laptop has {cpu} with {ram}. For coding, compare memory needs and build times for your projects.",
        )
    if topic in ("loq", "compare", "nitro", "overheat", "ryzen", "4050", "i5"):
        others = [
            l
            for l in tools.matching(q)
            if l["id"] != selected["id"]
            and (clean(l["model"]) in q or clean(l["series"]) in q)
        ]
        if others and not re.search("nitro|lenovo|loq|aspire 7", q):
            return reply(
                summary + "\nOther matching configurations:", "Listed", others[:6]
            )
        return missing(
            "I can’t verify that comparison from the Acer listings available."
        )
    if topic == "3050" and "3050" not in gpu:
        return reply(
            f"This configuration has {gpu}. Here are the RTX options I can find. No game benchmarks are available.",
            "Not available",
            tools.search_laptops(rtx=True),
        )
    if topic in (
        "gta",
        "valorant",
        "cyberpunk",
        "settings",
        "gta6",
        "gaming",
        "3050",
        "6gb",
    ):
        return missing(
            "There are no verified game tests or FPS figures for this configuration.",
            f"{cpu}, {gpu}, {ram} RAM. Check the game’s requirements against these specs.",
        )
    if topic in ("battery", "drain"):
        return missing(
            "Battery capacity and measured runtime are missing for this model.",
            f"{name} uses {cpu} and a {display} screen. These alone can’t tell me how many hours it lasts.",
        )
    if topic in (
        "noise",
        "cooling",
        "heat",
        "hinge",
        "service",
        "warranty",
        "volt",
        "eyes",
        "ports",
        "wireless",
    ):
        return missing(
            "The catalogue has no reliable evidence for that detail.",
            display if topic == "eyes" else summary,
        )
    if topic in ("stores", "sale", "bank", "amazon", "online"):
        return missing(
            "I can’t verify live store prices, offers or price history.",
            f"{name} was listed at {money(price)}. Check the current checkout price.",
        )
    if topic in ("upgrade", "soldered"):
        if "max" in ram and topic == "upgrade":
            return reply(
                f"The listing says {ram}. It does not confirm free slots or the module layout."
            )
        return missing(
            "The exact RAM layout and upgrade options aren't confirmed.", ram
        )
    if topic == "slot":
        return missing("The number of SSD slots isn’t listed.", disk)
    if topic == "coding" and "gaming" in q:
        return reply(
            "For coding and light gaming, I looked for at least 16 GB of RAM and RTX graphics. Game performance is untested.",
            "Estimated",
            tools.search_laptops(rtx=True, coding=True),
        )
    if topic in ("coding", "editing", "celeron", "8gb", "integrated"):
        if topic == "celeron" and "Celeron" not in cpu:
            return reply(
                f"This laptop uses {cpu}. Celeron models in this catalogue are better suited to basic tasks.",
                "Estimated",
            )
        advice = (
            "I’d start with browsing, documents and small coding projects. Large builds or video projects may be limiting."
            if int(ram.split()[0]) < 16 or "Celeron" in cpu
            else "This is a reasonable starting point for everyday coding and light editing. I can’t verify game or rendering performance."
        )
        return reply(f"{cpu}, {ram} RAM and {gpu}. {advice}", "Estimated")
    if topic == "capacity":
        return reply(
            f"This model lists {disk}. A 1 TB drive offers about twice the space of 512 GB. I’d favour it for large media libraries.",
            "Estimated",
        )
    if topic == "suffix":
        return reply(
            f"This model lists {cpu}. H generally signals performance and U focuses on power efficiency. The suffix alone cannot establish speed.",
            "Estimated",
        )
    if topic == "hz":
        return reply(
            f"144 Hz means up to 144 screen refreshes per second. IPS is a panel technology. This listing says {display}."
        )
    if topic == "tgp":
        return missing(
            "TGP is the graphics power budget in watts. This model’s wattage isn’t listed.",
            gpu,
        )
    if topic == "vram":
        return missing("VRAM needs depend on the app, game and resolution.", gpu)
    fields = dict(
        cpu=cpu,
        gpu=gpu,
        ram=ram,
        storage=disk,
        display=display,
        weight=f"{selected['weight_kg']} kg",
        color=selected["color"],
        price=money(price),
        os=selected["operating_system"],
        stock=selected["availability"],
        specs=summary,
        this=summary,
    )
    parts = topic.split(",")
    if all(k in fields for k in parts):
        return reply(
            "\n".join(
                f"{k.upper()}: {fields[k]}" if k not in ("specs", "this") else summary
                for k in parts
            )
        )
    return missing("I couldn’t confirm that from the available listing.")


def introduce(msg, pool, reason):
    """Constrain model wording to claims supported by the returned rows."""
    first = pool[0]["name"]
    choices = [
        f"I found {len(pool)} matching option{'s' if len(pool) != 1 else ''}.",
        f"The first match is the {first}.",
        f"Here’s what I found, starting with the {first}.",
    ]
    data = [{k: r[k] for k in ("name", "price_inr", "memory", "storage")} for r in pool]
    try:
        response = httpx.post(
            "http://127.0.0.1:11434/api/chat",
            timeout=6,
            json={
                "model": MODEL,
                "stream": False,
                "keep_alive": "2m",
                "options": {"num_ctx": 1024, "temperature": 0, "num_predict": 65},
                "messages": [
                    {
                        "role": "system",
                        "content": "Answer in English using only the tool results. Choose one supported opening sentence.",
                    },
                    *msg.messages(),
                    {"role": "user", "content": msg.question},
                    {"role": "tool", "content": json.dumps(data)},
                ],
                "format": {
                    "type": "object",
                    "properties": {"opening": {"type": "string", "enum": choices}},
                    "required": ["opening"],
                },
            },
        )
        opening = json.loads(response.json()["message"]["content"])["opening"]
        if opening in choices:
            return opening + " " + reason
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        pass
    return reason
