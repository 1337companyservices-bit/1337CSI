import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";

export function registerResources(server: McpServer) {
  server.resource(
    "server-info",
    "info://server",
    { description: "1337CSI MCP Server information and capabilities" },
    async () => ({
      contents: [{
        uri: "info://server",
        mimeType: "application/json",
        text: JSON.stringify({
          name: "1337CSI MCP Server",
          version: "1.0.0",
          description: "Unified research intelligence platform",
          tool_categories: {
            research: ["web_search", "fetch_url", "arxiv_search"],
            notifications: ["push_notification", "list_notifications", "mark_notification_read", "subscribe_channel", "unsubscribe_channel"],
            data: ["store_data", "retrieve_data", "list_data", "delete_data", "export_data"],
            analytics: ["json_transform", "hash_text", "encode_decode", "timestamp_convert", "text_stats"],
          },
          total_tools: 18,
        }, null, 2),
      }],
    })
  );

  server.resource(
    "health",
    "health://check",
    { description: "Server health check status" },
    async () => ({
      contents: [{
        uri: "health://check",
        mimeType: "application/json",
        text: JSON.stringify({
          status: "healthy",
          timestamp: new Date().toISOString(),
          uptime_seconds: process.uptime(),
          memory_mb: Math.round(process.memoryUsage().heapUsed / 1024 / 1024),
          node_version: process.version,
        }, null, 2),
      }],
    })
  );
}
