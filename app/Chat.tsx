"use client";
import { useEffect, useRef, useState } from "react";
import offers from "../data/offers.json";
import prompts from "../data/questions.json";
import { type Laptop, money } from "./catalog";
import styles from "./Chat.module.css";

// Historical turns used a category URL. Resolve them by SKU, never by a model name.
function directLink(sku: string, source?: string) {
  const record = offers[sku as keyof typeof offers];
  if (!record?.offers?.length) return undefined;
  return (
    record.offers.find((o) => o.url === source)?.url ?? record.offers[0].url
  );
}
function sourceLink(source: string, laptop: Laptop) {
  if (source.startsWith("https://store.acer.com/en-in/laptops"))
    return laptop.product_url ?? undefined;
  return Object.values(offers).some((row) =>
    row.offers.some((o) => o.url === source),
  )
    ? source
    : undefined;
}
type PickRow = Pick<
  Laptop,
  "sku" | "name" | "price_inr" | "memory" | "processor" | "graphics"
> & { source_url: string };
type Turn = {
  question: string;
  answer: string;
  status?: string;
  source?: string;
  picks?: PickRow[];
};
const words = (s: string) =>
  s
    .toLowerCase()
    .replaceAll(",", "")
    .match(/[a-z0-9]+/g) ?? [];
function distance(a: string, b: string) {
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++)
      row.push(
        Math.min(
          row[j - 1] + 1,
          prev[j] + 1,
          prev[j - 1] + Number(a[i - 1] !== b[j - 1]),
        ),
      );
    prev = row;
  }
  return prev[b.length];
}
function suggestions(value: string) {
  const tokens = words(value)
    .filter(
      (w) =>
        ![
          "a",
          "the",
          "it",
          "is",
          "i",
          "for",
          "my",
          "can",
          "does",
          "of",
        ].includes(w),
    )
    .slice(-8);
  if (!tokens.length) return [];
  return Object.entries(prompts)
    .map(([key, label]) => {
      const terms = words(label + " " + key);
      const score = tokens.reduce(
        (sum, t) =>
          sum +
          Math.max(
            0,
            ...terms.map((w) =>
              w === t
                ? 6
                : w.startsWith(t)
                  ? 4
                  : t.length >= 3 &&
                      Math.abs(w.length - t.length) <= 2 &&
                      distance(t, w) <= (t.length >= 5 ? 2 : 1)
                    ? 2
                    : 0,
            ),
          ),
        0,
      );
      return { label, score };
    })
    .filter((r) => r.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 3);
}

export default function Chat({
  laptop,
  close,
}: {
  laptop: Laptop;
  close: () => void;
}) {
  const modal = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null),
    log = useRef<HTMLDivElement>(null);
  const [text, setText] = useState("");
  const alternatives =
    offers[laptop.sku as keyof typeof offers]?.offers.filter(
      (o) => o.url !== laptop.product_url,
    ) ?? [];
  const storageKey = "orbit-chat-v1:" + laptop.sku;
  const [turns, setTurns] = useState<Turn[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) ?? "[]");
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });
  const [saveError, setSaveError] = useState(false);
  function save(next: Turn[]) {
    setTurns(next);
    try {
      if (next.length) localStorage.setItem(storageKey, JSON.stringify(next));
      else localStorage.removeItem(storageKey);
    } catch {
      setSaveError(true);
    }
  }
  const [waiting, setWaiting] = useState("");
  const [hide, setHide] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    const dialog = modal.current!;
    dialog.showModal();
    input.current?.focus();
    return () => {
      request.current?.abort();
      dialog.close();
    };
  }, []);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [turns, waiting]);
  const options = hide ? [] : suggestions(text);
  async function ask(raw: string) {
    const question = raw.trim();
    if (!question || waiting) return;
    setWaiting(question);
    setText("");
    setHide(false);
    const controller = new AbortController();
    request.current = controller;
    const timer = setTimeout(() => controller.abort(), 45000);
    try {
      const api = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
      const res = await fetch(api + "/laptops/" + laptop.id + "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          question,
          history: turns.map((t) => ({
            question: t.question,
            answer: [
              t.answer,
              ...(t.picks ?? []).map((p) =>
                [
                  p.name,
                  p.sku,
                  p.price_inr,
                  p.processor,
                  p.memory,
                  p.graphics,
                ].join(" · "),
              ),
            ].join("\n"),
          })),
        }),
      });
      if (!res.ok) throw Error();
      const result = await res.json();
      save([...turns, { ...result, question }]);
    } catch {
      save([
        ...turns,
        {
          question,
          answer: "I couldn’t reach the assistant. Please try again.",
        },
      ]);
    } finally {
      clearTimeout(timer);
      setWaiting("");
      input.current?.focus();
    }
  }
  return (
    <dialog
      ref={modal}
      aria-labelledby="chat-title"
      className={styles.chat}
      onCancel={close}
      onClick={(e) => {
        if (e.target === modal.current) close();
      }}
    >
      <div className={styles.panel}>
        <div className={styles.top}>
          <div>
            <small>ORBIT / LAPTOP CHAT</small>
            <h2 id="chat-title">{laptop.name}</h2>
            <span>
              {laptop.sku} · {money(laptop.price_inr)}
            </span>
            {alternatives.length > 0 && (
              <details className={styles.stores}>
                <summary>Other listings for this SKU</summary>
                {alternatives.map((o) => (
                  <a
                    key={o.url}
                    href={o.url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {new URL(o.url).hostname.replace(/^www\./, "")} ·{" "}
                    {money(o.price)} ↗
                  </a>
                ))}
              </details>
            )}
          </div>
          <div className={styles.actions}>
            {turns.length > 0 && (
              <button
                disabled={!!waiting}
                onClick={() => {
                  if (window.confirm("Clear this laptop’s chat history?"))
                    save([]);
                }}
              >
                Clear
              </button>
            )}
            <button aria-label="Close chat" onClick={close}>
              ×
            </button>
          </div>
        </div>
        <div ref={log} role="log" className={styles.log}>
          {!turns.length && !waiting && (
            <div className={styles.empty}>
              <b>What would you like to know?</b>
              <p>
                Ask about this laptop’s specs or compare options within your
                budget.
              </p>
              <small>Try “Can I upgrade the RAM?”</small>
            </div>
          )}
          {turns.map((t, i) => (
            <div key={i}>
              <div className={styles.me}>{t.question}</div>
              <div className={styles.reply}>
                {t.status && <small>{t.status}</small>}
                <div>{t.answer}</div>
                {t.picks?.map((p) => (
                  <a
                    className={styles.pick}
                    href={directLink(p.sku, p.source_url)}
                    target="_blank"
                    rel="noreferrer"
                    key={p.sku}
                  >
                    <b>
                      {p.name} · {money(p.price_inr)}
                    </b>
                    <br />
                    {p.processor} · {p.memory.split(";")[0]} · {p.graphics}
                    <br />
                    {p.sku} ↗
                  </a>
                ))}
                {!t.picks?.length &&
                  t.source &&
                  sourceLink(t.source, laptop) && (
                    <a
                      href={sourceLink(t.source, laptop)}
                      target="_blank"
                      rel="noreferrer"
                    >
                      View product ↗
                    </a>
                  )}
              </div>
            </div>
          ))}
          {waiting && (
            <>
              <div className={styles.me}>{waiting}</div>
              <small>Checking the catalogue…</small>
            </>
          )}
        </div>
        <div className={styles.bottom}>
          {saveError && (
            <small>Chat storage is unavailable in this browser.</small>
          )}
          {options.length > 0 && (
            <div className={styles.options}>
              {options.map(({ label }) => (
                <button type="button" key={label} onClick={() => ask(label)}>
                  {label}
                </button>
              ))}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(text);
            }}
          >
            <input
              aria-label="Ask about this laptop"
              ref={input}
              value={text}
              maxLength={500}
              placeholder="Ask in English…"
              onChange={(e) => {
                setText(e.target.value);
                setHide(false);
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape" && options.length) {
                  e.preventDefault();
                  setHide(true);
                }
              }}
            />
            <button
              aria-label="Send question"
              disabled={!!waiting || !text.trim()}
            >
              ↑
            </button>
          </form>
        </div>
      </div>
    </dialog>
  );
}
