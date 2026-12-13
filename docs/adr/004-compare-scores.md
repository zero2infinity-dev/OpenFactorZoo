# ADR-004: Score stocks from one shared price date

- **Status:** proposed
- **Context:** The compare page should score 2 to 5 stocks at today's prices. A stock's score is its rank against every other US stock, so all of them need a price. Fetching only the chosen stocks' prices when the page opens is quicker, but on a day when the market falls 3%, those stocks would look unusually weak next to everyone else's older prices. It would also make the website depend on Yahoo.
- **Decision:** `make scores` prices and ranks every stock on the same date and stores the result. The page only reads stored scores, shows the price date, and warns when the prices aren't today's. Scores use only factors that are Alive, rebuilt and not graded Low. Each is weighted by how much of its return it kept, up to 100%, and shared within its group.
- **Consequences:** Comparisons are fair, repeatable and work offline. Seeing today's prices means running a command first, which could be scheduled for each weekday evening later. Scores depend on our rebuild, so the compare page comes last. Before the site goes public, check Yahoo's terms and whether publishing stock scores brings any financial-advice rules.
