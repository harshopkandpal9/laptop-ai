"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import Orbit from "../Orbit";

function Results() {
  const params = useSearchParams();
  const price = params.get("max_price");
  const filters = [params.get("use"), price ? "up to " + price : ""]
    .filter(Boolean)
    .join(" ");
  const term = params.get("q")?.trim() || filters || "All Acer laptops";
  return <Orbit key={term} submitted={term} />;
}
export default function Laptops() {
  return (
    <Suspense fallback={<p>Loading laptops…</p>}>
      <Results />
    </Suspense>
  );
}
