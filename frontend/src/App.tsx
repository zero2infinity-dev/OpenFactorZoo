import Compare from "./Compare";
import FactorPage from "./FactorPage";
import Method from "./Method";
import Scoreboard from "./Scoreboard";

const LINKS = [
  ["/", "All factors"],
  ["/compare", "Compare"],
  ["/method", "Method"],
];

export default function App() {
  // Pages are ordinary links, so the address is all we need to choose one.
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  const factor = path.match(/^\/factor\/([^/]+)$/);
  return (
    <>
      <nav>
        {LINKS.map(([href, name]) => (
          <a key={href} href={href} aria-current={path === href ? "page" : undefined}>
            {name}
          </a>
        ))}
      </nav>
      <main>
        {factor ? (
          <FactorPage slug={factor[1]} />
        ) : path === "/method" ? (
          <Method />
        ) : path === "/compare" ? (
          <Compare />
        ) : path === "/" ? (
          <Scoreboard />
        ) : (
          <h1>Page not found</h1>
        )}
      </main>
      <footer>
        <p>
          Returns before and after each paper come from Chen and Zimmermann (2022), Open Source
          Cross Sectional Asset Pricing, Critical Finance Review. Get{" "}
          <a href="https://huggingface.co/datasets/OpenSourceAP/CrossSection">their returns</a>,
          shared under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. We
          calculated the verdicts from their data.
        </p>
        <p>Research, not investment advice.</p>
      </footer>
    </>
  );
}
