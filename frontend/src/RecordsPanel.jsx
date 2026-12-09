import { useEffect, useState } from "react";
import { createRecord, deleteRecord, exportUrl, listRecords, updateRecord } from "./api.js";

const EMPTY = { location: "", start_date: "", end_date: "", note: "" };

export default function RecordsPanel() {
  const [records, setRecords] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState(null); // {id, start_date, end_date, note}
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      setRecords(await listRecords());
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const onCreate = (e) => {
    e.preventDefault();
    run(async () => {
      await createRecord({ ...form, note: form.note || null });
      setForm(EMPTY);
    });
  };

  const onSave = () =>
    run(async () => {
      const { id, ...body } = editing;
      await updateRecord(id, { ...body, note: body.note || null });
      setEditing(null);
    });

  const onDelete = (id) => {
    if (window.confirm("Delete this record?")) run(() => deleteRecord(id));
  };

  return (
    <main>
      <section className="card">
        <h2>Save a temperature record</h2>
        <p className="hint">
          Pick a place and a date range. Temperatures are looked up and stored. Past ranges and
          ranges from the last 92 days to the next 16 days are supported.
        </p>
        <form className="grid-form" onSubmit={onCreate}>
          <label>Location
            <input required value={form.location} placeholder="e.g. Tokyo or 90001"
              onChange={(e) => setForm({ ...form, location: e.target.value })} />
          </label>
          <label>Start date
            <input required type="date" value={form.start_date}
              onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
          </label>
          <label>End date
            <input required type="date" value={form.end_date}
              onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
          </label>
          <label>Note (optional)
            <input value={form.note} maxLength={500}
              onChange={(e) => setForm({ ...form, note: e.target.value })} />
          </label>
          <button type="submit" disabled={busy}>Save record</button>
        </form>
      </section>

      {error && <p className="error" role="alert">{error}</p>}

      <section>
        <div className="row">
          <h2>Records ({records.length})</h2>
          <div className="exports">
            Export:{" "}
            {["json", "csv", "markdown"].map((f) => (
              <a key={f} href={exportUrl(f)} download>{f.toUpperCase()}</a>
            ))}
          </div>
        </div>

        {records.length === 0 && <p className="status">No records yet.</p>}

        <div className="table-wrap">
          {records.length > 0 && (
            <table>
              <thead>
                <tr><th>Location</th><th>Dates</th><th>Avg</th><th>Min / Max</th><th>Note</th><th /></tr>
              </thead>
              <tbody>
                {records.map((r) =>
                  editing?.id === r.id ? (
                    <tr key={r.id}>
                      <td>{r.location}</td>
                      <td>
                        <input type="date" value={editing.start_date}
                          onChange={(e) => setEditing({ ...editing, start_date: e.target.value })} />
                        <input type="date" value={editing.end_date}
                          onChange={(e) => setEditing({ ...editing, end_date: e.target.value })} />
                      </td>
                      <td colSpan={2}>Recalculated on save</td>
                      <td>
                        <input value={editing.note} maxLength={500}
                          onChange={(e) => setEditing({ ...editing, note: e.target.value })} />
                      </td>
                      <td className="actions">
                        <button onClick={onSave} disabled={busy}>Save</button>
                        <button className="secondary" onClick={() => setEditing(null)}>Cancel</button>
                      </td>
                    </tr>
                  ) : (
                    <tr key={r.id}>
                      <td>{r.location}</td>
                      <td>{r.start_date} → {r.end_date}</td>
                      <td>{r.avg_temp_c}°C</td>
                      <td>{r.min_temp_c}° / {r.max_temp_c}°</td>
                      <td>{r.note}</td>
                      <td className="actions">
                        <button className="secondary" onClick={() =>
                          setEditing({ id: r.id, start_date: r.start_date, end_date: r.end_date, note: r.note || "" })}>
                          Edit
                        </button>
                        <button className="danger" onClick={() => onDelete(r.id)}>Delete</button>
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </main>
  );
}
