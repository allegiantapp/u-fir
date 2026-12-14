import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";
import { Icon } from "./Icon";
import { useAiReady } from "./AiReading";

export type GuidanceItem = { text: string; why: string; tag?: string };
export type Guidance = {
  summary: string;
  questions: GuidanceItem[];
  actions: GuidanceItem[];
  answered_by: string;
  model: string | null;
  note?: string | null;
  /** On a case: the to-do list kept with it, if the officer made one. */
  todo?: Todo | null;
};

/** What the server needs to gather the facts again for the AI model. The facts themselves are never sent
 *  from the browser: the server reads them from the record. */
export type GuidanceAsk =
  | { kind: "case"; case_id: number }
  | { kind: "reading"; text: string }
  | { kind: "brief"; scan_ids: string[] };

export type TodoItem = {
  id: number; kind: "question" | "action"; text: string; why: string;
  done: boolean; done_by?: string | null; done_at?: string | null;
  added_by?: string | null; edited_by?: string | null; edited_at?: string | null;
};
export type Todo = { made_by?: string | null; made_at?: string | null; made_from: string; items: TodoItem[] };

/** Where a to-do list lives. On a case it is kept with the case, ticks and all, and every change is in the
 *  audit trail. On a paper not yet saved as a case nothing goes into the records, so the list stays in this
 *  browser, under a key made from the paper. */
export type TodoPlace =
  | { kind: "case"; caseId: number; list: Todo | null | undefined }
  | { kind: "browser"; key: string };

const when = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "";

/** A short, stable name for a long key (the FIR text, a list of papers). */
function shortHash(s: string): string {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}

function readLocal(key: string | null): Todo | null {
  if (!key) return null;
  try { return JSON.parse(localStorage.getItem(key) || "null"); } catch { return null; }
}

function useTodo(place: TodoPlace | undefined) {
  const qc = useQueryClient();
  const storageKey = place?.kind === "browser" ? `ufir-todo:${shortHash(place.key)}` : null;
  const [local, setLocal] = useState<Todo | null>(() => readLocal(storageKey));
  useEffect(() => setLocal(readLocal(storageKey)), [storageKey]);

  const caseKey = place?.kind === "case" ? ["case", String(place.caseId), "guidance"] : null;
  // The server answers with the list as it now stands; it is put straight into the case's panel data, so a
  // tick shows at once without the whole panel being worked out again.
  const putCase = (todo: Todo | null) => caseKey && qc.setQueryData<Guidance>(caseKey, (old) => old && { ...old, todo });
  const putLocal = (todo: Todo | null) => {
    if (!storageKey) return;
    if (todo) localStorage.setItem(storageKey, JSON.stringify(todo)); else localStorage.removeItem(storageKey);
    setLocal(todo);
  };

  const make = useMutation({
    mutationFn: async (t: Todo) => place?.kind === "case"
      ? api.post<Todo>(`/cases/${place.caseId}/todo`, { items: t.items.map(({ kind, text, why }) => ({ kind, text, why })), made_from: t.made_from })
      : t,
    onSuccess: (t) => (place?.kind === "case" ? putCase(t) : putLocal(t)),
  });
  const tick = useMutation({
    mutationFn: async ({ id, done }: { id: number; done: boolean }) => {
      if (place?.kind === "case") return api.patch<Todo>(`/cases/${place.caseId}/todo/${id}`, { done });
      const cur = readLocal(storageKey);
      if (!cur) throw new Error("The list was not found in this browser");
      return { ...cur, items: cur.items.map((x) => (x.id === id ? { ...x, done, done_at: done ? new Date().toISOString() : null } : x)) };
    },
    onSuccess: (t) => (place?.kind === "case" ? putCase(t) : putLocal(t)),
  });
  /** Change the list kept in this browser; on a case the server does it. */
  const changeLocal = (fn: (t: Todo) => Todo) => {
    const cur = readLocal(storageKey);
    if (!cur) throw new Error("The list was not found in this browser");
    return fn(cur);
  };
  const add = useMutation({
    mutationFn: async (x: { kind: "question" | "action"; text: string; why: string }) => place?.kind === "case"
      ? api.post<Todo>(`/cases/${place.caseId}/todo/items`, x)
      : changeLocal((t) => ({ ...t, items: [...t.items, { id: Math.max(0, ...t.items.map((i) => i.id)) + 1, ...x, done: false, added_by: "you" }] })),
    onSuccess: (t) => (place?.kind === "case" ? putCase(t) : putLocal(t)),
  });
  const edit = useMutation({
    mutationFn: async ({ id, text, why }: { id: number; text: string; why: string }) => place?.kind === "case"
      ? api.put<Todo>(`/cases/${place.caseId}/todo/${id}`, { text, why })
      : changeLocal((t) => ({ ...t, items: t.items.map((i) => (i.id === id ? { ...i, text, why, edited_at: new Date().toISOString() } : i)) })),
    onSuccess: (t) => (place?.kind === "case" ? putCase(t) : putLocal(t)),
  });
  const remove = useMutation({
    mutationFn: async (id: number) => place?.kind === "case"
      ? api.del<Todo>(`/cases/${place.caseId}/todo/${id}`)
      : changeLocal((t) => ({ ...t, items: t.items.filter((i) => i.id !== id) })),
    onSuccess: (t) => (place?.kind === "case" ? putCase(t) : putLocal(t)),
  });
  const drop = useMutation({
    mutationFn: async () => { if (place?.kind === "case") await api.del(`/cases/${place.caseId}/todo`); },
    onSuccess: () => (place?.kind === "case" ? putCase(null) : putLocal(null)),
  });

  const list = place?.kind === "case" ? place.list ?? null : local;
  return { list, make, tick, add, edit, remove, drop, onCase: place?.kind === "case" };
}

function Items({ items, empty }: { items: GuidanceItem[]; empty: string }) {
  if (!items.length) return <div className="small muted">{empty}</div>;
  return (
    <ol className="guide-list">
      {items.map((it, i) => (
        <li key={i}>
          <div className="guide-text">{it.text}</div>
          <div className="guide-why"><b>Why:</b> {it.why}</div>
        </li>
      ))}
    </ol>
  );
}

type TodoOps = ReturnType<typeof useTodo>;

/** One item: tick it, or change its words, or take it off the list. */
function TodoRow({ it, canEdit, ops }: { it: TodoItem; canEdit: boolean; ops: TodoOps }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(it.text);
  const [why, setWhy] = useState(it.why);
  const busy = ops.tick.isPending || ops.edit.isPending || ops.remove.isPending;
  if (editing) {
    return (
      <li className="todo-edit">
        <input className="input" value={text} maxLength={600} onChange={(e) => setText(e.target.value)} aria-label="What to ask or do" autoFocus />
        <textarea className="input" rows={2} value={why} maxLength={600} onChange={(e) => setWhy(e.target.value)} aria-label="Why"
          placeholder="Why (optional): the reason, from the record" />
        <div className="row" style={{ gap: 6 }}>
          <button className="btn sm primary" disabled={!text.trim() || busy}
            onClick={() => ops.edit.mutate({ id: it.id, text: text.trim(), why: why.trim() }, { onSuccess: () => setEditing(false) })}>
            {ops.edit.isPending ? "Saving…" : "Save"}
          </button>
          <button className="btn sm" onClick={() => { setText(it.text); setWhy(it.why); setEditing(false); }}>Cancel</button>
        </div>
      </li>
    );
  }
  return (
    <li className={it.done ? "done" : ""}>
      <label>
        <input type="checkbox" checked={it.done} disabled={!canEdit || busy} onChange={(e) => ops.tick.mutate({ id: it.id, done: e.target.checked })} />
        <span>
          <span className="guide-text">{it.text}</span>
          {it.why && <span className="guide-why"><b>Why:</b> {it.why}</span>}
          <span className="todo-meta">
            {[it.done && `Done${it.done_by ? ` by ${it.done_by}` : ""}${it.done_at ? ` · ${when(it.done_at)}` : ""}`,
              it.added_by && `Added by ${it.added_by}`,
              (it.edited_by || it.edited_at) && `Edited${it.edited_by ? ` by ${it.edited_by}` : ""}`].filter(Boolean).join(" · ")}
          </span>
        </span>
      </label>
      {canEdit && (
        <span className="todo-tools">
          <button type="button" className="linkish" disabled={busy} onClick={() => { setText(it.text); setWhy(it.why); setEditing(true); }}>Edit</button>
          <button type="button" className="linkish" disabled={busy}
            onClick={() => { if (confirm(`Remove from the list?\n\n${it.text}`)) ops.remove.mutate(it.id); }}>Remove</button>
        </span>
      )}
    </li>
  );
}

/** The officer's own item, at the foot of a column. */
function AddItem({ kind, ops }: { kind: "question" | "action"; ops: TodoOps }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [why, setWhy] = useState("");
  const label = kind === "question" ? "Add a question" : "Add a task";
  if (!open) return <button type="button" className="linkish todo-add" onClick={() => setOpen(true)}>+ {label}</button>;
  return (
    <div className="todo-edit" style={{ marginTop: 10 }}>
      <input className="input" value={text} maxLength={600} autoFocus onChange={(e) => setText(e.target.value)}
        placeholder={kind === "question" ? "The question to put" : "What is to be done"} aria-label={label} />
      <textarea className="input" rows={2} value={why} maxLength={600} onChange={(e) => setWhy(e.target.value)}
        placeholder="Why (optional): the reason, so the next officer knows it too" aria-label="Why" />
      <div className="row" style={{ gap: 6 }}>
        <button className="btn sm primary" disabled={!text.trim() || ops.add.isPending}
          onClick={() => ops.add.mutate({ kind, text: text.trim(), why: why.trim() }, { onSuccess: () => { setText(""); setWhy(""); setOpen(false); } })}>
          {ops.add.isPending ? "Adding…" : label}
        </button>
        <button className="btn sm" onClick={() => { setText(""); setWhy(""); setOpen(false); }}>Cancel</button>
      </div>
    </div>
  );
}

function TodoItems({ items, kind, canEdit, ops }: { items: TodoItem[]; kind: "question" | "action"; canEdit: boolean; ops: TodoOps }) {
  return (
    <>
      {items.length ? (
        <ul className="todo-list">{items.map((it) => <TodoRow key={it.id} it={it} canEdit={canEdit} ops={ops} />)}</ul>
      ) : <div className="small muted">Nothing on the list here.</div>}
      {canEdit && <AddItem kind={kind} ops={ops} />}
    </>
  );
}

/**
 * The summary, the questions worth putting and what to do next, each with its reason.
 *
 * The fixed rules' version arrives with the screen's own answer and shows at once. When `auto` is set and
 * the AI model is on, the model's version is asked for straight away and replaces it when it lands; if the
 * model fails for any reason, the rules' version stays, with a short note. Without `auto`, a button asks.
 *
 * With `todo`, the officer can turn the questions and next steps into a to-do list and tick them off. The
 * list is a snapshot of what is shown when it is made, so nothing on it moves when a newer answer arrives.
 */
export function GuidancePanel({ rules, ask, auto = true, showSummary = true, title = "Summary and next steps", todo: place }: {
  rules: Guidance | null | undefined;
  ask: GuidanceAsk | null;
  auto?: boolean;
  showSummary?: boolean;
  title?: string;
  todo?: TodoPlace;
}) {
  const ai = useAiReady();
  const { can } = useAuth();
  const todo = useTodo(place);
  const hasList = !!todo.list;
  const gen = useMutation({ mutationFn: (body: GuidanceAsk) => api.post<Guidance>("/guidance/ai", body) });
  const askKey = ask ? JSON.stringify(ask) : null;
  const fired = useRef<string | null>(null);

  // A new paper or case starts afresh: the model's answer for the last one must not linger. Once the
  // officer has a to-do list, the model is not asked again: the list is what they work from.
  useEffect(() => {
    if (askKey !== fired.current) gen.reset();
    if (auto && ai.ready && ask && rules && !hasList && askKey !== fired.current) {
      fired.current = askKey;
      gen.mutate(ask);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [askKey, auto, ai.ready, !!rules, hasList]);

  if (!rules) return null;
  const better = gen.data && gen.data.model ? gen.data : null;
  const shown = better ?? rules;
  const failedNote = gen.data && !gen.data.model ? gen.data.note : gen.error ? String((gen.error as Error).message || gen.error) : null;
  const canTick = can("edit_drafts");
  const todoError = todo.make.error || todo.tick.error || todo.add.error || todo.edit.error || todo.remove.error || todo.drop.error;

  const makeList = () => todo.make.mutate({
    made_from: shown.answered_by + (better?.model ? ` (${better.model})` : ""),
    items: [
      ...shown.questions.map((q, i) => ({ id: i + 1, kind: "question" as const, text: q.text, why: q.why, done: false })),
      ...shown.actions.map((a, i) => ({ id: shown.questions.length + i + 1, kind: "action" as const, text: a.text, why: a.why, done: false })),
    ],
  });
  const list = todo.list;
  const doneCount = list ? list.items.filter((x) => x.done).length : 0;

  return (
    <section className="card guide">
      <div className="card-head">
        <h2><Icon name={list ? "check" : "sparkle"} size={18} />{list ? (title === "Summary and next steps" ? "Summary and to-do list" : "To-do list") : title}</h2>
        <div className="row" style={{ gap: 6 }}>
          {!list && !auto && ask && ai.ready && !better && (
            <button className="btn sm" disabled={gen.isPending} onClick={() => { fired.current = askKey; gen.mutate(ask); }}>
              {gen.isPending ? "Working…" : "Sharpen with the AI model"}
            </button>
          )}
          {!list && place && canTick && (shown.questions.length + shown.actions.length > 0) && (
            <button className="btn sm primary" disabled={todo.make.isPending || gen.isPending}
              title={gen.isPending ? "Wait for the AI model's version, so the list is made from it" : "Turn these into a checklist to tick off"}
              onClick={makeList}>
              <Icon name="check" />{todo.make.isPending ? "Making…" : "Make it a to-do list"}
            </button>
          )}
          {list && canTick && (
            <button className="btn sm" disabled={todo.drop.isPending}
              onClick={() => { if (confirm(`Remove this to-do list? ${doneCount ? `The ${doneCount} tick${doneCount > 1 ? "s" : ""} on it will be lost.` : ""}`)) todo.drop.mutate(); }}>
              Back to suggestions
            </button>
          )}
        </div>
      </div>

      {showSummary && shown.summary && <p className="guide-summary">{shown.summary}</p>}

      {list ? (
        <>
          <div className="spread small" style={{ marginBottom: 6 }}>
            <b>{doneCount} of {list.items.length} done</b>
            {doneCount === list.items.length && <span className="stamp green">All done</span>}
          </div>
          <div className="progress" style={{ marginBottom: 14 }}>
            <div style={{ width: `${list.items.length ? (doneCount / list.items.length) * 100 : 0}%` }} />
          </div>
          <div className="guide-cols">
            <div>
              <h3>Questions to put</h3>
              <TodoItems items={list.items.filter((x) => x.kind === "question")} kind="question" canEdit={canTick} ops={todo} />
            </div>
            <div>
              <h3>What to do next</h3>
              <TodoItems items={list.items.filter((x) => x.kind === "action")} kind="action" canEdit={canTick} ops={todo} />
            </div>
          </div>
          <div className="small muted" style={{ marginTop: 10 }}>
            {todo.onCase
              ? <>To-do list made{list.made_by ? ` by ${list.made_by}` : ""}{list.made_at ? ` on ${when(list.made_at)}` : ""} from: {list.made_from}.
                  Anyone who works the case can tick, edit, add or remove items; it is kept with the case, and every change is recorded in the audit trail with who made it.</>
              : <>To-do list made from: {list.made_from}. Kept in this browser only: as with the rest of this screen, nothing here
                  is saved to the records.</>}
          </div>
        </>
      ) : (
        <>
          <div className="guide-cols">
            <div>
              <h3>Questions to put</h3>
              <Items items={shown.questions} empty="Nothing obvious to ask from what is recorded." />
            </div>
            <div>
              <h3>What to do next</h3>
              <Items items={shown.actions} empty="Nothing pending from what is recorded." />
            </div>
          </div>
          <div className="small muted" style={{ marginTop: 10 }}>
            {gen.isPending ? (
              <>The AI model is sharpening these; the fixed rules' version is shown meanwhile.</>
            ) : (
              <>{shown.answered_by}{better?.model ? ` (${better.model})` : ""}.</>
            )}{" "}
            Suggestions to consider, not orders: each carries its reason so it can be checked against the record.
            {failedNote && !gen.isPending && <> {failedNote}</>}
          </div>
        </>
      )}
      {todoError && <div className="note" style={{ marginTop: 10 }}>{String((todoError as Error).message || todoError)}</div>}
    </section>
  );
}
