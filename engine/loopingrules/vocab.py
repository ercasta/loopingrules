"""The lr: vocabulary and the built-in shapes for tool calls."""

from rdflib import Namespace

LR = Namespace("https://loopingrules.org/ns#")

# Operation:   lr:where / lr:delete / lr:insert  (SPARQL fragments as strings),
#              lr:params, lr:requires / lr:ensures ([ rdfs:label ; lr:ask ] or a string),
#              lr:steps ( [ lr:where ; lr:delete ; lr:insert ] ... )  -- see operations.py, D22
#              lr:subject [ lr:param ; lr:class ] / lr:input [ lr:param ; lr:class ; lr:via ]:
#              an *assembled* operation -- the engine compiles a judge per input (domino.md)
#              lr:manualOnly true = never a candidate for an agent; the UI still offers it (D49)
# Controllers (D34): lr:OperationController ranks operations (reads the current state
#              and lr:action's lr:operation); lr:Controller ranks the applications of the
#              winning operation (the current state, and GRAPH lr:action for the
#              candidate, D36). Both have
#              lr:query (SPARQL SELECT returning ?score), lr:active (boolean),
#              lr:weight (number, default 1; total = sum of weight * score)
# Proposers (D35-D37): lr:Proposer with lr:proposes, lr:trigger, lr:input, lr:query
#              or lr:implementation "file.py#Name" with lr:reads; see proposers.py
# Experts (doc/notes/experts.md): a lr:Expert owns operations (lr:owns) and raises a hand
#              (lr:handRaise, a trigger-shaped rule); a lr:Pool has lr:member (experts or
#              pools). Each pool's controllers name the pool (lr:pool) and their weighted
#              scores are summed (D34 one level up): a lr:PoolController has lr:query
#              (SELECT ?expert ?score over the state and GRAPH lr:hands — the pool, its
#              raised members, their manifests), lr:weight (default 1) and lr:active.
#              A controller may also SELECT ?intensity, the intensity a member's hand
#              contributes; lr:intensity is a node's declared hand intensity (default 1),
#              and a pool's is the loudest raised member — it propagates up to the parent.
#              The engine injects each member's lr:momentum too (a decaying count of recent
#              wins: the winning path gains 1 each applied tick, all decay by
#              Engine.momentum_decay) — a controller scores it for inertia.
#              Steer by slot: a controller reads the current state, so a sheet triple steers
#              it — e.g. ?expert lr:trust ?w lifts a member's declared weight, written by a
#              user edit, an operation or a judge (no model or engine change).
#              With no pool the tick is exactly D34/D36.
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
# Package:     lr:directEdits false = app mode: the sheet is read-only in the UI (D25)
#              lr:validate false = the shapes don't guard; checked only on request (D41)
#              lr:listen true = `lr serve` starts autopilot, listening (D45)
# Goals (D16): a convention only, the engine gives them no meaning:
#              goal classes are rdfs:subClassOf lr:Goal; achievement is lr:reached true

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
  sh:property [ sh:path lr:requires ; sh:description "a guard: [ rdfs:label ; lr:ask ]" ] ;
  sh:property [ sh:path lr:ensures ; sh:description "a postcondition: [ rdfs:label ; lr:ask ]" ] ;
  sh:property [ sh:path lr:steps ; sh:maxCount 1 ; sh:description "ordered steps: ( [ lr:where ; lr:delete ; lr:insert ] ... )" ] ;
  sh:property [ sh:path lr:subject ; sh:description "an assembled operation's node: [ lr:param ; lr:class ] (domino.md)" ] ;
  sh:property [ sh:path lr:input ; sh:description "an input to build: [ lr:param ; lr:class ; lr:via ] -- the engine compiles a judge from it (domino.md)" ] ;
  sh:property [ sh:path lr:manualOnly ; sh:maxCount 1 ; sh:datatype xsd:boolean ;
                sh:description "never a candidate for an agent; the UI still offers it (D49)" ] .

lr:ControllerVocab a sh:NodeShape ; sh:targetClass lr:Controller , lr:OperationController ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:query ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "SPARQL SELECT ?score" ] ;
  sh:property [ sh:path lr:weight ; sh:maxCount 1 ; sh:description "its score is multiplied by this (default 1)" ] ;
  sh:property [ sh:path lr:active ; sh:maxCount 1 ; sh:datatype xsd:boolean ; sh:description "on by default" ] .

lr:ProposerVocab a sh:NodeShape ; sh:targetClass lr:Proposer ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:proposes ; sh:class lr:Operation ; sh:description "an operation only proposers propose" ] ;
  sh:property [ sh:path lr:trigger ; sh:description "[ lr:subject ; lr:predicate ; lr:object ; lr:on lr:change|lr:state ]" ] ;
  sh:property [ sh:path lr:input ; sh:description "a proposer whose proposals it reads (or lr:builtinProposer)" ] ;
  sh:property [ sh:path lr:query ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "a CONSTRUCT of lr:Proposals" ] ;
  sh:property [ sh:path lr:implementation ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "file.py#Name, next to its .ttl (D37)" ] ;
  sh:property [ sh:path lr:reads ; sh:description "a triple pattern its code is given (D37)" ] ;
  sh:property [ sh:path lr:temperature ; sh:maxCount 1 ; sh:description "softmax temperature (0: argmax)" ] ;
  sh:property [ sh:path lr:weight ; sh:maxCount 1 ; sh:description "its weight in the mix (default 1)" ] .

lr:JudgeVocab a sh:NodeShape ; sh:targetClass lr:Judge ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:query ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "a CONSTRUCT: the triples it derives (D38)" ] .

lr:ActionProposerVocab a sh:NodeShape ; sh:targetClass lr:ActionProposer ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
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

lr:ExpertVocab a sh:NodeShape ; sh:targetClass lr:Expert ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ; sh:description "its name in the UI" ] ;
  sh:property [ sh:path lr:owns ; sh:class lr:Operation ; sh:description "an operation this expert owns" ] ;
  sh:property [ sh:path lr:handRaise ; sh:description "a cheap rule that raises its hand: [ lr:subject ; lr:predicate ; lr:object ; lr:on lr:change|lr:state ]" ] ;
  sh:property [ sh:path lr:weight ; sh:maxCount 1 ; sh:description "its default trust (the pool controller may read it)" ] ;
  sh:property [ sh:path lr:intensity ; sh:maxCount 1 ; sh:description "its hand intensity (default 1; what its parent reads)" ] .

lr:PoolVocab a sh:NodeShape ; sh:targetClass lr:Pool ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ] ;
  sh:property [ sh:path lr:member ; sh:description "an expert or a nested pool" ] ;
  sh:property [ sh:path lr:handRaise ; sh:description "an optional hand on the pool itself" ] ;
  sh:property [ sh:path lr:intensity ; sh:maxCount 1 ; sh:description "a default hand intensity (a pool's is computed from its raised members)" ] .

lr:PoolControllerVocab a sh:NodeShape ; sh:targetClass lr:PoolController ;
  sh:property [ sh:path rdfs:label ; sh:maxCount 1 ; sh:datatype xsd:string ] ;
  sh:property [ sh:path lr:pool ; sh:description "a pool it scores (several are summed per pool, D34 one level up)" ] ;
  sh:property [ sh:path lr:query ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ;
                sh:description "SPARQL SELECT ?expert ?score (and optional ?intensity) over the state and GRAPH lr:hands" ] ;
  sh:property [ sh:path lr:weight ; sh:maxCount 1 ; sh:description "its score is multiplied by this (default 1)" ] ;
  sh:property [ sh:path lr:active ; sh:maxCount 1 ; sh:datatype xsd:boolean ; sh:description "on by default" ] .
"""
