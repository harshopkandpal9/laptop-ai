"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Chat from "./Chat";
import Image from "next/image";
import { fetchCatalogue, search, money, type Laptop } from "./catalog";
import photos from "./photos.json";

function Photo({ item }: { item: Laptop }) {
  const source = (photos as Record<string, string>)[item.sku];
  return source ? (
    <Image unoptimized src={source} width={360} height={260} alt={item.name} />
  ) : (
    <svg
      className="missing"
      role="img"
      aria-label="Photo unavailable"
      viewBox="0 0 100 70"
      fill="none"
      stroke="#a9a9b0"
      strokeWidth="1.6"
    >
      <rect x="14" y="8" width="72" height="47" rx="4" />
      <path d="M8 59h84l-5 4H13zM42 24h16v15H42zM42 37l6-7 4 4 3-2 3 4" />
    </svg>
  );
}

const spots = [
  [5, 21, 10, -16],
  [19, 12, 8, 14],
  [33, 21, 6, -9],
  [51, 14, 6, 12],
  [71, 17, 9, -14],
  [91, 20, 11, 15],
  [15, 36, 9, 11],
  [83, 35, 7, -9],
  [3, 51, 12, 13],
  [96, 49, 11, -15],
  [19, 61, 7, -13],
  [81, 63, 8, 13],
  [7, 80, 11, -12],
  [26, 83, 9, 14],
  [42, 90, 7, -8],
  [61, 83, 8, 11],
  [78, 91, 10, -12],
  [94, 79, 10, 15],
];
export default function Orbit({ submitted = "" }: { submitted?: string }) {
  const router = useRouter();
  const [selected, setSelected] = useState<Laptop | null>(null);
  const [query, setQuery] = useState(submitted);
  const [laptops, setLaptops] = useState<Laptop[]>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetchCatalogue(submitted, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) setLaptops(rows);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, [submitted]);
  const result = search(submitted, laptops ?? []);
  const available = (laptops ?? []).filter((l, i) => {
    const map = photos as Record<string, string>;
    return (
      map[l.sku] &&
      !(laptops ?? [])
        .slice(0, i)
        .some((other) => map[other.sku] === map[l.sku])
    );
  });
  function show(value: string) {
    const term = value.trim();
    const href =
      term && term !== "All Acer laptops"
        ? "/laptops?q=" + encodeURIComponent(term)
        : "/laptops";
    if (failed) window.location.assign(href);
    else router.push(href);
  }
  return (
    <main
      className={submitted ? "results" : "home"}
      onPointerMove={(e) => {
        const s = e.currentTarget.style;
        s.setProperty("--x", String(e.clientX / window.innerWidth - 0.5));
        s.setProperty("--y", String(e.clientY / window.innerHeight - 0.5));
      }}
    >
      <header>
        <button className="brand" onClick={() => router.push("/")}>
          <i />
          Orbit
        </button>
        <button
          className="browse"
          onClick={() =>
            submitted ? router.push("/") : show("All Acer laptops")
          }
        >
          {submitted ? "← Home" : "Browse all ↗"}
        </button>
      </header>
      {!submitted && available.length > 0 && (
        <div className="sky" aria-hidden="true">
          {spots.map(([x, y, w, r], i) => (
            <div
              key={i}
              style={{
                left: x + "%",
                top: y + "%",
                width: w + "%",
                opacity: w <= 6 ? 0.42 : w <= 7 ? 0.7 : 1,
                transform:
                  "translate(-50%,-50%) translate(calc(var(--x,0) * " +
                  w * 6 +
                  "px),calc(var(--y,0) * " +
                  w * 5 +
                  "px)) rotate(" +
                  r +
                  "deg) rotateY(calc(var(--x,0) * 36deg)) rotateX(calc(var(--y,0) * -28deg))",
              }}
            >
              <div style={{ animationDelay: -i * 1.3 + "s" }}>
                <Photo item={available[i % available.length]} />
              </div>
            </div>
          ))}
        </div>
      )}
      <section className="center">
        {!submitted && (
          <h1>
            Find your next
            <br />
            <em>Acer laptop.</em>
          </h1>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            show(query);
          }}
        >
          <svg
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <circle cx="10" cy="10" r="7" />
            <path d="M15 15l6 6" />
          </svg>
          <input
            type="search"
            aria-label="Search laptops"
            placeholder="Try laptops under ₹50,000"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button aria-label="Search">→</button>
        </form>
        {!submitted && (
          <nav>
            {[20000, 50000, 80000].map((n) => (
              <button key={n} onClick={() => show("Under " + money(n))}>
                Under {money(n)}
              </button>
            ))}
          </nav>
        )}
      </section>
      {failed && (
        <p className="center" role="alert">
          Couldn’t reach the laptop catalogue.{" "}
          <button onClick={() => window.location.reload()}>Retry</button>
        </p>
      )}
      {submitted && !laptops && !failed && (
        <p className="center" role="status">
          Loading laptops…
        </p>
      )}
      {submitted && laptops && (
        <section className="list" aria-live="polite">
          {result.suggested ? (
            <p>
              Nothing under {money(result.limit)} in this selection. Here’s the
              closest option,{" "}
              <b>
                {result.suggested.price_inr === result.limit
                  ? "right at your limit"
                  : money(result.suggested.price_inr - result.limit) +
                    " over budget"}
                .
              </b>
            </p>
          ) : (
            <h2>
              {result.items.length
                ? result.items.length +
                  " laptop" +
                  (result.items.length === 1 ? "" : "s")
                : "No matches. Try another budget or model."}
            </h2>
          )}
          {result.items.map((l) => (
            <article
              key={l.sku}
              onPointerMove={(e) => {
                const box = e.currentTarget.getBoundingClientRect();
                e.currentTarget.style.setProperty(
                  "--mx",
                  e.clientX - box.left + "px",
                );
                e.currentTarget.style.setProperty(
                  "--my",
                  e.clientY - box.top + "px",
                );
              }}
            >
              <div className="shine" />
              <Photo item={l} />
              <div className="info">
                <h3>
                  {l.product_url ? (
                    <a
                      className="product-link"
                      href={l.product_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      title={
                        l.sku +
                        " · " +
                        (l.price_basis === "mode"
                          ? "Most frequent price"
                          : "Listed price") +
                        " · " +
                        l.price_checked
                      }
                    >
                      {l.name} ↗
                    </a>
                  ) : (
                    l.name
                  )}
                </h3>
                <strong>{money(l.price_inr)}</strong>
              </div>
              <button
                className="ask"
                aria-haspopup="dialog"
                onClick={() => setSelected(l)}
              >
                <span>Ask Questions</span>
              </button>
            </article>
          ))}
        </section>
      )}
      {selected && <Chat laptop={selected} close={() => setSelected(null)} />}
    </main>
  );
}
