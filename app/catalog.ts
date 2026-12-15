import data from "../data/acer_laptops.json";
export type Laptop = (typeof data.laptops)[number];
export const laptops = data.laptops
  .slice()
  .sort((a, b) => a.price_inr - b.price_inr);
export const money = (n: number) => "₹" + n.toLocaleString("en-IN");

export function search(input: string) {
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
  const pool = laptops.filter((l) => {
    if (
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
  return { items: suggested ? [suggested] : matches, suggested, limit };
}
