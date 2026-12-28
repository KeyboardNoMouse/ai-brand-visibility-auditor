"use client";
import { useEffect, useState, useRef } from "react";
import {
  Plus,
  ArrowUpRight,
  History,
  BookOpen,
  Layers,
  LayoutDashboard,
  BarChart3,
  X,
  LockKeyhole,
  ArrowRight,
  LogOut,
  AlertCircle,
} from "lucide-react";
import type { Report, Job, Status } from "./types";
import { Dashboard, Mark, date, domain } from "./report";

async function api<T>(path: string, token = "", body?: object): Promise<T> {
  const response = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) {
    const d = (await response.json().catch(() => ({}))).detail;
    throw new Error(
      typeof d === "string" ? d : d?.[0]?.msg || "Request failed. Try again.",
    );
  }
  return response.json();
}
function failure(e: unknown) {
  return e instanceof Error ? e.message : "Something went wrong.";
}
function Compare({
  all,
  choose,
}: {
  all: Report[];
  choose: (r: Report) => void;
}) {
  const [metric, setMetric] = useState<"score" | "words">("score");
  const rows = [...all].sort((a, b) => (b[metric] ?? 0) - (a[metric] ?? 0));
  return (
    <>
      <h1>Page benchmark</h1>
      <p>
        Compare the ten public snapshots. Each row opens the underlying
        evidence.
      </p>
      <article className="panel">
        <div className="panelhead">
          <h2>
            <BarChart3 />
            Company comparison
          </h2>
          <select
            aria-label="Sort by"
            value={metric}
            onChange={(e) => setMetric(e.target.value as "score" | "words")}
          >
            <option value="score">Readiness</option>
            <option value="words">Word count</option>
          </select>
        </div>
        {rows.map((r) => (
          <button key={r.id} className="compare" onClick={() => choose(r)}>
            <span>
              <Mark name={r.name} />
              {r.name}
            </span>
            <span className="muted">{domain(r)}</span>
            <span className="track">
              <i
                style={{
                  width:
                    ((r[metric] ?? 0) /
                      (metric === "score" ? 100 : (rows[0].words ?? 1))) *
                      100 +
                    "%",
                }}
              />
            </span>
            <b>{r[metric]?.toLocaleString("en-US")}</b>
            <ArrowUpRight size={16} />
          </button>
        ))}
      </article>
    </>
  );
}
function Method() {
  return (
    <>
      <h1>How Signal works</h1>
      <p>Three separate measurements, each with its own evidence.</p>
      <div className="stack">
        <article className="panel pad">
          <h2>01 · Technical readiness</h2>
          <p>
            Eight checks add up to 100 points. They cover typed JSON-LD (20),
            meta description (15), headings (15), title (10), canonical link
            (10), alt attributes (10), readable text (10) and Open Graph tags
            (10).
          </p>
          <p>
            One H1 earns ten points and at least one H2 earns five. Text credit
            scales up to 300 words. Image credit uses the fraction with an alt
            attribute, including intentionally empty ones. Pages without images
            get full image credit. Each social tag earns five points.
          </p>
          <p>
            These are practical heuristics for static HTML. A high score cannot
            establish factual quality, assistant rankings or future citations.
          </p>
        </article>
        <article className="panel pad">
          <h2>02 · Crawler access</h2>
          <p>
            Signal evaluates the final page path against robots.txt for eight
            named crawlers. Missing rules (404 or 410) default to allowed.
            Unreachable files produce an unknown status. Permission does not
            establish that a page has been crawled. The optional llms.txt file
            carries no points.
          </p>
        </article>
        <article className="panel pad">
          <h2>03 · AI visibility</h2>
          <p>
            When configured, Gemini answers three unbranded category questions
            twice each. All tracked brands share those six responses. Mention
            rate divides matching runs by valid responses. Share of voice
            divides a brand’s hits by hits across the tracked set. Brand names
            are normalized and matched to whole list entries. Two separate
            recognition prompts are shown for inspection and excluded from both
            rates.
          </p>
          <p>
            Exa runs three category searches. Signal checks the top ten results
            for domain and page matches separately. Search rank is a retrieval
            observation. Only a direct citation in an assistant response would
            establish citation.
          </p>
          <p>
            Model versions, market, time and wording can affect results. Failed
            requests are excluded. Small samples are descriptive and should be
            repeated before drawing conclusions.
          </p>
        </article>
      </div>
    </>
  );
}
const pages = ["Overview", "Benchmark", "Audit history", "Method"];
export default function Home() {
  const [all, setAll] = useState<Report[]>([]),
    [current, setCurrent] = useState<Report>(),
    [status, setStatus] = useState<Status>();
  const [error, setError] = useState(""),
    [modalError, setModalError] = useState(""),
    [page, setPage] = useState("Overview"),
    [token, setToken] = useState(""),
    [jobs, setJobs] = useState<Job[]>([]),
    [busy, setBusy] = useState(""),
    [mode, setMode] = useState("audit");
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const initial: Promise<[Report[], Status]> =
      process.env.NEXT_PUBLIC_STATIC_DEMO === "1"
        ? fetch(
            (process.env.NEXT_PUBLIC_BASE_PATH || "") + "/snapshots.json",
          ).then(
            async (res) =>
              [
                await res.json(),
                { enabled: false, gemini: false, exa: false },
              ] as [Report[], Status],
          )
        : Promise.all([api<Report[]>("examples"), api<Status>("health")]);
    initial
      .then(([rows, info]) => {
        setAll(rows);
        setCurrent(rows[0]);
        setStatus(info);
      })
      .catch(() =>
        setError(
          "Cannot load the audit service. Check that the backend is running.",
        ),
      );
  }, []);
  function choose(r: Report) {
    setCurrent(r);
    setPage("Overview");
    setError("");
    window.scrollTo(0, 0);
  }
  function open(kind: string) {
    setMode(kind);
    setModalError("");
    dialog.current?.showModal();
  }
  async function go(p: string) {
    setPage(p);
    setError("");
    window.scrollTo(0, 0);
    if (p === "Audit history" && token)
      try {
        setJobs(await api<Job[]>("audits", token));
      } catch (e) {
        setError(failure(e));
      }
  }
  async function follow(id: string, key: string) {
    const until = Date.now() + 140000;
    while (Date.now() < until) {
      const job = await api<Job>("audits/" + id, key);
      if (job.result) {
        choose(job.result);
        return;
      }
      if (job.status === "failed")
        throw new Error(job.error || "Audit failed.");
      setBusy(
        job.status === "evaluating"
          ? "Evaluating providers…"
          : "Reading website…",
      );
      await new Promise((done) => setTimeout(done, 1500));
    }
    throw new Error("Polling stopped. Check Audit history to reopen this run.");
  }
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget),
      field = (k: string) => String(f.get(k) || "").trim();
    const key = token || field("token");
    setModalError("");
    setBusy("Connecting…");
    try {
      if (mode === "history") {
        setJobs(await api<Job[]>("audits", key));
        setToken(key);
        setPage("Audit history");
      } else {
        const job = await api<Job>("audits", key, {
          name: field("name"),
          url: field("url"),
          category: field("category"),
          peers: field("peers")
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        });
        setToken(key);
        await follow(job.id, key);
      }
      dialog.current?.close();
    } catch (e) {
      setModalError(failure(e));
    } finally {
      setBusy("");
    }
  }
  function lock() {
    setToken("");
    setJobs([]);
    choose(all[0]);
  }
  return (
    <>
      <div className="top">
        <nav>
          <button className="logo" onClick={() => go("Overview")}>
            <span>
              <i />
              <i />
              <i />
            </span>
            Signal
          </button>
          <div className="links">
            {pages.map((t, i) => {
              const Icon = [LayoutDashboard, BarChart3, History, BookOpen][i];
              return (
                <button
                  className={page === t ? "selected" : ""}
                  onClick={() => go(t)}
                  key={t}
                >
                  <Icon />
                  {t}
                </button>
              );
            })}
          </div>
          {token && (
            <button
              className="lock"
              disabled={!!busy}
              onClick={lock}
              title="Lock workspace"
            >
              <LogOut size={17} />
            </button>
          )}
          <button
            className="btn primary"
            disabled={!!busy || !status}
            onClick={() => open("audit")}
          >
            <Plus />
            New audit
          </button>
        </nav>
      </div>
      <main>
        <div className="crumb">
          <Layers size={15} />
          Brand visibility <span>/</span> {page}
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {!current && !error && <p>Loading reports…</p>}
        {current && page === "Overview" && (
          <Dashboard
            key={current.id}
            r={current}
            all={all}
            choose={choose}
            go={go}
          />
        )}
        {page === "Benchmark" && <Compare all={all} choose={choose} />}
        {page === "Method" && <Method />}
        {page === "Audit history" && (
          <>
            <h1>Audit history</h1>
            <p>Reopen a completed report or check a pending audit.</p>
            {!token ? (
              <article className="panel pad">
                <h2>
                  <LockKeyhole />
                  Private workspace
                </h2>
                <p>
                  {status?.enabled
                    ? "Use your workspace token to open saved audits."
                    : "This deployment is in public demo mode. Live audits and private history are disabled."}
                </p>
                <button
                  className="btn"
                  onClick={() =>
                    status?.enabled ? open("history") : go("Benchmark")
                  }
                >
                  {status?.enabled ? "Unlock history" : "Explore snapshots"}
                  <ArrowRight />
                </button>
              </article>
            ) : (
              <div className="panel">
                <div className="panelhead">
                  <h2>Latest runs</h2>
                  <button className="link" onClick={() => go(page)}>
                    Refresh
                  </button>
                </div>
                {!jobs.length && <p className="pad">No private audits yet.</p>}
                {jobs.map((j) => (
                  <button
                    key={j.id}
                    className="history"
                    disabled={j.status !== "done"}
                    onClick={async () => {
                      try {
                        const row = await api<Job>("audits/" + j.id, token);
                        if (row.result) choose(row.result);
                      } catch (e) {
                        setError(failure(e));
                      }
                    }}
                  >
                    <b>{j.name}</b>
                    <span>{date(j.created)}</span>
                    <span>{j.error || j.status}</span>
                    <strong>{j.score ?? "—"}</strong>
                  </button>
                ))}
              </div>
            )}
          </>
        )}
        <footer>
          <span>Signal · Brand visibility auditor</span>
          <button onClick={() => go("Method")}>
            Methodology <ArrowUpRight size={14} />
          </button>
        </footer>
      </main>
      <dialog
        ref={dialog}
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
        onClose={() => {
          dialog.current?.querySelector("form")?.reset();
        }}
      >
        <div className="panelhead">
          <h2>{mode === "history" ? "Private history" : "New audit"}</h2>
          <button
            aria-label="Close"
            disabled={!!busy}
            onClick={() => dialog.current?.close()}
          >
            <X size={21} />
          </button>
        </div>
        {!status?.enabled ? (
          <div className="pad">
            <h3>Read-only demo</h3>
            <p>
              Explore ten real company pages without API credentials. To check
              your own URL, set AUDIT_TOKEN on the server and restart. Gemini
              and Exa are optional.
            </p>
            <button
              className="btn primary"
              onClick={() => {
                dialog.current?.close();
                go("Benchmark");
              }}
            >
              Explore benchmark <ArrowRight />
            </button>
          </div>
        ) : (
          <form onSubmit={submit} className="pad">
            {!token && (
              <label>
                Workspace token
                <input
                  name="token"
                  type="password"
                  autoComplete="off"
                  required
                />
              </label>
            )}
            {mode === "audit" && (
              <>
                <label>
                  Brand name
                  <input
                    required
                    maxLength={60}
                    name="name"
                    placeholder="Stripe"
                  />
                </label>
                <label>
                  Public HTTPS page
                  <input
                    type="url"
                    name="url"
                    required
                    placeholder="https://stripe.com"
                  />
                </label>
                <label>
                  Category and market
                  <input
                    required
                    name="category"
                    minLength={3}
                    maxLength={90}
                    placeholder="Payment processing in India"
                  />
                </label>
                <label>
                  Comparison brands · optional
                  <input name="peers" placeholder="Razorpay, PayPal" />
                </label>
                <p>
                  Use a generic category without brand names. Up to four peers.{" "}
                  {status.gemini
                    ? "Gemini receives the category and brand name. "
                    : "Gemini disabled. "}
                  {status.exa ? "Exa receives the category." : "Exa disabled."}{" "}
                  Configured providers may charge per call.
                </p>
              </>
            )}
            {modalError && (
              <p role="alert" className="error">
                <AlertCircle size={16} />
                {modalError}
              </p>
            )}
            <button disabled={!!busy} className="btn primary" type="submit">
              {busy || (mode === "history" ? "Unlock" : "Run audit")}
              <ArrowRight />
            </button>
          </form>
        )}
      </dialog>
    </>
  );
}
