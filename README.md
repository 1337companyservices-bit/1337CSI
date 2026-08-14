# 1337CSI MCP Server

Custom MCP (Model Context Protocol) server for the 1337CSI research intelligence platform. Provides 18 tools across 4 categories plus 2 resources.

## Build & Run

```bash
npm install
npm run build     # TypeScript -> dist/
npm run dev       # Development mode with tsx
npm start         # Production mode
npm run typecheck # Type checking only
```

## Architecture

- `src/index.ts` — Server entry point, registers all tool modules
- `src/tools/research.ts` — Web search, URL fetch, arXiv search
- `src/tools/notifications.ts` — Push notifications, subscriptions, channels
- `src/tools/data.ts` — Local research vault (namespace/key-value store)
- `src/tools/analytics.ts` — JSON transforms, hashing, encoding, text stats
- `src/resources/index.ts` — Server info and health check resources

## MCP Integration

Add to Claude Code settings, using an **absolute path** to `dist/index.js`
(see `CLAUDE.md` for why a relative path fails when Claude Desktop/Cowork
launches the server):

```json
{
  "mcpServers": {
    "1337csi": {
      "command": "node",
      "args": ["/ABSOLUTE/PATH/TO/1337CSI/dist/index.js"]
    }
  }
}
```

### Windows

Run the installer, which builds the server and registers it with Claude
Desktop and, if present, the Claude Code CLI:

```powershell
npm run install:windows
```

## Tool Categories

| Category | Tools | Purpose |
|---|---|---|
| Research | web_search, fetch_url, arxiv_search | External data retrieval |
| Notifications | push_notification, list/mark/subscribe/unsubscribe | Alert system |
| Data | store/retrieve/list/delete/export_data | Research vault |
| Analytics | json_transform, hash_text, encode_decode, timestamp_convert, text_stats | Data processing |

## Data Storage

Local file-based storage at `~/.1337csi/` with namespace-scoped JSON documents.
