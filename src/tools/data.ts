import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { writeFile, readFile, mkdir } from "fs/promises";
import { join } from "path";
import { existsSync } from "fs";
import { homedir } from "os";

const DATA_DIR = join(homedir(), ".1337csi", "data");

async function ensureDir(dir: string) {
  if (!existsSync(dir)) {
    await mkdir(dir, { recursive: true });
  }
}

export function registerDataTools(server: McpServer) {
  server.tool(
    "store_data",
    "Store structured data in the local research vault with namespace support",
    {
      namespace: z.string().describe("Data namespace (e.g., 'compounds', 'trials', 'papers')"),
      key: z.string().describe("Unique key for the data entry"),
      value: z.any().describe("Data to store (any JSON-serializable value)"),
      tags: z.array(z.string()).optional().describe("Tags for categorization"),
    },
    async ({ namespace, key, value, tags }) => {
      const nsDir = join(DATA_DIR, namespace);
      await ensureDir(nsDir);

      const entry = {
        key,
        value,
        tags: tags || [],
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };

      const filePath = join(nsDir, `${key}.json`);
      const isUpdate = existsSync(filePath);

      if (isUpdate) {
        const existing = JSON.parse(await readFile(filePath, "utf-8"));
        entry.created_at = existing.created_at;
      }

      await writeFile(filePath, JSON.stringify(entry, null, 2));

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({
            status: isUpdate ? "updated" : "created",
            namespace,
            key,
            tags: entry.tags,
            timestamp: entry.updated_at,
          }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "retrieve_data",
    "Retrieve stored data from the research vault",
    {
      namespace: z.string().describe("Data namespace"),
      key: z.string().describe("Key to retrieve"),
    },
    async ({ namespace, key }) => {
      const filePath = join(DATA_DIR, namespace, `${key}.json`);

      if (!existsSync(filePath)) {
        return {
          content: [{ type: "text" as const, text: `No data found for ${namespace}/${key}` }],
          isError: true,
        };
      }

      const data = await readFile(filePath, "utf-8");
      return { content: [{ type: "text" as const, text: data }] };
    }
  );

  server.tool(
    "list_data",
    "List all keys in a namespace or all namespaces",
    {
      namespace: z.string().optional().describe("Namespace to list, or omit for all namespaces"),
      tag: z.string().optional().describe("Filter by tag"),
    },
    async ({ namespace, tag }) => {
      await ensureDir(DATA_DIR);
      const { readdir } = await import("fs/promises");

      if (!namespace) {
        const entries = await readdir(DATA_DIR, { withFileTypes: true });
        const namespaces = entries.filter((e) => e.isDirectory()).map((e) => e.name);
        return {
          content: [{ type: "text" as const, text: JSON.stringify({ namespaces }, null, 2) }],
        };
      }

      const nsDir = join(DATA_DIR, namespace);
      if (!existsSync(nsDir)) {
        return { content: [{ type: "text" as const, text: `Namespace '${namespace}' not found.` }] };
      }

      const files = await readdir(nsDir);
      let items = await Promise.all(
        files
          .filter((f) => f.endsWith(".json"))
          .map(async (f) => {
            const data = JSON.parse(await readFile(join(nsDir, f), "utf-8"));
            return { key: data.key, tags: data.tags, updated_at: data.updated_at };
          })
      );

      if (tag) {
        items = items.filter((item) => item.tags.includes(tag));
      }

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({ namespace, count: items.length, items }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "delete_data",
    "Delete a data entry from the research vault",
    {
      namespace: z.string().describe("Data namespace"),
      key: z.string().describe("Key to delete"),
    },
    async ({ namespace, key }) => {
      const filePath = join(DATA_DIR, namespace, `${key}.json`);

      if (!existsSync(filePath)) {
        return {
          content: [{ type: "text" as const, text: `No data found for ${namespace}/${key}` }],
          isError: true,
        };
      }

      const { unlink } = await import("fs/promises");
      await unlink(filePath);

      return {
        content: [{ type: "text" as const, text: `Deleted ${namespace}/${key}` }],
      };
    }
  );

  server.tool(
    "export_data",
    "Export all data from a namespace as a single JSON document",
    {
      namespace: z.string().describe("Namespace to export"),
    },
    async ({ namespace }) => {
      const nsDir = join(DATA_DIR, namespace);
      if (!existsSync(nsDir)) {
        return { content: [{ type: "text" as const, text: `Namespace '${namespace}' not found.` }], isError: true };
      }

      const { readdir } = await import("fs/promises");
      const files = await readdir(nsDir);
      const entries = await Promise.all(
        files
          .filter((f) => f.endsWith(".json"))
          .map(async (f) => JSON.parse(await readFile(join(nsDir, f), "utf-8")))
      );

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({ namespace, exported_at: new Date().toISOString(), count: entries.length, entries }, null, 2),
        }],
      };
    }
  );
}
