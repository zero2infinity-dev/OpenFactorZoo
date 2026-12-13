import FactorPage from "./FactorPage";
import Scoreboard from "./Scoreboard";

export default function App() {
  // Pages are ordinary links, so the address is all we need to choose one.
  const factor = window.location.pathname.match(/^\/factor\/([^/]+)$/);
  return <main>{factor ? <FactorPage slug={factor[1]} /> : <Scoreboard />}</main>;
}
