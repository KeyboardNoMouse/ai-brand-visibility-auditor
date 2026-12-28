# Evaluation notebook

## Public page observations · 28 December 2026

Signal captured HTML and discovery files from ten public sites. The capture script uses a fixed list of hosts and curl through the available network proxy. It checks the SignalAudit policy on each page hop. It shares page selection, permission logic and scoring code with the service. The production aiohttp transport uses a separate restricted resolver. Website content, localization and proxy caches can affect the observations.

| Final page | Readiness / 100 | Words | Agents allowed / 8 | llms.txt links |
|---|---:|---:|---:|---:|
| [Stripe](https://stripe.com/in) | 90 | 2,015 | 8 | 307 |
| [Razorpay](https://razorpay.com/) | 90 | 5,837 | 8 | 99 |
| [Shopify](https://www.shopify.com/) | 80 | 1,132 | 8 | 74 |
| [Notion](https://www.notion.com/) | 100 | 523 | 8 | 48 |
| [Cloudflare](https://www.cloudflare.com/) | 90 | 1,197 | 8 | 90 |
| [Figma](https://www.figma.com/) | 100 | 642 | 5 | Missing |
| [Slack](https://slack.com/intl/en-in/) | 80 | 1,956 | 8 | 165 |
| [GitHub](https://github.com/) | 80 | 1,133 | 8 | 117 |
| [Vercel](https://vercel.com/) | 100 | 565 | 8 | 115 |
| [Linear](https://linear.app/) | 80 | 756 | 8 | 186 |

The [stored observations](../data/snapshots.json) contain dated check results and decision details. The table counts absolute Markdown links in llms.txt, including duplicates. Signal does not follow these links. The capture retains neither full website copies nor API keys.

**Two examples to inspect**

- Stripe redirected to its India page. The static HTML contained two nonempty H1s and five H2s, earning 5 of 15 heading points. View the page source before changing a live site.
- Figma earned full technical points while its captured rules disallowed the three tracked training bots. Its llms.txt returned 404. These observations illustrate why the report separates HTML readiness, bot permissions and model recommendations.

The 80 page checks and 80 agent decisions are descriptive observations. This panel is small and concentrated in software companies. It cannot establish whether any change improves assistant recommendations.

### How scoring works

| Check | Points | Credit |
|---|---:|---|
| Title | 10 | Nonempty title |
| Meta description | 15 | Nonempty description |
| Structured data | 20 | At least one typed JSON-LD node |
| Headings | 15 | Exactly one nonempty H1 earns 10 and any nonempty H2 earns 5 |
| Canonical | 10 | Nonempty canonical href |
| Image attributes | 10 | Proportion of img elements with an alt attribute. No images earns full credit |
| Static text | 10 | Linear up to 300 whitespace-delimited words after removing scripts, styles and noscript |
| Open Graph | 10 | 5 each for og:title and og:description |

This rubric tests presence and structure. It does not validate factual accuracy, the meaning of alt text or the appropriateness of a heading layout. A blocked or insufficient page receives no score.

To refresh all observations with the Python environment activated and curl on PATH, run `python scripts/capture.py`. This makes real public requests. An incomplete panel leaves the prior JSON unchanged. Review the new observations and update this table, screenshots and browser test assumptions together.

## Brand matching experiment

The candidate responses in [mentions.csv](../data/mentions.csv) are hand-written examples, separate from the captured websites. There are two positive and two negative cases per brand. Labels refer to the parent brand, allowing corporate suffixes and spelling variants. Distinct named products and unrelated companies count as negative under this policy.

| Matching method | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Case-insensitive substring | 19 | 11 | 1 | 9 | 63.3% | 95.0% | 0.760 |
| Normalized whole entry | 16 | 0 | 4 | 20 | 100% | 80.0% | 0.889 |

A substring match counts GitHub Copilot as GitHub. Whole-entry matching prevents that error, but misses variants such as Razor Pay. Normalization uses Unicode NFKC, case folding, punctuation splitting and a short suffix list. Inspect all [misclassifications](../data/evaluation.json) before changing it.

Run `python scripts/evaluate.py --check` to reproduce the committed metrics. Running without the flag refreshes evaluation.json. This fixture is a regression check designed around known edge cases. It is neither a held-out accuracy estimate nor a benchmark of Gemini.

## Interpreting a live run

Each unbranded prompt is repeated twice. For a tracked brand, mention rate is the number of valid lists containing its name divided by the number of valid lists. A repeated name counts once in a list. Report coverage alongside the rate. For example, three hits out of three valid replies with three failed calls give a 100% observed rate with 50% coverage. Zero valid responses give an unavailable rate.

Share of voice divides the brand's hits by the total hits among the tracked brands. It depends on the chosen peers. A single tracked brand can take the entire share. Exa counts the first ten results and compares the normalized host, path and query for page matches, ignoring a leading www and trailing slash. Model recognition and retrieval remain separate observations.
