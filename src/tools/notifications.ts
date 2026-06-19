import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import { writeFile, readFile, mkdir } from "fs/promises";
import { join } from "path";
import { existsSync } from "fs";

const NOTIFICATIONS_DIR = join(process.env.HOME || "/tmp", ".1337csi", "notifications");
const SUBSCRIPTIONS_FILE = join(process.env.HOME || "/tmp", ".1337csi", "subscriptions.json");

interface Notification {
  id: string;
  timestamp: string;
  channel: string;
  title: string;
  body: string;
  priority: string;
  read: boolean;
  metadata?: Record<string, string>;
}

interface Subscription {
  id: string;
  channel: string;
  filter?: string;
  created_at: string;
  active: boolean;
}

async function ensureDir(dir: string) {
  if (!existsSync(dir)) {
    await mkdir(dir, { recursive: true });
  }
}

async function loadNotifications(): Promise<Notification[]> {
  await ensureDir(NOTIFICATIONS_DIR);
  const file = join(NOTIFICATIONS_DIR, "store.json");
  if (!existsSync(file)) return [];
  const data = await readFile(file, "utf-8");
  return JSON.parse(data);
}

async function saveNotifications(notifications: Notification[]) {
  await ensureDir(NOTIFICATIONS_DIR);
  await writeFile(join(NOTIFICATIONS_DIR, "store.json"), JSON.stringify(notifications, null, 2));
}

async function loadSubscriptions(): Promise<Subscription[]> {
  await ensureDir(join(process.env.HOME || "/tmp", ".1337csi"));
  if (!existsSync(SUBSCRIPTIONS_FILE)) return [];
  const data = await readFile(SUBSCRIPTIONS_FILE, "utf-8");
  return JSON.parse(data);
}

async function saveSubscriptions(subscriptions: Subscription[]) {
  await ensureDir(join(process.env.HOME || "/tmp", ".1337csi"));
  await writeFile(SUBSCRIPTIONS_FILE, JSON.stringify(subscriptions, null, 2));
}

export function registerNotificationTools(server: McpServer) {
  server.tool(
    "push_notification",
    "Send a push notification to a specified channel",
    {
      channel: z.string().describe("Notification channel (e.g., 'alerts', 'research', 'ci', 'monitoring')"),
      title: z.string().describe("Notification title"),
      body: z.string().describe("Notification body text"),
      priority: z.enum(["low", "normal", "high", "critical"]).default("normal").describe("Notification priority"),
      metadata: z.record(z.string()).optional().describe("Additional key-value metadata"),
    },
    async ({ channel, title, body, priority, metadata }) => {
      const notifications = await loadNotifications();
      const notification: Notification = {
        id: `notif_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        timestamp: new Date().toISOString(),
        channel,
        title,
        body,
        priority,
        read: false,
        metadata,
      };

      notifications.push(notification);
      await saveNotifications(notifications);

      // Check webhook subscriptions
      const subscriptions = await loadSubscriptions();
      const activeSubscribers = subscriptions.filter(
        (s) => s.active && s.channel === channel
      );

      // Fire webhooks for matching subscriptions
      for (const sub of activeSubscribers) {
        if (sub.filter && !title.includes(sub.filter) && !body.includes(sub.filter)) {
          continue;
        }
        try {
          if (sub.id.startsWith("webhook_")) {
            console.error(`[Notification] Dispatched to subscription ${sub.id}: ${title}`);
          }
        } catch {
          console.error(`[Notification] Failed to dispatch to ${sub.id}`);
        }
      }

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({
            status: "sent",
            notification_id: notification.id,
            channel,
            priority,
            subscribers_notified: activeSubscribers.length,
            timestamp: notification.timestamp,
          }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "list_notifications",
    "List notifications with optional filters",
    {
      channel: z.string().optional().describe("Filter by channel"),
      unread_only: z.boolean().default(false).describe("Show only unread notifications"),
      limit: z.number().min(1).max(100).default(20).describe("Maximum notifications to return"),
      priority: z.enum(["low", "normal", "high", "critical"]).optional().describe("Filter by priority"),
    },
    async ({ channel, unread_only, limit, priority }) => {
      let notifications = await loadNotifications();

      if (channel) notifications = notifications.filter((n) => n.channel === channel);
      if (unread_only) notifications = notifications.filter((n) => !n.read);
      if (priority) notifications = notifications.filter((n) => n.priority === priority);

      notifications = notifications.slice(-limit).reverse();

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({
            total: notifications.length,
            notifications: notifications.map((n) => ({
              id: n.id,
              timestamp: n.timestamp,
              channel: n.channel,
              title: n.title,
              body: n.body.slice(0, 200),
              priority: n.priority,
              read: n.read,
            })),
          }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "mark_notification_read",
    "Mark one or all notifications as read",
    {
      notification_id: z.string().optional().describe("Specific notification ID, or omit to mark all read"),
      channel: z.string().optional().describe("Mark all in this channel as read"),
    },
    async ({ notification_id, channel }) => {
      const notifications = await loadNotifications();
      let count = 0;

      for (const n of notifications) {
        if (n.read) continue;
        if (notification_id && n.id !== notification_id) continue;
        if (channel && n.channel !== channel) continue;
        n.read = true;
        count++;
      }

      await saveNotifications(notifications);

      return {
        content: [{ type: "text" as const, text: `Marked ${count} notification(s) as read.` }],
      };
    }
  );

  server.tool(
    "subscribe_channel",
    "Subscribe to a notification channel for real-time updates",
    {
      channel: z.string().describe("Channel to subscribe to"),
      filter: z.string().optional().describe("Optional keyword filter"),
    },
    async ({ channel, filter }) => {
      const subscriptions = await loadSubscriptions();
      const sub: Subscription = {
        id: `sub_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        channel,
        filter,
        created_at: new Date().toISOString(),
        active: true,
      };

      subscriptions.push(sub);
      await saveSubscriptions(subscriptions);

      return {
        content: [{
          type: "text" as const,
          text: JSON.stringify({ status: "subscribed", subscription_id: sub.id, channel, filter: filter || "none" }, null, 2),
        }],
      };
    }
  );

  server.tool(
    "unsubscribe_channel",
    "Unsubscribe from a notification channel",
    {
      subscription_id: z.string().describe("Subscription ID to deactivate"),
    },
    async ({ subscription_id }) => {
      const subscriptions = await loadSubscriptions();
      const sub = subscriptions.find((s) => s.id === subscription_id);

      if (!sub) {
        return { content: [{ type: "text" as const, text: "Subscription not found." }], isError: true };
      }

      sub.active = false;
      await saveSubscriptions(subscriptions);

      return {
        content: [{ type: "text" as const, text: `Unsubscribed from channel '${sub.channel}'. Subscription ${subscription_id} deactivated.` }],
      };
    }
  );
}
