import "./globals.css";
import Link from "next/link";
import Nav from "@/components/Nav";

export const metadata = {
  title: "jfwiii.net College Basketball",
  description: "Ratings, four factors and a nightly Watch Score for every D1, D2 and D3 men's game.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Serif+Display&family=DM+Mono:wght@400;500&family=Outfit:wght@300;400;500;600;700&display=swap"
        />
      </head>
      <body>
        <header className="site">
          <Link href="/" title="Scoreboard">
            <div className="ey">jfwiii.net</div>
            <div className="brand">Men's College <em>Basketball</em></div>
          </Link>
        </header>
        <Nav />
        <main>{children}</main>
        <footer className="site">
          <span>Data: ncaa.com (via henrygd/ncaa-api), ESPN · updated nightly</span>
          <a href="/methodology/">Methodology</a>
          <a href="/downloads/">Downloads</a>
          <a href="/status/">Status</a>
        </footer>
      </body>
    </html>
  );
}
