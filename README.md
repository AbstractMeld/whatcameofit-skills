# What came of it? — Agent Skills & MCP Distribution Pack

Portable Agent Skills and multi-client MCP configuration for **[What came of it?](https://whatcameofit.com)** (`https://api.whatcameofit.com/mcp`) — a free, keyless, stateless, read-only public catalogue of registered clinical trials, posted ClinicalTrials.gov results, rule-based GRADE certainty summaries, linked PubMed paper metadata, U.S. FDA regulatory & lot-scoped recall metadata, bioRxiv/medRxiv preprint metadata, and dated events.

Every tool returns titles, codes, dates, identifiers (`NCT`, `PMID`, `DOI`, `MeSH`, `base_drug_uuid`), and direct verification URLs — **no abstracts, no label prose, no article text, and no personal investigator contacts**.

## Included Skills

| Skill | Purpose | Core MCP Tools |
|---|---|---|
| `whatcameofit-headline-check` | Trace a health headline, social post, or press release to registered trials, regulatory status, preprints, and dated events | `search`, `get_pair_evidence`, `list_trials`, `get_treatment_regulatory`, `list_treatment_preprints`, `list_news`, `get_sources` |
| `whatcameofit-evidence-scout` | Dual-corpus launchpad briefing combining trials, GRADE certainty summaries, linked papers (`result` vs `derived`, retractions), preprints, and regulatory records | `search`, `get_pair_evidence`, `list_trials`, `list_papers`, `get_treatment_regulatory`, `list_treatment_preprints`, `list_news`, `get_sources` |
| `whatcameofit-indication-landscape` | Condition-wide treatment directory, phase/status counts with `WITHDRAWN` separated, and upcoming primary completion calendar | `search`, `list_condition_treatments`, `list_trials`, `get_pair_evidence`, `get_sources` |
| `whatcameofit-research-delta-brief` | Stateful watchlist delta digest summarizing dated registry, paper, and headline changes since `YYYY-MM-DD` (includes `scripts/diff_watchlist.py`) | `search`, `list_news`, `get_trial`, `get_sources` |
| `whatcameofit-trial-dossier` | Single-trial verification dossier anchored on full-catalogue `get_trial` with `ESTIMATED` vs `ACTUAL` date separation and misread checks | `get_trial`, `search`, `list_papers`, `get_sources` |

## Install Channels

- **MCP Server (Streamable HTTP, keyless, 60 req/min):** `https://api.whatcameofit.com/mcp`
- **Vercel Skills CLI (`skills.sh`, once public):** `npx skills add AbstractMeld/whatcameofit-skills`
- **Claude Code Plugin:** `.claude-plugin/plugin.json` + `.mcp.json` (auto-wires the remote MCP server and all 5 skills)
- **Gemini CLI / Antigravity:** `gemini-extension.json`
- **Claude.ai / Claude Desktop (non-CLI users):** Upload any pre-built bundle from `dist/*.skill` or `dist/*.zip`
- **Cursor / VS Code / ChatGPT:** See [`examples/`](examples/) and [`llms-install.md`](llms-install.md)

## Verification

```bash
node tests/lint_skills.mjs
python3 -m unittest discover -s tests
bash scripts/build-dist.sh
```
