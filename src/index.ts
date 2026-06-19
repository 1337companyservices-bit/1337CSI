#!/usr/bin/env node

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { registerResearchTools } from "./tools/research.js";
import { registerNotificationTools } from "./tools/notifications.js";
import { registerDataTools } from "./tools/data.js";
import { registerAnalyticsTools } from "./tools/analytics.js";
import { registerResources } from "./resources/index.js";

const server = new McpServer({
  name: "1337csi-mcp-server",
  version: "1.0.0",
});

registerResearchTools(server);
registerNotificationTools(server);
registerDataTools(server);
registerAnalyticsTools(server);
registerResources(server);

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("1337CSI MCP Server running on stdio");
}

main().catch((error) => {
  console.error("Fatal error:", error);
  process.exit(1);
});
