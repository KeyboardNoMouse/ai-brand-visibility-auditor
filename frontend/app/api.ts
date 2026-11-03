import type { AuditResult } from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") || "http://localhost:8000";

const POLL_INTERVAL_MS = 2000;   // check every 2 seconds
const POLL_TIMEOUT_MS  = 300000; // give up after 5 minutes

export async function runAudit(
  brandName: string,
  url: string,
  onProgress?: (status: string) => void,
): Promise<AuditResult> {
  // POST to start the audit — returns 202 immediately with audit stub.
  const resp = await fetch(`${API_BASE}/audits`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ brand_name: brandName, url }),
  });

  if (!resp.ok) {
    let detail = `Request failed with status ${resp.status}`;
    try {
      const body = await resp.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore parse errors */
    }
    throw new Error(detail);
  }

  const initial = (await resp.json()) as AuditResult;
  const auditId = initial.audit.id;

  // Poll until completed or failed.
  const deadline = Date.now() + POLL_TIMEOUT_MS;
  while (Date.now() < deadline) {
    await sleep(POLL_INTERVAL_MS);

    const poll = await fetch(`${API_BASE}/audits/${auditId}`);
    if (!poll.ok) {
      throw new Error(`Polling failed with status ${poll.status}`);
    }
    const data = (await poll.json()) as AuditResult;
    const status = data.audit.status;

    onProgress?.(status);

    if (status === "completed") return data;
    if (status === "failed") {
      throw new Error(data.audit.error_message ?? "Audit failed — see server logs.");
    }
    // status is "pending" or "running" — keep polling.
  }

  throw new Error("Audit timed out after 5 minutes.");
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
