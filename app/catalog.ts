export type Laptop = {
  product_url: string | null;
  price_basis: string;
  price_checked: string;
  id: number;
  sku: string;
  name: string;
  price_inr: number;
  memory: string;
  processor: string;
  graphics: string;
  storage: string;
  display: string;
};
export const money = (n: number) => "₹" + n.toLocaleString("en-IN");

export function search(input: string, laptops: Laptop[]) {
  const q = input.toLowerCase().replaceAll(",", "");
  const numbers = Array.from(
    q.matchAll(/(\d+(?:\.\d+)?)\s*(lakhs?|lacs?|k\b|thousand|hazar|hazaar)?/g),
    (m) => Number(m[1]) * (m[2]?.startsWith("l") ? 100000 : m[2] ? 1000 : 1),
  ).filter((n) => n >= 1000);
  const range = numbers.length > 1 && /between|\bto\b|-/.test(q);
  const above = /above|over\b|more than/.test(q);
  const limit = range ? numbers[1] : numbers[0];
  const ram = q.match(/\b(4|8|12|16|24|32|64)\s*gb\b/);
  const terms =
    q.match(
      /aspire(?:\s+(?:one|lite|pro|3\b|5\b|14\b|15\b))?|swift|alg\b|ryzen(?:\s+[357]\b)?|celeron|ultra|oled|rtx|intel|amd|gaming|\d{3}\s*gb|[a-z]+\d+[a-z]*-\d+/g,
    ) ?? [];
  const use = q.match(
    /\b(study|student|office|work|coding|programming|gaming)\b/,
  )?.[1];
  const pool = laptops.filter((l) => {
    if (
      !use &&
      !limit &&
      !ram &&
      !terms.length &&
      q.trim() &&
      !/laptops?|acer|all|browse/.test(q)
    )
      return false;
    const info = [
      l.name,
      l.processor,
      l.graphics,
      l.display,
      l.storage,
      l.processor.startsWith("Ryzen") ? "amd" : "intel",
    ]
      .join(" ")
      .toLowerCase()
      .replaceAll(" ", "");
    return (
      (!ram || l.memory.startsWith(ram[1] + " ")) &&
      terms.every((t) =>
        info.includes(t === "gaming" ? "rtx" : t.replaceAll(" ", "")),
      )
    );
  });
  const matches = pool.filter(
    (l) =>
      !limit ||
      (range
        ? l.price_inr >= numbers[0] && l.price_inr <= limit
        : above
          ? l.price_inr > limit
          : /under|below|less than/.test(q)
            ? l.price_inr < limit
            : l.price_inr <= limit),
  );
  const suggested =
    !matches.length && limit && !above
      ? pool.find((l) => l.price_inr >= limit)
      : undefined;
  return {
    use,
    above,
    items: suggested ? [suggested] : matches,
    suggested,
    limit,
  };
}

export async function fetchCatalogue(query: string, signal: AbortSignal) {
  const { limit, above, use } = search(query, []);
  const url = new URL(
    "/laptops",
    process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000",
  );
  if (limit && !above) url.searchParams.set("max_price", String(limit));
  if (use) url.searchParams.set("use", use);
  async function load(): Promise<Laptop[]> {
    const res = await fetch(url, { signal, cache: "no-store" });
    if (!res.ok) throw new Error("Catalogue unavailable");
    return res.json();
  }
  const rows = await load();
  // Only widen the budget when a search needs a nearest-price suggestion.
  if (url.searchParams.has("max_price") && !search(query, rows).items.length) {
    url.searchParams.delete("max_price");
    return load();
  }
  return rows;
}
