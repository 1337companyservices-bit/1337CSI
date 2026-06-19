import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

export function registerResearchTools(server: McpServer) {
  server.tool(
    "web_search",
    "Search the web for research information using multiple search engines",
    {
      query: z.string().describe("Search query string"),
      max_results: z.number().min(1).max(50).default(10).describe("Maximum number of results"),
      search_type: z.enum(["general", "news", "academic", "patents"]).default("general").describe("Type of search"),
    },
    async ({ query, max_results, search_type }) => {
      try {
        const encodedQuery = encodeURIComponent(query);
        const searchUrls: Record<string, string> = {
          general: `https://api.duckduckgo.com/?q=${encodedQuery}&format=json&no_html=1&no_redirect=1`,
          news: `https://api.duckduckgo.com/?q=${encodedQuery}&format=json&no_html=1&t=news`,
          academic: `https://api.semanticscholar.org/graph/v1/paper/search?query=${encodedQuery}&limit=${max_results}&fields=title,abstract,year,authors,url,citationCount`,
          patents: `https://api.duckduckgo.com/?q=patent+${encodedQuery}&format=json&no_html=1`,
        };

        const url = searchUrls[search_type];
        const response = await fetch(url);

        if (!response.ok) {
          return {
            content: [{ type: "text" as const, text: `Search request failed: ${response.status} ${response.statusText}` }],
            isError: true,
          };
        }

        const data = await response.json();
        let results: string;

        if (search_type === "academic") {
          const papers = (data as { data?: Array<{ title: string; abstract?: string; year?: number; citationCount?: number; url?: string; authors?: Array<{ name: string }> }> }).data || [];
          results = papers
            .slice(0, max_results)
            .map((p, i) => {
              const authors = p.authors?.map((a) => a.name).join(", ") || "Unknown";
              return `${i + 1}. ${p.title}\n   Authors: ${authors}\n   Year: ${p.year || "N/A"} | Citations: ${p.citationCount || 0}\n   ${p.abstract?.slice(0, 200) || "No abstract"}...\n   URL: ${p.url || "N/A"}`;
            })
            .join("\n\n");
        } else {
          const ddg = data as { AbstractText?: string; RelatedTopics?: Array<{ Text?: string; FirstURL?: string }> };
          const topics = ddg.RelatedTopics || [];
          results = [
            ddg.AbstractText ? `Summary: ${ddg.AbstractText}\n` : "",
            ...topics.slice(0, max_results).map((t, i) => `${i + 1}. ${t.Text || "N/A"}\n   URL: ${t.FirstURL || "N/A"}`),
          ]
            .filter(Boolean)
            .join("\n\n");
        }

        return {
          content: [{ type: "text" as const, text: results || "No results found." }],
        };
      } catch (error) {
        return {
          content: [{ type: "text" as const, text: `Search error: ${error instanceof Error ? error.message : String(error)}` }],
          isError: true,
        };
      }
    }
  );

  server.tool(
    "fetch_url",
    "Fetch and extract content from a URL",
    {
      url: z.string().url().describe("URL to fetch"),
      extract: z.enum(["text", "html", "headers", "all"]).default("text").describe("What to extract"),
      timeout_ms: z.number().min(1000).max(30000).default(10000).describe("Request timeout in milliseconds"),
    },
    async ({ url, extract, timeout_ms }) => {
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeout_ms);

        const response = await fetch(url, {
          signal: controller.signal,
          headers: { "User-Agent": "1337CSI-MCP-Server/1.0" },
        });

        clearTimeout(timeoutId);

        const headers = Object.fromEntries(response.headers.entries());
        const body = await response.text();

        let result: string;
        switch (extract) {
          case "headers":
            result = JSON.stringify(headers, null, 2);
            break;
          case "html":
            result = body;
            break;
          case "all":
            result = `Status: ${response.status}\nHeaders:\n${JSON.stringify(headers, null, 2)}\n\nBody:\n${body}`;
            break;
          default:
            result = body.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
        }

        return {
          content: [{ type: "text" as const, text: result.slice(0, 50000) }],
        };
      } catch (error) {
        return {
          content: [{ type: "text" as const, text: `Fetch error: ${error instanceof Error ? error.message : String(error)}` }],
          isError: true,
        };
      }
    }
  );

  server.tool(
    "arxiv_search",
    "Search arXiv for academic papers",
    {
      query: z.string().describe("Search query for arXiv papers"),
      max_results: z.number().min(1).max(50).default(10).describe("Maximum results to return"),
      sort_by: z.enum(["relevance", "lastUpdatedDate", "submittedDate"]).default("relevance").describe("Sort order"),
    },
    async ({ query, max_results, sort_by }) => {
      try {
        const encodedQuery = encodeURIComponent(query);
        const url = `https://export.arxiv.org/api/query?search_query=all:${encodedQuery}&start=0&max_results=${max_results}&sortBy=${sort_by}`;
        const response = await fetch(url);

        if (!response.ok) {
          return {
            content: [{ type: "text" as const, text: `arXiv request failed: ${response.status}` }],
            isError: true,
          };
        }

        const xml = await response.text();
        const entries = xml.split("<entry>").slice(1);

        const results = entries.map((entry, i) => {
          const getTag = (tag: string) => {
            const match = entry.match(new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`));
            return match?.[1]?.trim() || "N/A";
          };
          const title = getTag("title").replace(/\s+/g, " ");
          const summary = getTag("summary").replace(/\s+/g, " ").slice(0, 200);
          const published = getTag("published").slice(0, 10);
          const idMatch = entry.match(/<id>(.*?)<\/id>/);
          const id = idMatch?.[1] || "N/A";

          const authorMatches = [...entry.matchAll(/<name>(.*?)<\/name>/g)];
          const authors = authorMatches.map((m) => m[1]).join(", ");

          return `${i + 1}. ${title}\n   Authors: ${authors}\n   Published: ${published}\n   Abstract: ${summary}...\n   URL: ${id}`;
        });

        return {
          content: [{ type: "text" as const, text: results.join("\n\n") || "No results found." }],
        };
      } catch (error) {
        return {
          content: [{ type: "text" as const, text: `arXiv error: ${error instanceof Error ? error.message : String(error)}` }],
          isError: true,
        };
      }
    }
  );
}
