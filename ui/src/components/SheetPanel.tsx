import { useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  type ModelTriple,
  type ModelView,
  type ObjectConstraint,
  type Sheet,
  type Suggestion,
  type Term,
  type Violation,
} from "../api";
import { thingAt, useSelection, type Col } from "../selection";
import { Combobox } from "./Combobox";
import { LinkPicker, thingsIn } from "./LinkPicker";
import { LiteralEditor } from "./LiteralEditor";
import { PasteDialog } from "./PasteDialog";
import { RowEditor } from "./RowEditor";
import { TermView } from "./TermView";

const LR_CHANNEL = "<https://loopingrules.org/ns#channel>";
const LR_NS = "<https://loopingrules.org/ns#";
const LR_FOCUS = { type: `${LR_NS}Focus>`, focus: `${LR_NS}focus>`, status: `${LR_NS}status>`, pending: `${LR_NS}Pending>`, text: `${LR_NS}text>` };
const RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";

type Props = {
  sheet: Sheet | null;
  onError: (e: unknown) => void;
  /** app mode (D25): the model turned direct edits off */
  appMode?: boolean;
  /** the user unlocked editing for this session, despite app mode */
  unlocked?: boolean;
  onUnlock?: (unlocked: boolean) => void;
  /** a filter requested from elsewhere ("show in sheet" in the graph); n changes on each request */
  filter?: { text: string; n: number };
  /** the thing selected in the sheet (not in the model view) */
  onSelect?: (thing: Term | null) => void;
  /** a request for a new triple; handled once, then onAddHandled */
  addRequest?: boolean;
  onAddHandled?: () => void;
};

export function SheetPanel({ sheet, onError, appMode = false, unlocked = false, onUnlock, filter, onSelect, addRequest = false, onAddHandled }: Props) {
  const locked = appMode && !unlocked;
  // The filter (Ctrl+F): free text, and one box each for subject, predicate and object.
  const [find, setFind] = useState({ text: filter?.text ?? "", s: "", p: "", o: "" });
  const [findOpen, setFindOpen] = useState(!!filter?.text);
  const textRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (filter?.n) {
      setFind({ text: filter.text, s: "", p: "", o: "" });
      setFindOpen(true);
    }
  }, [filter?.n]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== "f" || e.shiftKey || e.altKey) return;
      if ((e.target as HTMLElement | null)?.closest?.(".modal")) return;
      e.preventDefault();
      setFindOpen(true);
      window.setTimeout(() => {
        textRef.current?.focus();
        textRef.current?.select();
      }, 0);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  const finding = Object.values(find).some((v) => v.trim());
  const closeFind = () => {
    setFind({ text: "", s: "", p: "", o: "" });
    setFindOpen(false);
    selection.focus();
  };
  const [picking, setPicking] = useState(false);
  // Messages (D25) are shown in the Messages panel, so the sheet hides them unless asked.
  const [showMessages, setShowMessages] = useState(false);
  const [showKnowledge, setShowKnowledge] = useState(true);
  // D58: the ring of recent changes is engine-level detail, kept out of the way unless asked.
  const [showMemory, setShowMemory] = useState(false);
  const [draft, setDraft] = useState({ s: "", p: "", o: "" });
  // D39: the model's own triples, edited where the data is
  const [modelMode, setModelMode] = useState(false);
  const [model, setModel] = useState<ModelView | null>(null);
  const [editing, setEditing] = useState<ModelTriple | null>(null);
  const [pasting, setPasting] = useState(false);
  // the sheet row being edited in place, and the column it was opened from
  const [row, setRow] = useState<{ key: string; focus: "s" | "p" | "o" } | null>(null);
  const [pasteInitial, setPasteInitial] = useState<string | undefined>(undefined);
  // runtime NL input: the sentence, and what it was about (for the paste's record)
  const [nlText, setNlText] = useState("");
  const [nlMeta, setNlMeta] = useState<{ text: string; focus: string | null } | undefined>(undefined);
  useEffect(() => {
    if (modelMode) api.model().then(setModel, onError);
  }, [modelMode, sheet?.version]);

  // Bring the rows changed by the last tick into view (not just after a jump to a subject).
  const jumpedAt = useRef(0);
  useEffect(() => {
    if (Date.now() - jumpedAt.current < 2000) return;
    // a pending focus request is about to move the selection: don't scroll elsewhere first
    if (sheet?.triples.some((t) => t.p.n3 === LR_FOCUS.status && t.o.n3 === LR_FOCUS.pending)) return;
    document.querySelector(".grid-wrap tr.changed")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [sheet?.version]);

  // D41: with validation off, violations are known only after "check now" (for that version)
  const [checkResult, setCheckResult] = useState<{ version: number; violations: Violation[] } | null>(null);
  const violations: Violation[] | null = !sheet
    ? null
    : sheet.validation || sheet.checked
      ? sheet.violations
      : checkResult?.version === sheet.version
        ? checkResult.violations
        : null;
  const violationsBySubject = useMemo(() => {
    const m = new Map<string, string[]>();
    for (const v of violations ?? []) {
      if (!v.focus) continue;
      m.set(v.focus, [...(m.get(v.focus) ?? []), v.message || `${v.path}: ${v.component}`]);
    }
    return m;
  }, [violations]);

  const messageSubjects = useMemo(
    () => new Set((sheet?.triples ?? []).filter((t) => t.p.n3 === LR_CHANNEL).map((t) => t.s.n3)),
    [sheet],
  );

  const knowledgeCount = useMemo(() => (sheet?.triples ?? []).filter((t) => t.source).length, [sheet]);
  const memoryCount = useMemo(() => (sheet?.triples ?? []).filter((t) => t.memory).length, [sheet]);

  // A triple matches when every filled box matches its part (by readable name or by IRI) and
  // the free text matches any part. A subject with a matching triple is shown whole: all its
  // predicates and objects, the matching rows marked.
  const { rows, hits }: { rows: ModelTriple[]; hits: Set<string> } = useMemo(() => {
    let all: ModelTriple[] = modelMode ? (model?.triples ?? []) : (sheet?.triples ?? []);
    if (!modelMode && !showMessages) all = all.filter((t) => !messageSubjects.has(t.s.n3));
    if (!modelMode && !showKnowledge) all = all.filter((t) => !t.source);
    if (!modelMode && !showMemory) all = all.filter((t) => !t.memory);
    const has = (term: Term, q: string) =>
      !q || `${term.short} ${term.value ?? ""} ${term.n3}`.toLowerCase().includes(q);
    const q = { text: find.text.trim().toLowerCase(), s: find.s.trim().toLowerCase(), p: find.p.trim().toLowerCase(), o: find.o.trim().toLowerCase() };
    if (!q.text && !q.s && !q.p && !q.o) return { rows: all, hits: new Set<string>() };
    const hit = (t: ModelTriple) =>
      has(t.s, q.s) && has(t.p, q.p) && has(t.o, q.o) && (!q.text || has(t.s, q.text) || has(t.p, q.text) || has(t.o, q.text));
    const hits = new Set(all.filter(hit).map((t) => t.key));
    const subjects = new Set(all.filter((t) => hits.has(t.key)).map((t) => t.s.n3));
    return { rows: all.filter((t) => subjects.has(t.s.n3)), hits };
  }, [sheet, model, modelMode, find, showMessages, showKnowledge, showMemory, messageSubjects]);
  const subjectsShown = useMemo(() => new Set(rows.map((t) => t.s.n3)).size, [rows]);

  const things = useMemo(() => thingsIn(sheet?.triples ?? []), [sheet]);
  // --- SHACL-driven editing (D15) -------------------------------------
  const pRef = useRef<HTMLInputElement>(null);
  const oRef = useRef<HTMLInputElement>(null);
  const [missing, setMissing] = useState<Suggestion[]>([]);
  const [objInfo, setObjInfo] = useState<{ constraint: ObjectConstraint; hint: string | null } | null>(null);

  useEffect(() => {
    if (!draft.s.trim()) return setMissing([]);
    const t = window.setTimeout(() => {
      api.suggest("p", draft.s, "", "", modelMode).then((r) => setMissing(r.missing), () => setMissing([]));
    }, 150);
    return () => window.clearTimeout(t);
  }, [draft.s, sheet?.version, modelMode]);

  useEffect(() => {
    if (!draft.p.trim()) return setObjInfo(null);
    const t = window.setTimeout(() => {
      api.suggest("o", draft.s, draft.p, "", modelMode).then((r) => setObjInfo(r), () => setObjInfo(null));
    }, 150);
    return () => window.clearTimeout(t);
  }, [draft.s, draft.p, sheet?.version, modelMode]);

  /** the object column takes a resource, as far as the shape tells (a literal's datatype, or an enum, rules it out) */
  const linkish =
    !modelMode && objInfoKind(objInfo?.constraint) && !/^["+\-\d]/.test(draft.o.trim()) && !["true", "false"].includes(draft.o.trim());
  const objectProblem = checkObject(draft.o, objInfo?.constraint);

  const add = async () => {
    // A new definition can't be built one triple at a time (its type alone doesn't load):
    // start from a template of that type, in the paste dialog (D40).
    if (modelMode && ["a", "rdf:type"].includes(draft.p.trim()) && !model?.triples.some((t) => t.s.short === draft.s.trim())) {
      const tpl = definitionTemplate(draft.s.trim(), draft.o.trim());
      if (tpl) {
        setPasteInitial(tpl);
        setPasting(true);
        return;
      }
    }
    try {
      let subject = draft.s;
      if (modelMode) await api.modelEdit([draft], [], appMode);
      // "[]" gets a name: keep it in the row, so more properties go to the same thing
      else subject = (await api.addTriple(draft.s, draft.p, draft.o, appMode)).subject;
      setDraft({ s: subject, p: "", o: "" });
      pRef.current?.focus();
    } catch (e) {
      onError(e);
    }
  };

  const canEdit = (t: ModelTriple) => !modelMode && !locked && !t.source && !t.derived && !t.memory;
  const canDelete = (t: ModelTriple) => !locked && !t.source && !t.derived && !t.memory && !t.pack;
  const edit = (t: ModelTriple, focus: Col) => {
    if (modelMode) {
      if (!t.pack && !locked && t.o.kind === "literal") setEditing(t);
    } else if (canEdit(t)) {
      setRow({ key: t.key, focus });
    }
  };
  const remove = (t: ModelTriple) => {
    if (!canDelete(t)) return;
    (modelMode ? api.modelEdit([], [{ s: t.s.n3, p: t.p.n3, o: t.o.n3 }], appMode) : api.deleteTriple(t, appMode)).catch(onError);
  };
  const selection = useSelection({ rows, onEdit: edit, onDelete: remove });

  const selected = !modelMode && selection.row ? thingAt(selection.row, selection.col) : null;
  useEffect(() => {
    onSelect?.(selected);
  }, [selected?.n3, modelMode]);
  useEffect(() => () => onSelect?.(null), []);


  // A request to move to a subject (lr:Focus, like a tool call: lr:status lr:Pending). The sheet
  // selects the subject as if the user had moved there, reports it to the engine (the UI is a tool for these requests), and shows
  // the reason. While the user is typing the jump waits for them to finish; with several
  // requests the last one wins. A filter that hides the subject is cleared.
  const [reason, setReason] = useState<{ thing: string; text: string } | null>(null);
  const handled = useRef(new Set<string>());
  const [idle, setIdle] = useState(0);
  useEffect(() => {
    const after = () => window.setTimeout(() => setIdle((n) => n + 1), 0);
    window.addEventListener("focusout", after);
    return () => window.removeEventListener("focusout", after);
  }, []);
  const typing = () => {
    const el = document.activeElement as HTMLInputElement | null;
    const field = !!el && /^(input|textarea|select)$/i.test(el.tagName) && !["checkbox", "range"].includes(el.type);
    return field || row !== null || pasting || picking || !!editing || !!document.querySelector(".modal-backdrop");
  };
  useEffect(() => {
    if (modelMode || !sheet) return;
    const asked = sheet.triples.filter((t) => t.p.n3 === LR_FOCUS.status && t.o.n3 === LR_FOCUS.pending && !handled.current.has(t.s.n3) &&
      sheet.triples.some((u) => u.s.n3 === t.s.n3 && u.p.n3 === RDF_TYPE && u.o.n3 === LR_FOCUS.type));
    if (asked.length === 0 || typing()) return;
    const last = asked[asked.length - 1];
    const where = sheet.triples.find((u) => u.s.n3 === last.s.n3 && u.p.n3 === LR_FOCUS.focus);
    if (where && finding && !rows.some((t) => t.s.n3 === where.o.n3)) {
      setFind({ text: "", s: "", p: "", o: "" }); // hidden by the filter: show it, and come back
      return;
    }
    for (const t of asked) {
      handled.current.add(t.s.n3);
      api.focusDone(t.s.n3).catch(onError);
    }
    const i = where ? rows.findIndex((t) => t.s.n3 === where.o.n3) : -1;
    if (where && i >= 0) {
      jumpedAt.current = Date.now();
      selection.select(i, "s");
      // centre it once the add row's hints have settled (they shrink the grid a moment later)
      window.setTimeout(() => selection.wrap.current?.querySelector("td.sel")?.scrollIntoView({ block: "center" }), 350);
      const text = sheet.triples.find((u) => u.s.n3 === last.s.n3 && u.p.n3 === LR_FOCUS.text)?.o.value;
      setReason(text ? { thing: where.o.n3, text } : null);
    }
  }, [sheet?.version, idle, rows, row, pasting, picking, editing, modelMode, finding]);
  useEffect(() => {
    if (reason && selected?.n3 !== reason.thing) setReason(null);
  }, [selected?.n3]);

  // The add row follows the selection: its subject is the selected row's, unless a triple
  // is half typed there. Clearing the selection takes back what was filled in.
  const filled = useRef("");
  const about = selection.row?.s.short ?? "";
  useEffect(() => {
    const was = filled.current;
    filled.current = about;
    setDraft((d) => (d.p || d.o || (!about && d.s !== was) ? d : { ...d, s: about }));
  }, [about]);

  // "n": a new triple, about the selected row's subject if there is one
  useEffect(() => {
    if (!addRequest) return;
    if (selection.row) {
      setDraft({ s: selection.row.s.short, p: "", o: "" });
      pRef.current?.focus();
    } else {
      document.querySelector<HTMLInputElement>(".add-row input")?.focus();
    }
    onAddHandled?.();
  }, [addRequest]);

  // Runtime NL input (`loopingrules/nl.py`): turn a sentence about the selected thing into a
  // draft, then show it in the paste dialog so it is one undoable, shape-checked edit.
  const askInWords = async () => {
    const text = nlText.trim();
    if (!text || !selected) return;
    try {
      const draft = await api.nl(text, selected.n3);
      if (!draft.turtle) {
        onError(new Error("nothing in that sentence matched the model — try naming a capability, a hosting or a budget"));
        return;
      }
      setNlMeta({ text, focus: selected.n3 });
      setPasteInitial(draft.turtle);
      setPasting(true);
      setNlText("");
    } catch (e) {
      onError(e);
    }
  };

  let group = 0;
  let prevSubject = "";
  const changedCount = sheet?.triples.filter((t) => t.changed).length ?? 0;

  return (
    <section className="panel sheet">
      <header className="panel-head">
        <h2>
          <span className="glyph">▦</span> {modelMode ? "Model" : "Sheet"}
        </h2>
        <label
          className="show-messages model-toggle"
          title="Show and edit the model's own triples: operations, action proposers, judges, shapes (D39)"
        >
          <input type="checkbox" checked={modelMode} onChange={(e) => setModelMode(e.target.checked)} />
          model
        </label>
        {modelMode ? (
          <div className="stats">
            <span className="stat">{model?.triples.length ?? 0} model triples</span>
            {model?.undo && (
              <button
                className="btn ghost small"
                title="Put the files back as they were before the last model edit"
                onClick={() => api.modelUndo().then(setModel, onError)}
              >
                ↶ {model.undo}
              </button>
            )}
          </div>
        ) : (
        <div className="stats">
          <span className="stat">{sheet?.triples.length ?? 0} triples</span>
          {changedCount > 0 && <span className="stat good">+{changedCount} last tick</span>}
          {sheet && sheet.dropped.length > 0 && (
            <span
              className="stat warn"
              title={[
                "Derived triples left out because they'd break a shape (D38):",
                ...sheet.dropped.map(
                  (d) => `${d.triple.s.short} ${d.triple.p.short} ${d.triple.o.short}: ${d.message} (${d.judge})`,
                ),
              ].join(String.fromCharCode(10))}
            >
              ƒ {sheet.dropped.length} dropped
            </span>
          )}
          {sheet && violations === null ? (
            <span className="stat warn" title="Validation is off: the shapes don't guard each step (D41)">
              validation off
            </span>
          ) : violations && violations.length > 0 ? (
            <span className="stat bad">⚠ {violations.length} violations</span>
          ) : (
            <span className="stat good">✓ valid</span>
          )}
          {sheet && !sheet.validation && (
            <button
              className="btn ghost small"
              title="Validate the sheet now against the shapes"
              onClick={() => api.checkNow().then(setCheckResult, onError)}
            >
              check now
            </button>
          )}
          {sheet && (
            <label
              className="show-messages"
              title="Whether the shapes guard each step (D41). Off: operations may break them; check on request."
            >
              <input
                type="checkbox"
                checked={sheet.validation}
                onChange={(e) => api.setValidation(e.target.checked).catch(onError)}
              />
              validate
            </label>
          )}
        </div>
        )}
        {!modelMode && knowledgeCount > 0 && (
          <label className="show-messages" title="Read-only facts from knowledge files and packs (D28)">
            <input type="checkbox" checked={showKnowledge} onChange={(e) => setShowKnowledge(e.target.checked)} />
            {knowledgeCount} known
          </label>
        )}
        {!modelMode && memoryCount > 0 && (
          <label className="show-messages" title="The ring of recent changes, a read-only projection of the journal (D58)">
            <input type="checkbox" checked={showMemory} onChange={(e) => setShowMemory(e.target.checked)} />
            {memoryCount} memory
          </label>
        )}
        {!modelMode && messageSubjects.size > 0 && (
          <label className="show-messages" title="Messages on lr:in / lr:out are shown in the Messages panel">
            <input type="checkbox" checked={showMessages} onChange={(e) => setShowMessages(e.target.checked)} />
            {messageSubjects.size} messages
          </label>
        )}
        <button
          className={`btn ghost small find-toggle ${finding ? "on" : ""}`}
          title="Filter by text, subject, predicate or object (Ctrl+F)"
          onClick={() => (findOpen && !finding ? setFindOpen(false) : (setFindOpen(true), window.setTimeout(() => textRef.current?.focus(), 0)))}
        >
          🔍 Filter{finding ? ` · ${subjectsShown} things` : ""}
        </button>
      </header>
      {findOpen && (
        <div
          className="find-bar"
          onKeyDown={(e) => {
            if (e.key === "Escape") closeFind();
          }}
        >
          <input ref={textRef} placeholder="any text…" value={find.text} onChange={(e) => setFind((f) => ({ ...f, text: e.target.value }))} />
          <input placeholder="subject" value={find.s} onChange={(e) => setFind((f) => ({ ...f, s: e.target.value }))} />
          <input placeholder="predicate" value={find.p} onChange={(e) => setFind((f) => ({ ...f, p: e.target.value }))} />
          <input placeholder="object" value={find.o} onChange={(e) => setFind((f) => ({ ...f, o: e.target.value }))} />
          <span className="dim">{finding ? `${hits.size} matching triples in ${subjectsShown} things` : "name or IRI · Esc closes"}</span>
          <button className="icon" title="Clear and close (Esc)" onClick={closeFind}>
            ×
          </button>
        </div>
      )}

      {reason && <div className="focus-note">↳ {reason.text}</div>}
      <div className="grid-wrap" ref={selection.wrap} tabIndex={0} onKeyDown={selection.onKeyDown}>
        <table className="grid">
          <thead>
            <tr>
              <th className="rownum">#</th>
              <th>subject</th>
              <th>predicate</th>
              <th>object</th>
              <th className="act" />
            </tr>
          </thead>
          <tbody>
            {rows.map((t, i) => {
              const first = t.s.short !== prevSubject;
              if (first) group++;
              prevSubject = t.s.short;
              const problems = violationsBySubject.get(t.s.short);
              const here = selection.row?.key === t.key;
              const cell = (c: Col) => ({
                onClick: () => selection.click(i, c),
                onDoubleClick: () => edit(t, c),
              });
              const mark = (c: Col) => (here && selection.col === c ? "sel" : "");
              if (canEdit(t) && row?.key === t.key) {
                const close = () => {
                  setRow(null);
                  selection.focus();
                };
                return <RowEditor key={t.key} triple={t} rownum={i + 1} force={appMode} things={things} focus={row.focus} onClose={close} onError={onError} />;
              }
              return (
                <tr
                  key={t.key}
                  className={[
                    group % 2 ? "odd" : "even",
                    first ? "first" : "",
                    t.changed ? "changed" : "",
                    problems ? "invalid" : "",
                    t.source ? "knowledge" : "",
                    t.derived ? "derived" : "",
                    t.memory ? "memory" : "",
                    here ? "selected" : "",
                    finding && hits.has(t.key) ? "hit" : "",
                  ].join(" ")}
                >
                  <td className="rownum">{i + 1}</td>
                  <td className={`subj ${mark("s")}`} title={problems?.join("\n")} {...cell("s")}>
                    {first && (
                      <>
                        <TermView term={t.s} />
                        {problems && <span className="warn">⚠</span>}
                      </>
                    )}
                  </td>
                  <td className={mark("p")} {...cell("p")}>
                    <TermView term={t.p} />
                  </td>
                  <td
                    className={`${modelMode && !t.pack && !locked && t.o.kind === "literal" ? "editable" : ""} ${mark("o")}`}
                    title={modelMode && !t.pack && t.o.kind === "literal" ? "double-click to edit, with a live preview" : undefined}
                    {...cell("o")}
                  >
                    {modelMode && t.o.kind === "literal" && (t.o.value ?? "").includes(String.fromCharCode(10)) ? (
                      <code className="sparql">{t.o.value}</code>
                    ) : (
                      <TermView term={t.o} />
                    )}
                    {t.changed && <span className="new-tag">new</span>}
                    {t.file && <span className="file-tag" title={`defined in ${t.file}: edits rewrite it there (D39)`}>◆ {t.file}</span>}
                    {t.pack && (
                      <span className="known-tag" title="from a pack: read-only (D39). Change the project instead.">
                        ⧉ {t.pack}
                      </span>
                    )}
                    {t.derived && (
                      <span className="derived-tag" title={`derived by ${t.derived}: it follows the state (D38)`}>
                        ƒ {t.derived}
                      </span>
                    )}
                    {t.source && (
                      <span className="known-tag" title="read-only knowledge: edit its file, or the pack, to change it">
                        ⧉ {t.source}
                      </span>
                    )}
                    {t.memory && (
                      <span className="derived-tag" title="the ring of recent changes: a projection of the journal (D58)">
                        ↺ {t.memory}
                      </span>
                    )}
                  </td>
                  <td className="act">
                    {canEdit(t) && (
                      <button className="icon" title="Edit triple (or double-click a cell)" onClick={() => edit(t, "o")}>
                        ✎
                      </button>
                    )}
                    {canDelete(t) && (
                      <button className="icon" title="Delete triple" onClick={() => remove(t)}>
                        ×
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {pasting && (
        <PasteDialog
          model={modelMode}
          initial={pasteInitial}
          force={appMode}
          nl={nlMeta}
          onClose={() => {
            setPasting(false);
            setPasteInitial(undefined);
            setNlMeta(undefined);
          }}
          onError={onError}
        />
      )}
      {picking && (
        <LinkPicker
          things={things}
          cls={objInfo?.constraint.class}
          onPick={(t) => {
            setDraft((d) => ({ ...d, o: t.short }));
            setPicking(false);
            window.setTimeout(() => oRef.current?.focus(), 0);
          }}
          onClose={() => {
            setPicking(false);
            oRef.current?.focus();
          }}
        />
      )}
      {editing && <LiteralEditor triple={editing} force={appMode} onClose={() => setEditing(null)} onError={onError} />}

      {appMode && (
        <div className={`app-mode ${locked ? "" : "unlocked"}`}>
          {locked ? (
            <span>
              <b>App mode:</b> this model takes input as messages. Send them in the Messages panel.
            </span>
          ) : (
            <span>
              <b>Editing unlocked:</b> direct edits bypass the model's commands.
            </span>
          )}
          <button
            className="btn ghost small"
            onClick={() => {
              if (locked && !window.confirm("Edit the sheet directly? This model expects input as messages; direct edits can leave it in a state its operations don't expect.")) return;
              onUnlock?.(locked);
            }}
          >
            {locked ? "Unlock editing" : "Lock again"}
          </button>
        </div>
      )}

      <div className="add-zone" hidden={locked}>
        {missing.length > 0 && (
          <div className="assist missing">
            <span className="label">
              <TermLike text={draft.s} /> still needs
            </span>
            {missing.map((m) => (
              <button
                key={m.value}
                className="need"
                title={m.hint}
                onClick={() => {
                  setDraft({ ...draft, p: m.value, o: "" });
                  oRef.current?.focus();
                }}
              >
                + {m.value}
              </button>
            ))}
          </div>
        )}
        {objInfo && describe(objInfo.constraint, objInfo.hint) && (
          <div className={`assist expect ${objInfo.constraint.full ? "warn" : ""}`}>
            <span className="label">{draft.p} expects</span> {describe(objInfo.constraint, objInfo.hint)}
          </div>
        )}
        {!modelMode && (
          <div className="nl-row" title="Say it in words (w): it becomes triples about the selected thing, shown for you to apply">
            <span className="nl-glyph" aria-hidden>💬</span>
            <input
              value={nlText}
              spellCheck={false}
              disabled={!selected}
              placeholder={selected
                ? `say it in words (w) about ${selected.short}…   e.g. must run on-prem, budget 3, we need auth and storage`
                : "select the thing you mean first, then say it in words (w)…"}
              onChange={(e) => setNlText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  askInWords();
                }
              }}
            />
            <button type="button" className="btn ghost" disabled={!selected || !nlText.trim()} onClick={askInWords}>
              Ask
            </button>
          </div>
        )}
        <form
          className="add-row"
          title="Press n to start a new triple; Esc leaves the row"
          onKeyDown={(e) => {
            // the first Esc closes a list of suggestions, the next leaves the row
            if (e.key === "Escape" && !e.currentTarget.querySelector(".combo-list")) (e.target as HTMLElement).blur();
          }}
          onSubmit={(e) => {
            e.preventDefault();
            add();
          }}
        >
          <Combobox
            value={draft.s}
            onChange={(v) => setDraft((d) => ({ ...d, s: v }))}
            optional={!modelMode}
            load={(q) => api.suggest("s", "", "", q, modelMode).then((r) => r.items)}
            contextKey=""
            placeholder={modelMode ? "subject  ex:thing" : "subject  (empty: a new thing)"}
            onPicked={() => pRef.current?.focus()}
          />
          <Combobox
            ref={pRef}
            value={draft.p}
            onChange={(v) => setDraft((d) => ({ ...d, p: v }))}
            load={(q) => api.suggest("p", draft.s, "", q, modelMode).then((r) => r.items)}
            contextKey={draft.s}
            placeholder="predicate  a"
            onPicked={() => oRef.current?.focus()}
          />
          <Combobox
            ref={oRef}
            value={draft.o}
            onChange={(v) => setDraft((d) => ({ ...d, o: v }))}
            load={(q) =>
              draft.p ? api.suggest("o", draft.s, draft.p, q, modelMode).then((r) => r.items) : Promise.resolve([])
            }
            contextKey={draft.s + "|" + draft.p}
            placeholder={'object  "text" · 42 · ex:Class'}
            invalid={objectProblem}
          />
          {linkish && (
            <button type="button" className="btn ghost link-find" title="Find the thing to point to" onClick={() => setPicking(true)}>
              🔎
            </button>
          )}
          <button className="btn primary" disabled={(modelMode && !draft.s) || !draft.p || !draft.o}>
            + Add
          </button>
          <button
            type="button"
            className="btn ghost"
            title={modelMode ? "Paste definitions as Turtle (D40)" : "Paste triples as Turtle, as one undoable edit (D40)"}
            onClick={() => setPasting(true)}
          >
            Paste…
          </button>
        </form>
        {objectProblem && <div className="assist problem">⚠ {objectProblem}</div>}
      </div>
    </section>
  );
}

/** Whether the shape allows the object to be a resource (not a literal of some datatype, nor an enum). */
function objInfoKind(c?: ObjectConstraint): boolean {
  return !c || (c.kind !== "literal" && c.kind !== "enum" && !c.datatype);
}

/** The smallest definition of a type that loads, to start a new one from (D40). */
function definitionTemplate(s: string, type: string): string | null {
  const name = s.includes(":") ? s.split(":").pop() : s;
  const head = `${s} a ${type} ;\n  rdfs:label "${name}" ;\n`;
  switch (type) {
    case "lr:Operation":
      return `${head}  lr:where """\n    \n  """ ;\n  lr:insert """\n    \n  """ .\n`;
    case "lr:Judge":
      return `${head}  lr:query """\n    CONSTRUCT { } WHERE { }\n  """ .\n`;
    case "lr:ActionProposer":
      return `${head}  lr:combine lr:Sum ;\n  lr:consideration [ lr:pattern """\n    \n  """ ; lr:weight 1 ; lr:hard true ] ;\n  lr:insert """\n    ?s lr:note true .\n  """ .\n`;
    default:
      return null;
  }
}

function TermLike({ text }: { text: string }) {
  return <code className="termlike">{text}</code>;
}

/** One-line summary of what the object should look like, from the shape. */
function describe(c: ObjectConstraint, hint: string | null): string {
  const parts: string[] = [];
  if (c.kind === "enum") parts.push("one of the listed values");
  if (c.class) parts.push(`an instance of ${c.class}`);
  if (c.datatype) parts.push(`a literal of ${c.datatype}`);
  if (c.pattern) parts.push(`matching /${c.pattern}/`);
  if (hint) parts.push(`(${hint})`);
  if (c.full) parts.push(`— ${c.full}`);
  return parts.join(" ");
}

/** Client-side check of the typed object against the shape, before sending. */
function checkObject(o: string, c?: ObjectConstraint): string | null {
  const v = o.trim();
  if (!v || !c) return null;
  const quoted = v.startsWith('"');
  if (c.datatype === "xsd:integer" && !/^[+-]?\d+$/.test(v)) return "expects an integer, e.g. 42";
  if (c.datatype === "xsd:boolean" && !/^(true|false)$/.test(v)) return "expects true or false";
  if ((c.kind === "iri" || c.class) && quoted) return `expects a resource${c.class ? ` (${c.class})` : ""}, not a string`;
  if (c.pattern && quoted) {
    try {
      const text = JSON.parse(v) as string;
      if (!new RegExp(c.pattern).test(text)) return `does not match /${c.pattern}/`;
    } catch {
      return null;
    }
  }
  return null;
}
