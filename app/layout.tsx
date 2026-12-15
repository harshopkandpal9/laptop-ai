import "./globals.css";
export const metadata = {
  title: "Orbit · Acer laptop finder",
  description:
    "Browse Acer laptops by budget and ask about their specifications.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
