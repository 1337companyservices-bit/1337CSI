# 1337CSI MCP Server

## Project Overview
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

Build first (`npm install && npm run build`), then register the server with an
**absolute path** — Claude Desktop launches MCP servers from an arbitrary
working directory (and ignores any `cwd` field), so a relative
`dist/index.js` fails with `MODULE_NOT_FOUND` and the server shows as
disconnected.

**Claude Desktop** (`claude_desktop_config.json` — macOS:
`~/Library/Application Support/Claude/`, Windows: `%APPDATA%\Claude\`):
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

**Claude Code**:
```bash
claude mcp add 1337csi -- node /ABSOLUTE/PATH/TO/1337CSI/dist/index.js
```

A ready-to-edit template lives at `config/mcp-servers.json`. After changing
the config, fully restart Claude Desktop (quit from the tray/menu bar, not
just close the window).

### Windows install (for Cowork)

On Windows, `scripts/install-windows.ps1` automates the steps above: it runs
`npm install && npm run build`, then writes the `1337csi` entry (with an
absolute path to `dist\index.js` and the resolved `node.exe` path) into
`%APPDATA%\Claude\claude_desktop_config.json`, and also registers the server
with the Claude Code CLI via `claude mcp add` if `claude` is on `PATH`.

```powershell
npm run install:windows
# or directly:
powershell -ExecutionPolicy Bypass -File scripts/install-windows.ps1
```

Re-run it any time the repo moves or after pulling changes that touch
`dist/`; it's safe to run repeatedly (it overwrites the existing `1337csi`
entry rather than duplicating it). Restart Claude Desktop afterward.

## Tool Categories
| Category | Tools | Purpose |
|---|---|---|
| Research | web_search, fetch_url, arxiv_search | External data retrieval |
| Notifications | push_notification, list/mark/subscribe/unsubscribe | Alert system |
| Data | store/retrieve/list/delete/export_data | Research vault |
| Analytics | json_transform, hash_text, encode_decode, timestamp_convert, text_stats | Data processing |

## Data Storage
Local file-based storage at `~/.1337csi/` with namespace-scoped JSON documents.
