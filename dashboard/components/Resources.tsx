"use client";

import { useCallback, useEffect, useState } from "react";
import { api, Resource } from "@/lib/api";

export default function Resources() {
  const [items, setItems] = useState<Resource[]>([]);
  const [name, setName] = useState("");
  const [kind, setKind] = useState("boat");
  const [quantity, setQuantity] = useState(1);
  const [location, setLocation] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setItems(await api<Resource[]>("/api/resources"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api("/api/resources", {
        method: "POST",
        body: JSON.stringify({ name, kind, quantity, location_text: location }),
      });
      setName("");
      setLocation("");
      setQuantity(1);
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(id: number) {
    try {
      await api(`/api/resources/${id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="panel resources">
      <h2>Resources</h2>
      <form className="row-form" onSubmit={add}>
        <input placeholder="Name (e.g. Rescue boat 1)" value={name} onChange={(e) => setName(e.target.value)} required />
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {["boat", "ambulance", "food", "water", "medicine", "shelter", "volunteer team", "other"].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <input type="number" min={0} value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} aria-label="Quantity" />
        <input placeholder="Where it is" value={location} onChange={(e) => setLocation(e.target.value)} />
        <button className="primary">Add resource</button>
      </form>
      {error && <p className="error">{error}</p>}
      {items.length === 0 ? (
        <p className="muted">No resources recorded yet. Add boats, teams or supplies above.</p>
      ) : (
        <table>
          <thead>
            <tr><th>Name</th><th>Type</th><th>Qty</th><th>Location</th><th></th></tr>
          </thead>
          <tbody>
            {items.map((r) => (
              <tr key={r.id}>
                <td>{r.name}</td><td>{r.kind}</td><td>{r.quantity}</td><td>{r.location_text || "-"}</td>
                <td><button onClick={() => remove(r.id)}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
