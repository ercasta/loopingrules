"""Headless CLI.

    lr apps  <project>                 list applications with validity and scores
    lr run   <project> [--yes] [--trust-code] [--max-ticks N] [--save] [--explain] [--svg out.svg]
    lr check <project> [--trust-declared] [--trust-code] [--json]   run to rest; exit 0 ok / 1 failed / 2 incomplete
    lr check   <project>                 run it to rest and report (CI, pre-commit)
    lr assemble <project>                land a description (assemble.ttl) into a machine (assembled.ttl)
    lr run   <project> --listen [--yes]    messages in on stdin, lr:out messages on stdout
"""

from __future__ import annotations

import argparse
import sys

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from rdflib import BNode

from .engine import Engine, StepResult
from .operations import Application
from .project import Project
from .tools.shell import PendingCall
from .trust import TrustStore


_bnode_labels: dict = {}


def _short(term, g) -> str:
    if isinstance(term, BNode):
        return _bnode_labels.setdefault(term, f"_:b{len(_bnode_labels) + 1}")
    return term.n3(g.namespace_manager)


def _bindings(app: Application, g) -> str:
    return "  ".join(f"[dim]?{k}[/]={_short(v, g)}" for k, v in sorted(app.bindings.items())
                     if k not in ("cmd", "line", "path", "text"))


def _explain(report, console: Console) -> None:
    """Print why the tick's winner won (doc/notes/domino.md): the proposer's gloss, the judges that
    woke it, and each consideration's contribution -- the score, pointed at piece by piece."""
    rec = next((x for x in (report.records if report else ()) if x.status == "chosen"), None)
    if rec is None:
        return
    if rec.comment:
        console.print(f"           [dim]why:[/] {rec.comment}")
    for name, comment in rec.woken_by:
        console.print(f"           [dim]woken by[/] [cyan]{name}[/]"
                      + (f" [dim]— {comment}[/]" if comment else ""))
    for reason, contribution in rec.reasons:
        if contribution:
            console.print(f"           [dim]{contribution:+.2f}[/] {reason}")


def apps_table(eng: Engine) -> Table:
    t = Table(title="Applications", title_justify="left", expand=False)
    t.add_column("operation", style="bold cyan")
    t.add_column("bindings")
    t.add_column("Δ", justify="right")
    t.add_column("valid")
    for a in sorted(eng.applications(), key=lambda a: (a.noop, str(a.operation.iri))):
        t.add_row(a.operation.name, _bindings(a, eng.sheet),
                  f"[red]-{len(a.deletes)}[/] [green]+{len(a.inserts)}[/]",
                  "[green]✓[/]" if a.valid else f"[red]✗ {len(a.violations)}[/]")
    return t


def cmd_apps(args, console: Console) -> int:
    eng = Engine(Project.load(args.project))
    console.print(apps_table(eng))
    return 0


def cmd_run(args, console: Console) -> int:
    project = Project.load(args.project)

    trust = TrustStore(args.project)

    def approver(call: PendingCall) -> bool:
        console.print(f"   [yellow]⚙ shell[/] [bold]{call.command}[/]")
        if rule := trust.match(call.command):
            console.print(f"     approved by trusted template [green]{rule.template}[/]")
            return True
        if args.yes:
            console.print("     approve? [y/n] [green]y[/] [dim](--yes)[/]")
            return True
        return Confirm.ask("     approve?", console=console)

    eng = Engine(project, approver=approver, trust=trust)
    if getattr(args, "trust_code", False):
        for path in eng.trust_algorithms():  # D59: approve and load the declared algorithm code
            console.print(f"[green]trusted code[/] {path}")
    eng.set_validation(args.validate)
    for w in eng.lint:
        console.print(f"[yellow]lint[/] {w}")
    if not eng.validation:
        console.print("[yellow]validation off[/]: the shapes don't guard this run; the sheet is checked at the end")
    console.print(Panel.fit(f"[bold]LoopingRules[/] autopilot · project [cyan]{args.project}[/]\n"
                            f"{len(eng.operations)} operations · "
                            f"{len(eng.action_proposers)} action proposers · "
                            f"{len(eng.sheet)} triples", border_style="magenta"))
    tick = 0

    def on_step(r: StepResult) -> None:
        nonlocal tick
        if r.status == "applied":
            tick += 1
            a = r.application
            console.print(f"[dim]tick {tick:>3}[/]  [bold cyan]{a.operation.name:<18}[/] "
                          f"{_bindings(a, eng.sheet)}")
            if getattr(args, "explain", False):
                _explain(r.report, console)
        elif r.status == "awaiting-approval":
            console.print("[yellow]⏸ paused: a tool call is awaiting approval[/]")
        elif r.status == "stopped":
            console.print(f"[green]■ stopped[/] after {tick} ticks — "
                          f"[bold cyan]{r.application.operation.name}[/] won")
        else:
            console.print(f"[green]■ done[/] after {tick} ticks — no applicable operations left")

    eng.run(max_ticks=args.max_ticks, on_step=on_step)

    violations = eng.sheet_violations()
    console.print(f"sheet: {len(eng.sheet)} triples, "
                  + ("[green]valid[/]" if not violations else f"[red]{len(violations)} violations[/]"))
    if args.save:
        console.print(f"snapshot written to {project.snapshot()}")
    return 0


def read_block(stream) -> str | None:
    """The next message from a stream: lines up to a blank line. None at end of input."""
    lines: list[str] = []
    for line in stream:
        if not line.strip():
            if lines:
                break
            continue
        lines.append(line)
    return "".join(lines) if lines else None


def message_turtle(msg, sheet) -> str:
    from rdflib import Graph

    g = Graph()
    for prefix, ns in sheet.namespaces():
        g.bind(prefix, ns, override=True)
    for t in msg.triples:
        g.add(t)
    return g.serialize(format="turtle").strip() + "\n"


def listen(eng: Engine, stdin, stdout, log: Console, max_ticks: int | None = None) -> int:
    """`lr run --listen` (D25): messages in on stdin, lr:out messages out on stdout.

    Each input message is a Turtle snippet, ended by a blank line. Autopilot runs until
    it rests; then lr:out messages are printed (and acknowledged) as Turtle blocks, and
    the next message is read. Diagnostics are Turtle comments, so stdout stays parseable.
    """
    from .channels import PostError

    def flush() -> int:
        out = eng.messages("out")
        for m in out:
            stdout.write(message_turtle(m, eng.sheet) + "\n")
        if out:
            eng.ack([m.iri for m in out])
        stdout.flush()
        return len(out)

    def on_step(r: StepResult) -> None:
        if r.status == "applied":
            log.print(f"[dim]tick[/] [bold cyan]{r.application.operation.name}[/] {_bindings(r.application, eng.sheet)}")
        elif r.status == "awaiting-approval":
            log.print("[yellow]a tool call needs approval, and nobody can approve it here: stopping[/]")

    while True:
        result = eng.run(max_ticks=max_ticks, on_step=on_step)
        acked = flush()
        if result.status == "awaiting-approval":
            return 1
        if acked and result.status == "stopped":
            continue  # a policy may have been waiting for these acks (doc/guide/rubik.md)
        text = read_block(stdin)
        if text is None:
            return 0
        try:
            iri = eng.post(text)
        except PostError as e:
            stdout.write(f"# refused: {e}\n")
            for v in e.violations:
                stdout.write(f"#   {v['focus']} {v['path'] or ''} {v['message']}\n")
            stdout.write("\n")
            stdout.flush()
            continue
        stdout.write(f"# posted {iri.n3()}\n\n")
        stdout.flush()


def cmd_listen(args, console: Console) -> int:
    log = Console(stderr=True)
    trust = TrustStore(args.project)

    def approver(call: PendingCall) -> bool:
        # stdin carries messages, so there is no one to ask: the allowlist (or --yes) decides
        if rule := trust.match(call.command):
            log.print(f"[yellow]⚙ shell[/] {call.command} [green](trusted template {rule.template})[/]")
            return True
        if args.yes:
            log.print(f"[yellow]⚙ shell[/] {call.command} [green](--yes)[/]")
            return True
        log.print(f"[red]⚙ refused[/] {call.command} [dim](not in the allowlist)[/]")
        return False

    eng = Engine(Project.load(args.project), approver=approver, trust=trust)
    if getattr(args, "trust_code", False):
        for path in eng.trust_algorithms():
            log.print(f"[green]trusted code[/] {path}")
    eng.set_validation(args.validate)
    log.print(f"[bold magenta]LoopingRules[/] listening · project [cyan]{args.project}[/] "
              "[dim](messages on stdin, a blank line ends each one)[/]")
    return listen(eng, sys.stdin, sys.stdout, log, args.max_ticks)


def cmd_serve(args, console: Console) -> int:
    import uvicorn

    from .api import UI_DIST, create_app
    from .mirror import describe

    console.print(f"[bold magenta]LoopingRules[/] serving [cyan]{args.project}[/] on http://{args.host}:{args.port}")
    console.print(f"[dim]matching: {describe()}[/]")
    if not UI_DIST.exists():
        console.print("[yellow]ui/dist not found: API only (run `npm run build` in ui/, or use `npm run dev`)[/]")
    uvicorn.run(create_app(args.project, validate=args.validate), host=args.host, port=args.port, log_level="warning")
    return 0


def cmd_check(args, console: Console) -> int:
    """Run a project to rest from its seed and report: for CI, pre-commit and agent hooks (D29)."""
    import json

    from .check import check

    r = check(args.project, trust_declared=args.trust_declared, max_ticks=args.max_ticks,
              validate=args.validate, trust_code=args.trust_code)
    if args.json:
        print(json.dumps(r.as_dict(), indent=2, ensure_ascii=False))
        return r.exit_code
    out = Console(stderr=True) if args.stderr else console
    mark = {"passed": "[green]✓ passed[/]", "failed": "[red]✗ failed[/]", "incomplete": "[yellow]? incomplete[/]"}
    out.print(f"lr check {args.project}: {mark[r.status]} [dim]({r.ticks} ticks)[/]")
    if r.incomplete:
        out.print(f"  [yellow]{r.incomplete}[/]")
    for c in r.refused:
        out.print(f"  [yellow]refused tool call[/] {c} [dim](trust it, or use --trust-declared)[/]")
    for f in r.findings:
        out.print(f"  [red]finding[/] {f}")
    for v in r.violations:
        out.print(f"  [red]violation[/] {v['focus']} {v['path'] or ''} {v['message']}")
    if not args.quiet:
        for v in r.warnings:
            out.print(f"  [yellow]warning[/] {v['focus']} {v['path'] or ''} {v['message']}")
        for w in r.lint:
            out.print(f"  [yellow]lint[/] {w}")
        for n in r.notes:
            out.print(f"  [dim]note[/] {n}")
    return r.exit_code


def cmd_export(args, console: Console) -> int:
    from .package import export_project

    state = Project.load(args.project).sheet if args.sheet == "state" else None
    out = export_project(args.project, args.out, sheet=args.sheet, state_sheet=state)
    console.print(f"[green]exported[/] {out}")
    return 0


def cmd_import(args, console: Console) -> int:
    from pathlib import Path

    from .package import PackageError, import_export

    try:
        manifest = import_export(Path(args.file).read_bytes(), args.dest)
    except PackageError as e:
        console.print(f"[red]refused:[/] {e}")
        return 1
    console.print(Panel.fit(
        f"[bold]{manifest.title}[/] {manifest.version}"
        + (f"\n{manifest.description}" if manifest.description else "")
        + (f"\nby {manifest.creator}" if manifest.creator else "")
        + (f" · {manifest.license}" if manifest.license else ""),
        title="imported", border_style="green"))
    if not manifest.direct_edits:
        console.print("[cyan]App mode:[/] the sheet is read-only in the UI; send input as messages to lr:in.")
    if manifest.may_run:
        console.print("This model may ask to run:")
        for t in manifest.may_run:
            console.print(f"   [yellow]{t}[/]")
        if args.trust_declared:
            trust = TrustStore(args.dest)
            for t in manifest.may_run:
                trust.add(t)
            console.print(f"[green]trusted[/] these templates for {args.dest}")
        else:
            console.print("[dim]Each call will ask for approval. Use --trust-declared to trust them now.[/]")
    console.print(f"Run it with: lr serve {args.dest}")
    return 0


def cmd_assemble(args, console: Console) -> int:
    """Land a project's description (`assemble.ttl`) into a machine (`assembled.ttl`), as a tool.

    The assembler adds no engine class and no load-time pass (doc/notes/assemble.md §2): an app opts in
    by shipping `assemble.ttl` (the description *and* its landings) and running this verb. A landing
    that finds no requirement is a **silent** one -- the honest *ask* -- and nothing is written.
    """
    from .assemble import assemble_project

    try:
        result = assemble_project(args.project, out=args.out)
    except FileNotFoundError as e:
        console.print(f"[red]refused:[/] {e}")
        return 1
    if result.ok:
        console.print(f"[green]assembled[/] {len(result.landed)} triples from "
                      f"{len(result.matched)} landing(s) -> [cyan]{args.out}[/]")
        short = lambda t: str(t).rsplit("#", 1)[-1].rsplit("/", 1)[-1]  # noqa: E731
        inv = result.inventory
        if inv is not None:
            console.print(f"  inventory: {len(inv.provides)} provided, {len(inv.requires)} required; "
                          f"unmet {len(inv.unmet())}")
            for name in inv.unmet():
                console.print(f"  [yellow]ask[/] nothing provides {name} (an unanswerable request)")
        for r in result.readings:
            console.print(f"  [cyan]glue[/] {r} (cost {r.cost}, {r.fidelity}) -- the reading it applied")
        if result.glue_ask is not None:
            console.print(f"  [yellow]ask[/] the cheapest reading ({result.glue_ask}) costs "
                          f"{result.glue_ask.cost} ({result.glue_ask.fidelity}), past the ask threshold "
                          f"-- set `asm:askThreshold` to apply it")
        for a in result.adapters:
            if a.kind == "lifted":
                console.print(f"  [cyan]adapt[/] {short(a.coordinate)}: lifted to {short(a.home)} "
                              f"({a.why})")
            elif a.kind == "ask":
                console.print(f"  [yellow]ask[/] {short(a.coordinate)} wants an adapter ({a.why})")
        for name in result.asks:
            console.print(f"  [yellow]ask[/] configure {short(name)}: no lr:default (a value to set)")
        if result.examples:
            console.print(f"  checked {len(result.examples)} example(s): "
                          f"{len(result.examples) - len(result.failed)} passed")
        for name, missing in result.failed:
            console.print(f"  [red]failed[/] {name}: {len(missing)} expectation(s) did not hold")
            for t in missing[:5]:
                console.print("     " + " ".join(x.n3() for x in t))
        return 1 if result.failed else 0
    for name in result.silent:
        console.print(f"  [yellow]ask[/] {name} found no requirement -- the description is silent on it")
    console.print("[yellow]not assembled[/]: a requirement is unstated (nothing written)")
    return 1


def cmd_add_layer(args, console: Console) -> int:
    from pathlib import Path

    from .package import PackageError, add_layer

    try:
        m = add_layer(Path(args.file).read_bytes(), args.project)
    except PackageError as e:
        console.print(f"[red]refused:[/] {e}")
        return 1
    where = f"on top of {m.extends}" if m.extends else "(a library)"
    console.print(f"[green]added pack[/] [bold]{m.title}[/] {m.version} {where}"
                  + (f"\n{m.description}" if m.description else ""))
    if m.may_run:
        console.print("This pack may ask to run:")
        for t in m.may_run:
            console.print(f"   [yellow]{t}[/]")
        if args.trust_declared:
            trust = TrustStore(args.project)
            for t in m.may_run:
                trust.add(t)
            console.print(f"[green]trusted[/] these templates for {args.project}")
        else:
            console.print("[dim]Each call will ask for approval. Use --trust-declared to trust them now.[/]")
    console.print(f"[dim]remove it by deleting {Path(args.project) / 'layers' / m.title}[/]")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows consoles and pipes are often cp1252: replace what they can't show instead of crashing.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="lr", description="LoopingRules semantic spreadsheet engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_apps = sub.add_parser("apps", help="list applications")
    p_apps.add_argument("project")
    p_run = sub.add_parser("run", help="run autopilot")
    p_run.add_argument("project")
    p_run.add_argument("--yes", action="store_true", help="approve every tool call")
    p_run.add_argument("--max-ticks", type=int, default=None)
    p_run.add_argument("--save", action="store_true", help="also write a snapshot (every change is journaled anyway)")
    p_run.add_argument("--explain", action="store_true",
                       help="explain each tick: the judges that woke the proposer and each consideration's contribution")
    p_run.add_argument("--listen", action="store_true",
                       help="read lr:in messages from stdin and print lr:out messages (D25)")
    p_run.add_argument("--validate", action=argparse.BooleanOptionalAction, default=None,
                       help="whether the shapes guard each step (default: as the model says, lr:validate; D41)")
    p_run.add_argument("--trust-code", action="store_true",
                       help="approve (and store) the algorithm code the project declares (D59)")
    p_serve = sub.add_parser("serve", help="serve the API and web UI")
    p_serve.add_argument("project")
    p_serve.add_argument("--validate", action=argparse.BooleanOptionalAction, default=None,
                       help="whether the shapes guard each step (default: as the model says, lr:validate; D41)")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)
    p_chk = sub.add_parser("check", help="run a project to rest from its seed and report; exit 0/1/2 (CI, hooks)")
    p_chk.add_argument("project")
    p_chk.add_argument("--trust-declared", action="store_true",
                       help="also run the commands the project and its packs declare (lr:mayRun)")
    p_chk.add_argument("--trust-code", action="store_true",
                       help="approve (and store) the algorithm code the project declares (D59)")
    p_chk.add_argument("--max-ticks", type=int, default=1000)
    p_chk.add_argument("--validate", action=argparse.BooleanOptionalAction, default=None,
                       help="whether the shapes guard each step (default: as the model says, lr:validate; D41)")
    p_chk.add_argument("--json", action="store_true", help="machine-readable output")
    p_chk.add_argument("--quiet", action="store_true", help="only failures")
    p_chk.add_argument("--stderr", action="store_true", help="write the report to stderr (for agent hooks)")
    p_exp = sub.add_parser("export", help="write a shareable .lr.zip of a project's model and knowledge")
    p_exp.add_argument("project")
    p_exp.add_argument("-o", "--out", help="output file (default: <title>-<version>.lr.zip next to the project)")
    p_exp.add_argument("--sheet", choices=["seed", "state", "none"], default="seed",
                       help="include the authored seed sheet (default), the current state, or no sheet")
    p_imp = sub.add_parser("import", help="create a project from a .lr.zip export")
    p_imp.add_argument("file")
    p_imp.add_argument("dest", help="new project folder")
    p_imp.add_argument("--trust-declared", action="store_true",
                       help="trust the command templates the package declares")
    p_layer = sub.add_parser("add-layer", help="add a pack (.lr.zip with lr:extends) to a project")
    p_layer.add_argument("file")
    p_layer.add_argument("project")
    p_layer.add_argument("--trust-declared", action="store_true",
                         help="trust the command templates the pack declares")
    p_asm = sub.add_parser("assemble",
                           help="land a description (assemble.ttl) into a machine (assembled.ttl)")
    p_asm.add_argument("project")
    p_asm.add_argument("--out", default="assembled.ttl",
                       help="the generated file to write (default: assembled.ttl)")
    for p in (p_apps, p_run):
        p.add_argument("--svg", help="also export the console output as an SVG")
    args = ap.parse_args(argv)

    svg = getattr(args, "svg", None)
    console = Console(record=bool(svg), width=110 if svg else None)
    if args.cmd == "run" and args.listen:
        return cmd_listen(args, console)
    code = {"apps": cmd_apps, "run": cmd_run, "serve": cmd_serve, "check": cmd_check,
            "export": cmd_export, "import": cmd_import, "add-layer": cmd_add_layer,
            "assemble": cmd_assemble}[args.cmd](args, console)
    if getattr(args, "svg", None):
        console.save_svg(args.svg, title="lr " + " ".join(argv if argv is not None else sys.argv[1:]))
    return code


if __name__ == "__main__":
    sys.exit(main())
