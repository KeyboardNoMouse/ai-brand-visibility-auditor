import { useState } from "react";
import {
  ArrowUpRight,
  Check,
  CircleCheck,
  CircleDashed,
  ChevronDown,
  FileText,
  Gauge,
  Globe2,
  Lightbulb,
  Bot,
  Sparkles,
  ScanLine,
  ListChecks,
  Download,
  CalendarDays,
  ExternalLink,
  ArrowRight,
} from "lucide-react";
import type { Report } from "./types";
export function date(s: string) {
  return new Date(s).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}
export function domain(r: Report) {
  return new URL(r.url).hostname.replace(/^www\./, "");
}
export function Mark({ name }: { name: string }) {
  const palette: Record<string, string> = {
    Stripe: "#6560f5",
    Shopify: "#408536",
    Notion: "#24242a",
    Razorpay: "#236be9",
    Cloudflare: "#e86b20",
    Figma: "#b34376",
    Slack: "#752d73",
    GitHub: "#252939",
    Linear: "#5148cf",
    Vercel: "#121217",
  };
  return (
    <span className="mark" style={{ background: palette[name] || "#555bc6" }}>
      {name.slice(0, 1)}
    </span>
  );
}
function Meter({ score }: { score: number }) {
  return (
    <svg className="meter" viewBox="0 0 120 120" aria-hidden>
      <circle
        cx="60"
        cy="60"
        r="51"
        stroke="#ffffff26"
        strokeWidth="9"
        fill="none"
      />
      <circle
        cx="60"
        cy="60"
        r="51"
        stroke="#fff"
        strokeWidth="9"
        fill="none"
        strokeDasharray={score + " 100"}
        pathLength={100}
        strokeLinecap="round"
        transform="rotate(-90 60 60)"
      />
      <path
        d="M43 61L55 73L78 48"
        fill="none"
        stroke="white"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="6"
      />
    </svg>
  );
}
function Summary({ r, all }: { r: Report; all: Report[] }) {
  const allowed = r.bots.filter((b) => b.allowed).length;
  const unknown = r.robots === "Unavailable";
  const bars = [...all.filter((a) => a.id !== r.id), r].sort(
    (a, b) => (a.words ?? 0) - (b.words ?? 0),
  );
  const maximum = Math.max(...bars.map((b) => b.words ?? 0));
  return (
    <section className="metrics">
      <article className="hero">
        <svg
          className="waves"
          viewBox="0 0 400 210"
          preserveAspectRatio="none"
          aria-hidden
        >
          {Array.from({ length: 22 }, (_, i) => (
            <path
              key={i}
              fill="none"
              stroke="white"
              opacity=".12"
              d={`M-5 ${145 + i * 4} C140 ${340 - i * 6},250 ${-80 + i * 13},420 ${55 + i * 7}`}
            />
          ))}
        </svg>
        <div>
          <span className="label">
            <Gauge />
            Technical readiness
          </span>
          <div className="big">
            {r.score ?? "—"}
            <small>/ 100</small>
          </div>
          <span className="sub">
            {r.reason
              ? "Page unscored"
              : r.checks.filter((c) => !c.fix).length +
                " of 8 checks at full points"}
          </span>
        </div>
        {r.score !== null && <Meter score={r.score} />}
      </article>
      <article>
        <span className="label">
          <Bot />
          Crawler access
        </span>
        <div className="big">
          {unknown ? "—" : allowed}
          <small>/ {r.bots.length} allowed</small>
        </div>
        <div className="segments">
          {r.bots.map((b) => (
            <i
              title={b.bot}
              className={
                b.allowed === null ? "neutral" : b.allowed ? "" : "blocked"
              }
              key={b.bot}
            />
          ))}
        </div>
      </article>
      <article>
        <span className="label">
          <FileText />
          Page content
        </span>
        <div className="big">
          {r.words?.toLocaleString("en-US") ?? "—"}
          <small>words</small>
        </div>
        <div className="caption">
          {r.reason ? "No HTML assessed" : "vs. sample pages"}
        </div>
        <div
          hidden={!!r.reason}
          className="bars"
          aria-label="Word count comparison"
        >
          {bars.map((b) => (
            <i
              title={b.name + " · " + b.words + " words"}
              key={b.id}
              style={{
                height: Math.max(7, ((b.words ?? 0) / maximum) * 100) + "%",
                background: b.id === r.id ? "var(--violet)" : "#e0dafb",
              }}
            />
          ))}
        </div>
      </article>
    </section>
  );
}
function AI({ r }: { r: Report }) {
  const a = r.ai,
    x = r.retrieval;
  return (
    <div className="stack">
      <article className="panel pad">
        <h2>
          <Sparkles />
          Gemini recommendations
        </h2>
        {!a || a.error ? (
          <p>
            {a?.error ||
              "No model runs in this report. A live audit with Gemini enabled measures recommendations using six unbranded prompts."}
          </p>
        ) : (
          <>
            <p>
              {a.model} · {a.valid} of {a.total} valid responses. Share counts
              mentions among tracked brands only.
            </p>
            {a.metrics.map((m) => (
              <div className="line" key={m.name}>
                <b>{m.name}</b>
                <span>
                  {m.rate === null
                    ? "Unavailable"
                    : m.hits +
                      "/" +
                      a.valid +
                      " · " +
                      m.rate +
                      "% mention rate"}
                </span>
                <span>{m.share === null ? "—" : m.share + "%"} share</span>
              </div>
            ))}
            <h3>Run evidence</h3>
            {[...a.runs, ...a.probes].map((t, i) => (
              <details key={i}>
                <summary>
                  {t.prompt} · Run {t.repeat}
                </summary>
                <p>
                  {t.error ||
                    t.brands?.join(", ") ||
                    t.recognition + " — " + t.description}
                </p>
              </details>
            ))}
            <p>
              Recognition is self-reported. These answers have not been
              fact-checked.
            </p>
          </>
        )}
      </article>
      <article className="panel pad">
        <h2>
          <Globe2 />
          Exa search retrieval
        </h2>
        {!x || x.error ? (
          <p>
            {x?.error ||
              "No Exa runs in this report. Live search measures exact-page and domain ranks separately."}
          </p>
        ) : (
          <>
            <p>
              {x.valid
                ? x.domain_hits +
                  " domain hits and " +
                  x.page_hits +
                  " page hits across " +
                  x.valid +
                  " valid queries."
                : "No valid responses."}
            </p>
            {x.queries.map((q) => (
              <details key={q.query}>
                <summary>{q.query}</summary>
                <p>
                  {q.error ||
                    "Domain rank " +
                      (q.domain_rank ?? "—") +
                      " · Page rank " +
                      (q.page_rank ?? "—") +
                      " · Other domains above target: " +
                      (q.above.join(", ") || "none")}
                </p>
              </details>
            ))}
          </>
        )}
      </article>
    </div>
  );
}
function download(r: Report) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "signal-" + r.id + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
export function Dashboard({
  r,
  all,
  choose,
  go,
}: {
  r: Report;
  all: Report[];
  choose: (r: Report) => void;
  go: (s: string) => void;
}) {
  const [tab, setTab] = useState(r.reason ? "Crawler rules" : "Page checks"),
    [open, setOpen] = useState(false);
  const fixes = r.checks
    .filter((c) => c.fix)
    .sort((a, b) => b.points - b.earned - (a.points - a.earned));
  return (
    <>
      <header className="reportHead">
        <div className="identity">
          <Mark name={r.name} />
          <div>
            <button
              className="brand"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {r.name}
              <ChevronDown size={20} />
            </button>
            <a target="_blank" rel="noreferrer" href={r.url}>
              {r.url.replace("https://", "").replace(/\/$/, "")}
              <ArrowUpRight size={14} />
            </a>
          </div>
          {open && (
            <>
              <button
                className="backdrop"
                onClick={() => setOpen(false)}
                aria-label="Close page list"
              />
              <div className="menu">
                <h4>Sample reports</h4>
                {all.map((a) => (
                  <button
                    key={a.id}
                    onClick={() => {
                      choose(a);
                      setOpen(false);
                    }}
                  >
                    <Mark name={a.name} />
                    {a.name}
                    {a.id === r.id && <Check size={15} />}
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
        <div className="meta">
          <span className="pill">
            {r.source === "snapshot" ? "Public snapshot" : "Live audit"}
          </span>
          <span className="stamp">
            <CalendarDays size={15} />
            {date(r.captured)}
          </span>
          <button className="btn" onClick={() => download(r)}>
            <Download /> Export JSON
          </button>
        </div>
      </header>
      <Summary r={r} all={all} />
      <div className="tabs">
        {["Page checks", "Crawler rules", "AI visibility"].map((t, i) => {
          const Icon = [ListChecks, ScanLine, Sparkles][i];
          return (
            <button
              key={t}
              className={t === tab ? "selected" : ""}
              onClick={() => setTab(t)}
            >
              <Icon />
              {t}
            </button>
          );
        })}
      </div>
      {tab === "AI visibility" ? (
        <AI r={r} />
      ) : (
        <section className="split">
          <article className="panel">
            {tab === "Page checks" && r.reason ? (
              <div className="pad">
                <h2>Page unavailable</h2>
                <p>{r.reason}</p>
              </div>
            ) : tab === "Page checks" ? (
              <>
                <div className="panelhead">
                  <h2>Readiness breakdown</h2>
                  <span>8 checks</span>
                </div>
                <div className="checkrow tablehead">
                  <span>Check</span>
                  <span>Evidence</span>
                  <span>Points</span>
                </div>
                {r.checks.map((c) => (
                  <div key={c.label} className="checkrow">
                    <b>
                      {c.fix ? (
                        <CircleDashed className="amber" />
                      ) : (
                        <CircleCheck className="green" />
                      )}
                      {c.label}
                    </b>
                    <span>{c.detail}</span>
                    <strong>
                      {c.earned} <em>/ {c.points}</em>
                    </strong>
                  </div>
                ))}
              </>
            ) : (
              <>
                <div className="panelhead">
                  <h2>Crawler policy</h2>
                  <span>Audited path</span>
                </div>
                {r.bots.map((b) => (
                  <div className="checkrow" key={b.bot}>
                    <b>{b.bot}</b>
                    <span>{b.group}</span>
                    <strong className={b.allowed ? "green" : "amber"}>
                      {b.allowed === null
                        ? "Unknown"
                        : b.allowed
                          ? "Allowed"
                          : "Blocked"}
                    </strong>
                  </div>
                ))}
              </>
            )}
          </article>
          <aside className="stack">
            <article className="panel pad">
              <h2>
                <Lightbulb />
                Priority actions
              </h2>
              {r.reason ? (
                <p>{r.reason} Review the site policy before trying again.</p>
              ) : fixes.length === 0 ? (
                <p>
                  All eight checks earned full points. Review the crawler rules
                  and verify the content manually.
                </p>
              ) : (
                fixes.map((c) => (
                  <div className="fix" key={c.label}>
                    <span className="gain">
                      +{Number((c.points - c.earned).toFixed(1))} pts
                    </span>
                    <h3>{c.label}</h3>
                    <p>{c.fix}</p>
                  </div>
                ))
              )}
              <button className="link" onClick={() => go("Method")}>
                How scoring works <ArrowRight />
              </button>
            </article>
            <article className="panel pad">
              <h2>
                <Globe2 />
                Discovery files
              </h2>
              {["robots", "llms"].map((k) => (
                <div className="file" key={k}>
                  <a
                    href={new URL("/" + k + ".txt", r.url).href}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {k}.txt <ExternalLink size={13} />
                  </a>
                  <span
                    className={
                      r[k as "llms" | "robots"] === "Found" ? "green" : "amber"
                    }
                  >
                    {r[k as "llms" | "robots"]}
                  </span>
                </div>
              ))}
              {r.llms_links !== null && (
                <p className="footnote">
                  {r.llms_links} absolute Markdown links in llms.txt
                </p>
              )}
            </article>
            <p className="footnote">
              Based on static HTML and declared crawler rules. AI
              recommendations are measured separately.
            </p>
          </aside>
        </section>
      )}
    </>
  );
}
