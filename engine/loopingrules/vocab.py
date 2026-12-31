"""The lr: vocabulary and the built-in shapes for tool calls."""

from rdflib import Namespace

LR = Namespace("https://loopingrules.org/ns#")

# The rule language (doc/notes/rule_triples.md) and the assembler's own vocabulary
# (doc/notes/assemble.md). Both are read as *data* by tools (`rules.py`, `assemble.py`); the engine's
# tick reads neither. A `rl:Rule` is a `when / then` pair; an `asm:` description is a machine's
# requirements, filled in, and a landing turns a requirement into a piece.
# The rule body is always `rl:`: rl:when (a list of triple patterns rl:s/rl:p/rl:o, and comparisons
# `rl:s rl:op rl:o`), rl:then (rl:add / rl:remove / the shape edits), rl:introduces (the head
# variables the engine mints, D8). An `lr:Judge` with `rl:when` is matched directly by the judge
# machine (rules.py / judges.py); an `lr:ActionProposer` with `rl:when` is a scored **move**
# (rules.read_action; `rl:consideration [ rl:when ; rl:weight ; rl:hard ; rl:value ]`, `rl:combine`,
# `rl:priority`, `rl:threshold`, `rl:params`), and its `rl:value` is a small `math:` expression.
RL = Namespace("https://loopingrules.org/rl#")
ASM = Namespace("https://loopingrules.org/assembly#")

# Operation:   lr:where / lr:delete / lr:insert  (SPARQL fragments as strings),
#              lr:params, lr:ensures ([ rdfs:label ; lr:ask ] or a string),
#              lr:subject [ lr:param ; lr:class ] / lr:input [ lr:param ; lr:class ; lr:via ]:
#              an *assembled* operation -- the engine compiles a judge per input (domino.md)
#              lr:manualOnly true = never a candidate for an agent; the UI still offers it (D49)
# Action proposer (doc/notes/domino.md): the scored change that competes each tick --
#              lr:consideration [ lr:pattern ; lr:weight ; lr:hard ; lr:value ],
#              lr:combine (sum/avg/product/min/max), lr:listensTo (a judge, by name),
#              lr:priority (lr:Normal | lr:Override) and lr:threshold, plus the change
#              (lr:params / lr:delete / lr:insert). A proposer competes; a judge never does.
#              lr:pick true marks it a **pick** on the clocked engine (one wins); the default is a
#              **flow** -- every applicable one applies on one edge (doc/notes/circuit.md).
# Translation: lr:query (a CONSTRUCT) read as another shape, computed into a fallback overlay only
#              when the tick stalls -- never merged, never competing (doc/notes/translations.md).
#              lr:enabled false turns one off; lr:translations lr:depth N sets the flat chain bound;
#              lr:translations lr:macros true compiles the chains into a lookup of direct macros (D60).
# Judge (D38): lr:query (SPARQL CONSTRUCT) -- the derived triples it keeps current.
#              Or an *algorithm* (D59): lr:algorithm "file.py#name" in the .ttl's folder,
#              lr:reads [ lr:subject/lr:predicate/lr:object ] (the slice it may see) and
#              lr:derives <p>... (the predicates it writes). Not shape-checked.
# Tool calls:  lr:ShellCall with lr:command, lr:status,
#              lr:exitCode, lr:stdoutLine / lr:stderrLine -> [ lr:index ; lr:text ];
#              lr:stdoutFormat lr:Turtle: stdout added as triples, lr:produced n (D42)
# Statuses:    lr:Pending, lr:Done, lr:Rejected, lr:Failed
# Focus:       ?f a lr:Focus ; lr:focus ?thing ; lr:status lr:Pending [; lr:text "why"]:
#              asks the sheet UI to move to ?thing and select it. The UI sets lr:status
#              lr:Done by an ordinary edit; operations clear the done ones.
# Channels (D25): a message is ?m lr:channel lr:in / lr:out, with optional
#              lr:text, lr:replyTo; lr:Say is a plain text message (channels.py)
# Checks (D29): an lr:out message of type lr:Finding makes `lr check` fail
# Asks (authoring, doc/notes/pack_authoring.md §7): an lr:Clarify [ lr:text ; lr:about ] is a question
#              the engine will not guess -- an unknown heading, an unresolved line; answering it
#              resolves the ask (the ladder ends in stop, so it cannot deadlock)
# Package:     lr:directEdits false = app mode: the sheet is read-only in the UI (D25)
#              lr:validate false = the shapes don't guard; checked only on request (D41)
#              lr:listen true = `lr serve` starts autopilot, listening (D45)
#              lr:provides / lr:requires / lr:configures = the pack **signature**: what it gives,
#              what it needs another pack to give, and the values it introduces for a run to set; a
#              configured value's lr:default is the configuration surface `lr assemble` emits
#              (doc/notes/assemble.md §3.6, §9, waists.md §14). A lint checks the *fit* (a requires
#              nobody provides) and the *rent* (a provides nobody requires); the inventory reads it.
# Goals (D16): a convention only, the engine gives them no meaning:
#              goal classes are rdfs:subClassOf lr:Goal; achievement is lr:reached true
# Geometry (`doc/notes/router.md` §7): an lr:Axis names a coordinate a cell carries (lr:coordinate), a
#              word for its **kind** (its own label: "row"/"column") and a word for each **end**
#              (lr:lowWord / lr:highWord: "left"/"right", "bottom"/"top"). The local parse composes the
#              words into one cell (loopingrules/geometry.py); the packs supply the axes (grid).
# Tools (D7/D59, doc/notes/algorithm_tools.md): an lr:Tool is a named command a pack ships, lr:command
#              a template ("'{}'" is an argument) whose lr:stdoutFormat lr:Turtle output joins the
#              sheet. lr:pure true marks it **side-effect free** -- its only effect is its triples --
#              so a search may run it speculatively and roll it back (loopingrules/tools/decl.py); the
#              engine trusts the flag, it does not verify it. An effectful tool needs a commit.

PENDING = LR.Pending
DONE = LR.Done
REJECTED = LR.Rejected
FAILED = LR.Failed

BUILTIN_SHAPES = """
@prefix lr: <https://loopingrules.org/ns#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

lr:ShellCallShape a sh:NodeShape ;
  sh:targetClass lr:ShellCall ;
  sh:property [ sh:path lr:command ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ] ;
  sh:property [ sh:path lr:status ; sh:minCount 1 ; sh:maxCount 1 ;
                sh:in ( lr:Pending lr:Done lr:Rejected lr:Failed ) ] ;
  sh:property [ sh:path lr:exitCode ; sh:maxCount 1 ; sh:datatype xsd:integer ] ;
  sh:property [ sh:path lr:stdoutFormat ; sh:maxCount 1 ; sh:in ( lr:Lines lr:Turtle ) ] ;
  sh:property [ sh:path lr:produced ; sh:maxCount 1 ; sh:datatype xsd:integer ] .

lr:FocusShape a sh:NodeShape ;
  sh:targetClass lr:Focus ;
  sh:property [ sh:path lr:focus ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI ] ;
  sh:property [ sh:path lr:status ; sh:minCount 1 ; sh:maxCount 1 ; sh:in ( lr:Pending lr:Done ) ] ;
  sh:property [ sh:path lr:text ; sh:maxCount 1 ; sh:datatype xsd:string ] .
"""

# The lr: vocabulary as shapes: autocomplete for the model view (D40). Never used to
# validate a model (loading checks definitions itself, with better messages).
LR_VOCAB_SHAPES = """
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

lr:OperationVocab a sh:NodeShape ; sh:targetClass lr:Operation ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:where ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "the precondition: a SPARQL pattern (D23 subset)" ] ;
  sh:property [ sh:path lr:insert ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "triples to add (a template)" ] ;
  sh:property [ sh:path lr:delete ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "triples to remove (a template)" ] ;
  sh:property [ sh:path lr:params ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "the variables that identify an application, space separated" ] ;
  sh:property [ sh:path lr:ensures ; sh:description "a postcondition: [ rdfs:label ; lr:ask ]" ] ;
  sh:property [ sh:path lr:subject ; sh:description "an assembled operation's node: [ lr:param ; lr:class ] (domino.md)" ] ;
  sh:property [ sh:path lr:input ; sh:description "an input to build: [ lr:param ; lr:class ; lr:via ] -- the engine compiles a judge from it (domino.md)" ] ;
  sh:property [ sh:path lr:manualOnly ; sh:maxCount 1 ; sh:datatype xsd:boolean ;
                sh:description "never a candidate for an agent; the UI still offers it (D49)" ] .

lr:PackageVocab a sh:NodeShape ; sh:targetClass lr:Package ;
  sh:property [ sh:path lr:provides ; sh:description "a name this pack provides: what the assembler's inventory may land (waists.md §14)" ] ;
  sh:property [ sh:path lr:requires ; sh:description "a name this pack needs another pack to provide (a lint checks the fit)" ] ;
  sh:property [ sh:path lr:configures ; sh:description "a value this pack introduces for a run to set (doc/notes/conflict.md §7)" ] .

lr:JudgeVocab a sh:NodeShape ; sh:targetClass lr:Judge ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:enabled ; sh:maxCount 1 ; sh:datatype xsd:boolean ;
                sh:description "false turns the judge off (default true); state, so a rule may flip it mid-run" ] ;
  sh:property [ sh:path lr:query ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "a CONSTRUCT: the triples it derives (D38)" ] ;
  sh:property [ sh:path lr:algorithm ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "instead of lr:query: file.py#name, in the .ttl's folder (D59)" ] ;
  sh:property [ sh:path lr:reads ; sh:description "an algorithm judge's read slice: [ lr:subject ; lr:predicate ; lr:object ] (D59)" ] ;
  sh:property [ sh:path lr:derives ; sh:description "the predicates an algorithm judge writes (D59)" ] .

lr:TranslationVocab a sh:NodeShape ; sh:targetClass lr:Translation ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:query ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "a CONSTRUCT: the shape it reads (doc/notes/translations.md)" ] ;
  sh:property [ sh:path lr:enabled ; sh:maxCount 1 ; sh:datatype xsd:boolean ;
                sh:description "false turns it off (default true)" ] .

lr:ActionProposerVocab a sh:NodeShape ; sh:targetClass lr:ActionProposer ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:enabled ; sh:maxCount 1 ; sh:datatype xsd:boolean ;
                sh:description "false keeps it out of the competition (default true); state, so a rule may flip it mid-run" ] ;
  sh:property [ sh:path lr:consideration ; sh:description "a scored match: [ lr:pattern ; lr:weight ; lr:hard ; lr:value ] (the hard ones are the anchor)" ] ;
  sh:property [ sh:path lr:combine ; sh:maxCount 1 ; sh:in ( lr:Sum lr:Avg lr:Product lr:Min lr:Max ) ;
                sh:description "how its considerations combine (default lr:Sum)" ] ;
  sh:property [ sh:path lr:listensTo ; sh:description "a judge (lr:Judge) whose report wakes it, by name" ] ;
  sh:property [ sh:path lr:priority ; sh:maxCount 1 ; sh:in ( lr:Normal lr:Override ) ;
                sh:description "which bucket it competes in (default lr:Normal)" ] ;
  sh:property [ sh:path lr:threshold ; sh:maxCount 1 ;
                sh:description "the score above which it fires (overrides its bucket's threshold)" ] ;
  sh:property [ sh:path lr:where ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "the anchor (optional: the hard considerations are the anchor)" ] ;
  sh:property [ sh:path lr:insert ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "triples to add (a template)" ] ;
  sh:property [ sh:path lr:delete ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "triples to remove (a template)" ] ;
  sh:property [ sh:path lr:params ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "the variables that identify the action's target" ] .

"""
