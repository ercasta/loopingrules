"""The lr: vocabulary and the built-in shapes for tool calls."""

from rdflib import Namespace

LR = Namespace("https://loopingrules.org/ns#")

# Operation:   lr:where / lr:delete / lr:insert  (SPARQL fragments as strings),
#              lr:params, lr:requires / lr:ensures ([ rdfs:label ; lr:ask ] or a string),
#              lr:steps ( [ lr:where ; lr:delete ; lr:insert ] ... )  -- see operations.py, D22
# Controllers (D34): lr:OperationController ranks operations (reads the current state
#              and lr:action's lr:operation); lr:Controller ranks the applications of the
#              winning operation (the current state, and GRAPH lr:action for the
#              candidate, D36). Both have
#              lr:query (SPARQL SELECT returning ?score), lr:active (boolean),
#              lr:weight (number, default 1; total = sum of weight * score)
# Proposers (D35-D37): lr:Proposer with lr:proposes, lr:trigger, lr:input, lr:query
#              or lr:implementation "file.py#Name" with lr:reads; see proposers.py
# Tool calls:  lr:ShellCall with lr:command, lr:status,
#              lr:exitCode, lr:stdoutLine / lr:stderrLine -> [ lr:index ; lr:text ]
# Statuses:    lr:Pending, lr:Done, lr:Rejected, lr:Failed
# Channels (D25): a message is ?m lr:channel lr:in / lr:out, with optional
#              lr:text, lr:replyTo; lr:Say is a plain text message (channels.py)
# Checks (D29): an lr:out message of type lr:Finding makes `lr check` fail
# Package:     lr:directEdits false = app mode: the sheet is read-only in the UI (D25)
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
  sh:property [ sh:path lr:exitCode ; sh:maxCount 1 ; sh:datatype xsd:integer ] .
"""
