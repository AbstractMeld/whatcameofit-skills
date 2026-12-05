# Installing What came of it? for AI Agents

## 1. Connect the remote MCP server (keyless, read-only)

Endpoint: `https://api.whatcameofit.com/mcp` (Streamable HTTP, stateless, no API key, 60 requests/minute).

- **Claude Code:**
  ```bash
  claude mcp add --transport http whatcameofit https://api.whatcameofit.com/mcp
  ```
- **Cursor / VS Code:** Copy `examples/cursor-mcp.json` or `examples/vscode-mcp.json` into your MCP configuration.
- **Gemini CLI:** Load `gemini-extension.json`.

## 2. Install the Agent Skills

- **CLI agents (`skills.sh`, once repository is public):**
  ```bash
  npx skills add AbstractMeld/whatcameofit-skills
  ```
- **Claude.ai / Claude Desktop:** Upload `dist/whatcameofit-headline-check.skill` (or any bundle in `dist/`).

## 3. REST fallback (when MCP is unavailable)

Base URL: `https://api.whatcameofit.com/v1` (keyless, read-only JSON):
- `GET /v1/search?q=<query>`
- `GET /v1/trials/<nct_id>?include_papers=true`
- `GET /v1/conditions/<mesh_ui>/treatments?stage=<stage>&offset=<n>`
- `GET /v1/treatments/<uuid>/regulatory`
- `GET /v1/treatments/<uuid>/preprints?status=<status>&offset=<n>`
- `GET /v1/pairs/<uuid>/<mesh_ui>/evidence`
- `GET /v1/sources`
- `GET /v1/build`
