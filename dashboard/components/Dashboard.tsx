"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import Resources from "@/components/Resources";
import {
  api, AuthError, CATEGORIES, SosRequest, Stats, STATUSES, timeAgo, URGENCIES, urgencyColor,
} from "@/lib/api";

const RequestMap = dynamic(() => import("@/components/RequestMap"), {
  ssr: false,
  loading: () => <div className="map-loading">Loading map...</div>,
});

type ListResponse = { total: number; items: SosRequest[] };

export default function Dashboard({ onSignOut }: { onSignOut: () => void }) {
  const [tab, setTab] = useState<"requests" | "resources">("requests");
  const [items, setItems] = useState<SosRequest[]>([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState<Stats | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [category, setCategory] = useState("");
  const [urgency, setUrgency] = useState("");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    if (urgency) params.set("urgency", urgency);
    if (status) params.set("status", status);
    if (q.trim()) params.set("q", q.trim());
    try {
      const [list, st] = await Promise.all([
        api<ListResponse>(`/api/requests?${params.toString()}`),
        api<Stats>("/api/stats"),
      ]);
      setItems(list.items);
      setTotal(list.total);
      setStats(st);
      setError("");
      setLastUpdate(new Date());
    } catch (e) {
      if (e instanceof AuthError) onSignOut();
      else if (e instanceof TypeError) setError("Cannot reach the server. Retrying...");
      else setError((e as Error).message);
    }
  }, [category, urgency, status, q, onSignOut]);

  // Poll every 5 seconds so new synced requests show up quickly.
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  const selected = items.find((i) => i.message_id === selectedId) || null;
  const count = (m: Record<string, number> | undefined, k: string) => (m && m[k]) || 0;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <strong>JIBONMESH</strong>
          <span className="muted">Rescue dashboard</span>
        </div>
        <nav>
          <button className={tab === "requests" ? "tab active" : "tab"} onClick={() => setTab("requests")}>Requests</button>
          <button className={tab === "resources" ? "tab active" : "tab"} onClick={() => setTab("resources")}>Resources</button>
        </nav>
        <div className="stats">
          <span className="chip" style={{ borderColor: urgencyColor("Critical") }}>{count(stats?.by_urgency, "Critical")} critical</span>
          <span className="chip" style={{ borderColor: urgencyColor("High") }}>{count(stats?.by_urgency, "High")} high</span>
          <span className="chip">{stats?.total ?? 0} total</span>
          <span className="chip">{count(stats?.by_status, "RESOLVED")} resolved</span>
        </div>
        <button onClick={onSignOut}>Sign out</button>
      </header>

      {error && <div className="banner error" role="alert">{error}</div>}

      {tab === "resources" ? (
        <Resources />
      ) : (
        <main className="split">
          <section className="panel list-panel">
            <div className="filters">
              <input placeholder="Search text or ID" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" />
              <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
                <option value="">All categories</option>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
              <select value={urgency} onChange={(e) => setUrgency(e.target.value)} aria-label="Urgency">
                <option value="">All urgency</option>
                {URGENCIES.map((u) => <option key={u}>{u}</option>)}
              </select>
              <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
                <option value="">All status</option>
                {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
              </select>
            </div>
            <p className="muted small">
              {total} request{total === 1 ? "" : "s"}, highest priority first
              {lastUpdate ? ` · updated ${lastUpdate.toLocaleTimeString()}` : ""}
            </p>
            <ul className="req-list">
              {items.length === 0 && (
                <li className="empty">No requests match. New SOS messages appear here after a phone syncs.</li>
              )}
              {items.map((r) => (
                <li key={r.message_id}>
                  <button
                    className={r.message_id === selectedId ? "req selected" : "req"}
                    style={{ borderLeftColor: urgencyColor(r.urgency) }}
                    onClick={() => setSelectedId(r.message_id)}
                  >
                    <span className="req-head">
                      <b style={{ color: urgencyColor(r.urgency) }}>{r.urgency || "Unclassified"}</b>
                      <span>{r.category || "-"}</span>
                      <span className="muted">{timeAgo(r.created_at)}</span>
                    </span>
                    <span className="req-text">{r.text}</span>
                    <span className="req-meta">
                      {r.status.replace("_", " ")}
                      {r.people_count ? ` · ${r.people_count} people` : ""}
                      {r.latitude == null ? " · no location" : ""}
                      {r.duplicate_of ? " · possible repeat" : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="right-col">
            <div className="map-box">
              <RequestMap items={items} selectedId={selectedId} onSelect={setSelectedId} />
            </div>
            <Detail key={selected?.message_id || "none"} summary={selected} onSaved={load} onAuthError={onSignOut} />
          </section>
        </main>
      )}
    </div>
  );
}

function Detail({ summary, onSaved, onAuthError }: { summary: SosRequest | null; onSaved: () => void; onAuthError: () => void }) {
  const [full, setFull] = useState<SosRequest | null>(summary);
  const [category, setCategory] = useState(summary?.category || "Other");
  const [urgency, setUrgency] = useState(summary?.urgency || "Medium");
  const [status, setStatus] = useState(summary?.status || "SYNCED");
  const [team, setTeam] = useState(summary?.assigned_team || "");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!summary) return;
    api<SosRequest>(`/api/requests/${summary.message_id}`)
      .then(setFull)
      .catch((e) => {
        if (e instanceof AuthError) onAuthError();
      });
  }, [summary, onAuthError]);

  if (!summary) {
    return (
      <section className="panel detail">
        <p className="muted">Select a request from the list or the map to review it.</p>
      </section>
    );
  }
  const r = full || summary;

  async function save() {
    setMsg("");
    try {
      await api(`/api/requests/${summary!.message_id}`, {
        method: "PATCH",
        body: JSON.stringify({ category, urgency, status, assigned_team: team }),
      });
      setMsg("Saved");
      onSaved();
    } catch (e) {
      if (e instanceof AuthError) onAuthError();
      else setMsg((e as Error).message);
    }
  }

  return (
    <section className="panel detail">
      <h2>
        <span style={{ color: urgencyColor(r.urgency) }}>{r.urgency || "Unclassified"}</span> {r.category || ""}
      </h2>
      <p className="sos-text">{r.text}</p>
      <dl className="facts">
        <dt>Sent</dt><dd>{new Date(r.created_at).toLocaleString()}</dd>
        <dt>Location</dt>
        <dd>{r.latitude != null && r.longitude != null ? `${r.latitude.toFixed(5)}, ${r.longitude.toFixed(5)}` : "Not shared"}</dd>
        <dt>People</dt><dd>{r.people_count ?? "Not stated"}</dd>
        <dt>Needs</dt><dd>{r.needs.length ? r.needs.join(", ") : "Not stated"}</dd>
        <dt>Relay</dt>
        <dd>
          {r.hop_count} hop{r.hop_count === 1 ? "" : "s"}
          {r.path && r.path.length ? ` · path: ${r.path.join(" → ")}` : ""}
        </dd>
        <dt>AI suggested</dt>
        <dd>{r.ai_category} / {r.ai_urgency}{r.corrected ? ` (changed by ${r.corrected_by})` : ""}</dd>
      </dl>
      {r.duplicate_of && (
        <p className="banner warn">Looks like a repeat of request {r.duplicate_of.slice(0, 8)}. It was kept, not deleted. Check before sending a second team.</p>
      )}
      <div className="edit">
        <label>Category
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label>Urgency
          <select value={urgency} onChange={(e) => setUrgency(e.target.value)}>
            {URGENCIES.map((u) => <option key={u}>{u}</option>)}
          </select>
        </label>
        <label>Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {["PENDING", ...STATUSES].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
          </select>
        </label>
        <label>Assigned team
          <input value={team} onChange={(e) => setTeam(e.target.value)} placeholder="e.g. Boat team 2" />
        </label>
        <button className="primary" onClick={save}>Save changes</button>
        {msg && <span className={msg === "Saved" ? "ok" : "error"}>{msg}</span>}
      </div>
    </section>
  );
}
