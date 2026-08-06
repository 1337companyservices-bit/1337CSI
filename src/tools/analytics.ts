import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

export function registerAnalyticsTools(server: McpServer) {
  server.tool(
    "json_transform",
    "Transform and analyze JSON data with queries (filter, map, sort, aggregate)",
    {
      data: z.any().describe("Input JSON data (array or object)"),
      operation: z.enum(["filter", "map", "sort", "count", "group_by", "unique", "flatten", "pick_fields"]).describe("Transform operation"),
      field: z.string().optional().describe("Field to operate on"),
      value: z.any().optional().describe("Value for filtering/comparison"),
      operator: z.enum(["eq", "neq", "gt", "lt", "gte", "lte", "contains", "starts_with"]).optional().describe("Comparison operator for filter"),
      fields: z.array(z.string()).optional().describe("Fields to pick (for pick_fields operation)"),
      descending: z.boolean().default(false).describe("Sort in descending order"),
    },
    async ({ data, operation, field, value, operator, fields, descending }) => {
      try {
        const arr = Array.isArray(data) ? data : [data];

        let result: unknown;

        switch (operation) {
          case "filter": {
            if (!field || value === undefined) {
              return { content: [{ type: "text" as const, text: "Filter requires 'field' and 'value'" }], isError: true };
            }
            const op = operator || "eq";
            result = arr.filter((item: Record<string, unknown>) => {
              const v = item[field];
              switch (op) {
                case "eq": return v === value;
                case "neq": return v !== value;
                case "gt": return (v as number) > (value as number);
                case "lt": return (v as number) < (value as number);
                case "gte": return (v as number) >= (value as number);
                case "lte": return (v as number) <= (value as number);
                case "contains": return String(v).includes(String(value));
                case "starts_with": return String(v).startsWith(String(value));
                default: return v === value;
              }
            });
            break;
          }
          case "sort": {
            if (!field) {
              return { content: [{ type: "text" as const, text: "Sort requires 'field'" }], isError: true };
            }
            result = [...arr].sort((a: Record<string, unknown>, b: Record<string, unknown>) => {
              const va = a[field] as string | number;
              const vb = b[field] as string | number;
              const cmp = va < vb ? -1 : va > vb ? 1 : 0;
              return descending ? -cmp : cmp;
            });
            break;
          }
          case "count":
            result = { total: arr.length };
            if (field) {
              const counts: Record<string, number> = {};
              for (const item of arr) {
                const key = String((item as Record<string, unknown>)[field]);
                counts[key] = (counts[key] || 0) + 1;
              }
              result = { total: arr.length, by_field: counts };
            }
            break;
          case "group_by": {
            if (!field) {
              return { content: [{ type: "text" as const, text: "group_by requires 'field'" }], isError: true };
            }
            const groups: Record<string, unknown[]> = {};
            for (const item of arr) {
              const key = String((item as Record<string, unknown>)[field]);
              if (!groups[key]) groups[key] = [];
              groups[key].push(item);
            }
            result = groups;
            break;
          }
          case "unique": {
            if (!field) {
              result = [...new Set(arr.map((x) => JSON.stringify(x)))].map((s) => JSON.parse(s as string));
            } else {
              const seen = new Set<string>();
              result = arr.filter((item: Record<string, unknown>) => {
                const key = String(item[field]);
                if (seen.has(key)) return false;
                seen.add(key);
                return true;
              });
            }
            break;
          }
          case "flatten":
            result = arr.flat(Infinity);
            break;
          case "pick_fields": {
            if (!fields?.length) {
              return { content: [{ type: "text" as const, text: "pick_fields requires 'fields' array" }], isError: true };
            }
            result = arr.map((item: Record<string, unknown>) => {
              const picked: Record<string, unknown> = {};
              for (const f of fields) picked[f] = item[f];
              return picked;
            });
            break;
          }
          case "map":
            if (field) {
              result = arr.map((item: Record<string, unknown>) => item[field]);
            } else {
              result = arr;
            }
            break;
        }

        return {
          content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
        };
      } catch (error) {
        return {
          content: [{ type: "text" as const, text: `Transform error: ${error instanceof Error ? error.message : String(error)}` }],
          isError: true,
        };
      }
    }
  );

  server.tool(
    "hash_text",
    "Generate hash digests (SHA-256, SHA-512, MD5) for text input",
    {
      text: z.string().describe("Text to hash"),
      algorithm: z.enum(["sha256", "sha512", "md5", "sha1"]).default("sha256").describe("Hash algorithm"),
      encoding: z.enum(["hex", "base64"]).default("hex").describe("Output encoding"),
    },
    async ({ text, algorithm, encoding }) => {
      const { createHash } = await import("crypto");
      const hash = createHash(algorithm).update(text).digest(encoding);
      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({ algorithm, encoding, input_length: text.length, hash }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "encode_decode",
    "Encode or decode text (Base64, URL encoding, hex)",
    {
      text: z.string().describe("Text to encode/decode"),
      format: z.enum(["base64", "url", "hex"]).describe("Encoding format"),
      direction: z.enum(["encode", "decode"]).describe("Encode or decode"),
    },
    async ({ text, format, direction }) => {
      let result: string;

      switch (format) {
        case "base64":
          result = direction === "encode"
            ? Buffer.from(text).toString("base64")
            : Buffer.from(text, "base64").toString("utf-8");
          break;
        case "url":
          result = direction === "encode"
            ? encodeURIComponent(text)
            : decodeURIComponent(text);
          break;
        case "hex":
          result = direction === "encode"
            ? Buffer.from(text).toString("hex")
            : Buffer.from(text, "hex").toString("utf-8");
          break;
      }

      return {
        content: [{ type: "text" as const, text: JSON.stringify({ format, direction, result }, null, 2) }],
      };
    }
  );

  server.tool(
    "timestamp_convert",
    "Convert between timestamp formats (unix, ISO, human-readable)",
    {
      input: z.string().describe("Input timestamp (unix seconds/ms, ISO string, or 'now')"),
      output_format: z.enum(["unix_s", "unix_ms", "iso", "human", "all"]).default("all").describe("Output format"),
      timezone: z.string().default("UTC").describe("Timezone for human-readable output"),
    },
    async ({ input, output_format }) => {
      let date: Date;

      if (input === "now") {
        date = new Date();
      } else if (/^\d{10}$/.test(input)) {
        date = new Date(parseInt(input) * 1000);
      } else if (/^\d{13}$/.test(input)) {
        date = new Date(parseInt(input));
      } else {
        date = new Date(input);
      }

      if (isNaN(date.getTime())) {
        return { content: [{ type: "text" as const, text: "Invalid timestamp input" }], isError: true };
      }

      const formats: Record<string, string | number> = {
        unix_s: Math.floor(date.getTime() / 1000),
        unix_ms: date.getTime(),
        iso: date.toISOString(),
        human: date.toUTCString(),
      };

      const result = output_format === "all" ? formats : { [output_format]: formats[output_format] };

      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  server.tool(
    "text_stats",
    "Analyze text and return statistics (word count, character count, reading time, etc.)",
    {
      text: z.string().describe("Text to analyze"),
    },
    async ({ text }) => {
      const words = text.split(/\s+/).filter(Boolean);
      const sentences = text.split(/[.!?]+/).filter(Boolean);
      const paragraphs = text.split(/\n\s*\n/).filter(Boolean);
      const chars = text.length;
      const charsNoSpaces = text.replace(/\s/g, "").length;

      const wordFreq: Record<string, number> = {};
      for (const w of words) {
        const lw = w.toLowerCase().replace(/[^a-z0-9]/g, "");
        if (lw.length > 2) wordFreq[lw] = (wordFreq[lw] || 0) + 1;
      }

      const topWords = Object.entries(wordFreq)
        .sort(([, a], [, b]) => b - a)
        .slice(0, 10)
        .map(([word, count]) => ({ word, count }));

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({
            characters: chars,
            characters_no_spaces: charsNoSpaces,
            words: words.length,
            sentences: sentences.length,
            paragraphs: paragraphs.length,
            avg_word_length: words.length ? (charsNoSpaces / words.length).toFixed(1) : 0,
            reading_time_minutes: Math.ceil(words.length / 238),
            top_words: topWords,
          }, null, 2),
        }],
      };
    }
  );
}
