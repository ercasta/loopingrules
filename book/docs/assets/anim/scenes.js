/* LoopingRules book — the scenes the step player draws (see assets/anim/player.js).
 *
 * Each scene is a list of steps; a step is a *diff* over the one before it (see player.js for the
 * shape). Coordinates are in a fixed design space (width × height); the SVG scales to the page.
 *
 * This file grows one scene at a time. `pipe` is the end-to-end: a sentence, the description it
 * lowers onto, the assembler, and the machine it lands.
 */
window.LRScenes = window.LRScenes || {};

window.LRScenes.pipe = {
  title: "From a sentence, to a description, to a machine",
  width: 1000,
  height: 440,
  steps: [
    {
      caption: "It starts with <b>one sentence</b>, in ordinary words — a game someone has in mind.",
      add: [
        { id: "say", x: 125, y: 108, w: 230, h: 130, kind: "note",
          text: "\u201CA board seven by six,\nfour in a row,\nand the pieces fall.\u201D\n\u2014 one sentence" }
      ],
      edges: []
    },
    {
      caption: "The machine resolves it against the <b>packs already loaded</b>. A pack's declared words are the whole vocabulary the sentence can land on — so what comes out is a <b>shape</b>, not free text.",
      add: [
        { id: "desc", x: 505, y: 108, w: 320, h: 178, kind: "description",
          text: "a game description\n(board : ?\nlength : ?\nmove : ?\nfalls : ?)" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" }
      ]
    },
    {
      caption: "What comes out is <b>not a machine</b>. It is a <b>description</b> — the machine's requirements, each filled in. A line still showing \u201C?\u201D is a requirement the sentence left unstated: an <b>ask</b>, never a guess.",
      set: {
        desc: { text: "a game description\nboard : 7 \u00D7 6\nlength : 4 in a row\nmove : place\nfalls : true" }
      }
    },
    {
      caption: "The <b>assembler</b> reads the description and <b>lands a piece</b> for every requirement. It is itself a pack, built from the same small rules as everything else — a machine about machines.",
      add: [
        { id: "asm", x: 360, y: 330, w: 232, h: 80, kind: "assembler",
          text: "the assembler (a pack)\ninventory \u00B7 land \u00B7 glue \u00B7 check" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" }
      ]
    },
    {
      caption: "One requirement lands as a <b>rule</b>: a small judge that reads the value the description carries (\u201Cpieces fall\u201D) and works out which cells are playable.",
      add: [
        { id: "pieceRule", x: 650, y: 205, w: 180, h: 56, kind: "piece",
          text: "a rule\nthe move", small: true }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" },
        { id: "asm-rule", from: "asm", to: "pieceRule", label: "a rule" }
      ]
    },
    {
      caption: "Another lands as a <b>tool</b>. The rule language cannot count, so the board's seven-by-six cells and its lines of four are <i>computed</i> by a tool — and named as such, never smuggled into a rule.",
      add: [
        { id: "pieceTool", x: 650, y: 305, w: 180, h: 56, kind: "tool",
          text: "a tool\nthe board", small: true }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" },
        { id: "asm-rule", from: "asm", to: "pieceRule", label: "a rule" },
        { id: "asm-tool", from: "asm", to: "pieceTool", label: "a tool" }
      ]
    },
    {
      caption: "The pieces are ordinary rules and judges. Put together, they <b>are</b> the machine — the very same one a person might have written by hand.",
      add: [
        { id: "machine", x: 886, y: 104, w: 196, h: 152, kind: "machine",
          text: "the machine\npacks + judges\n+ moves" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" },
        { id: "asm-rule", from: "asm", to: "pieceRule", label: "a rule" },
        { id: "asm-tool", from: "asm", to: "pieceTool", label: "a tool" },
        { id: "rule-machine", from: "pieceRule", to: "machine" },
        { id: "tool-machine", from: "pieceTool", to: "machine" }
      ]
    },
    {
      caption: "Then the <b>tick</b> runs it: derive, compete, check, apply \u2014 exactly as in Part III. Nothing was written for this game; it was <b>assembled</b> from a description in words.",
      add: [
        { id: "tick", x: 886, y: 172, w: 132, h: 40, kind: "machine",
          text: "\u25B6 the tick runs it", small: true }
      ]
    }
  ]
};

/* The front door: a sentence is routed (fact | definition | ask), and a definition is assembled into
   a machine and run. This is the one-pager's hero diagram. */
window.LRScenes.frontdoor = {
  title: "The front door: a sentence, routed and assembled",
  width: 1000,
  height: 470,
  steps: [
    {
      caption: "It starts with <b>one sentence</b>, in ordinary words.",
      add: [
        { id: "say", x: 140, y: 140, w: 240, h: 112, kind: "note",
          text: "\u201CA board seven by six,\nfour in a row,\nand the pieces fall.\u201D" }
      ],
      edges: []
    },
    {
      caption: "The machine parses it against the packs' words \u2014 and first <b>routes</b> it: is this something to <i>state</i>, something to <i>define</i>, or something to <i>ask</i>?",
      add: [
        { id: "router", x: 450, y: 140, w: 180, h: 80, kind: "assembler",
          text: "the router\nwhere does this go?" }
      ],
      edges: [{ id: "say-router", from: "say", to: "router" }]
    },
    {
      caption: "<b>A fact</b> goes onto the sheet \u2014 the state.",
      add: [
        { id: "fact", x: 820, y: 60, w: 270, h: 58, kind: "piece",
          text: "a fact\nonto the sheet", small: true }
      ],
      edges: [
        { id: "say-router", from: "say", to: "router" },
        { id: "router-fact", from: "router", to: "fact" }
      ]
    },
    {
      caption: "<b>A question</b> becomes a request, and a move answers it \u2014 written down as a durable fact, never a guess.",
      add: [
        { id: "ask", x: 820, y: 150, w: 270, h: 58, kind: "ask",
          text: "an ask\na request, then answered", small: true }
      ],
      edges: [
        { id: "say-router", from: "say", to: "router" },
        { id: "router-fact", from: "router", to: "fact" },
        { id: "router-ask", from: "router", to: "ask" }
      ]
    },
    {
      caption: "<b>A definition</b> goes into a pack: new rules, new shapes, new knowledge.",
      add: [
        { id: "definition", x: 820, y: 240, w: 270, h: 58, kind: "description",
          text: "a definition\ninto a pack", small: true }
      ],
      edges: [
        { id: "say-router", from: "say", to: "router" },
        { id: "router-fact", from: "router", to: "fact" },
        { id: "router-ask", from: "router", to: "ask" },
        { id: "router-definition", from: "router", to: "definition" }
      ]
    },
    {
      caption: "And a definition is where a machine is <b>assembled</b>: the description lands, requirement by requirement, into pieces.",
      add: [
        { id: "assembler", x: 820, y: 352, w: 270, h: 66, kind: "assembler",
          text: "the assembler" }
      ],
      edges: [
        { id: "say-router", from: "say", to: "router" },
        { id: "router-fact", from: "router", to: "fact" },
        { id: "router-ask", from: "router", to: "ask" },
        { id: "router-definition", from: "router", to: "definition" },
        { id: "definition-assembler", from: "definition", to: "assembler" }
      ]
    },
    {
      caption: "Then the <b>same engine</b> runs it \u2014 tick by tick, until nothing is left to do.",
      add: [
        { id: "machine", x: 450, y: 352, w: 200, h: 66, kind: "machine",
          text: "the machine\nit runs" }
      ],
      edges: [
        { id: "say-router", from: "say", to: "router" },
        { id: "router-fact", from: "router", to: "fact" },
        { id: "router-ask", from: "router", to: "ask" },
        { id: "router-definition", from: "router", to: "definition" },
        { id: "definition-assembler", from: "definition", to: "assembler" },
        { id: "assembler-machine", from: "assembler", to: "machine" }
      ]
    }
  ]
};

/* The whole machine in one tick: the sheet, and the loop derive -> compete -> check -> apply. */
window.LRScenes.machine = {
  title: "One tick: derive, compete, check, apply",
  width: 1000,
  height: 440,
  steps: [
    {
      caption: "The state is a <b>sheet</b> — a set of statements: a thing, what it relates to, and to what.",
      add: [
        { id: "sheet", x: 500, y: 300, w: 360, h: 92, kind: "machine",
          text: "the sheet\nthe state: subject \u00B7 relation \u00B7 object" }
      ],
      edges: []
    },
    {
      caption: "<b>Derive.</b> Judges read the sheet and report what <i>follows</i> from it — a count, a sum, anything a query can say — kept current as facts every other rule can then read.",
      add: [
        { id: "derive", x: 150, y: 120, w: 190, h: 66, kind: "piece",
          text: "derive\njudges report", small: true }
      ],
      edges: [{ id: "sheet-derive", from: "sheet", to: "derive" }]
    },
    {
      caption: "<b>Compete.</b> A crowd of small moves each score how much they want to happen. The best score in the highest bucket, above its floor, wins.",
      add: [
        { id: "compete", x: 400, y: 120, w: 190, h: 66, kind: "piece",
          text: "compete\nmoves score", small: true }
      ],
      edges: [
        { id: "sheet-derive", from: "sheet", to: "derive" },
        { id: "derive-compete", from: "derive", to: "compete" }
      ]
    },
    {
      caption: "<b>Check.</b> The winner's effect is computed only when its turn comes, and it is checked against the shapes. A change that would break them is skipped, and the next one's turn comes.",
      add: [
        { id: "check", x: 650, y: 120, w: 190, h: 66, kind: "piece",
          text: "check\nthe shapes", small: true }
      ],
      edges: [
        { id: "sheet-derive", from: "sheet", to: "derive" },
        { id: "derive-compete", from: "derive", to: "compete" },
        { id: "compete-check", from: "compete", to: "check" }
      ]
    },
    {
      caption: "<b>Apply.</b> One change is committed to the sheet \u2014 and the loop begins again, on the slightly different state.",
      add: [
        { id: "apply", x: 895, y: 120, w: 190, h: 66, kind: "piece",
          text: "apply\none change", small: true }
      ],
      edges: [
        { id: "sheet-derive", from: "sheet", to: "derive" },
        { id: "derive-compete", from: "derive", to: "compete" },
        { id: "compete-check", from: "compete", to: "check" },
        { id: "check-apply", from: "check", to: "apply" },
        { id: "apply-sheet", from: "apply", to: "sheet" }
      ]
    },
    {
      caption: "It repeats until nothing scores above its floor. Every change is written to the <b>journal</b>, so a run can be replayed exactly \u2014 or undone \u2014 and nothing depends on the road not taken.",
      add: [
        { id: "note", x: 500, y: 410, w: 470, h: 40, kind: "muted",
          text: "the journal \u2014 nothing is lost", small: true }
      ]
    }
  ]
};

/* The three grades of a landing: select (a canned piece), bind (a value copied in, read by one
   generic piece), compute (a tool). */
window.LRScenes.grades = {
  title: "The three grades of a landing: select, bind, compute",
  width: 1000,
  height: 470,
  steps: [
    {
      caption: "A landing turns <b>one requirement</b> into <b>one piece</b>. Where the piece's body comes from gives three grades.",
      add: [
        { id: "h1", x: 175, y: 44, w: 150, h: 40, kind: "muted", text: "select" },
        { id: "h2", x: 500, y: 44, w: 150, h: 40, kind: "muted", text: "bind" },
        { id: "h3", x: 825, y: 44, w: 150, h: 40, kind: "muted", text: "compute" },
        { id: "r1", x: 175, y: 145, w: 282, h: 86, kind: "requirement", text: "the move is a place" },
        { id: "r2", x: 500, y: 145, w: 282, h: 86, kind: "requirement", text: "a place, and\npieces fall : true" },
        { id: "r3", x: 825, y: 145, w: 282, h: 86, kind: "requirement", text: "board 7 \u00D7 6,\nlength 4 in a row" }
      ],
      edges: []
    },
    {
      caption: "<b>Select</b> — the piece is canned. A fixed judge, emitted exactly as it was written.",
      add: [
        { id: "p1", x: 175, y: 320, w: 282, h: 92, kind: "piece", text: "a canned judge\n(emitted as it is)" }
      ],
      edges: [{ id: "e1", from: "r1", to: "p1" }]
    },
    {
      caption: "<b>Bind</b> — the piece is <i>one generic judge</i>, and the value it reads is <b>copied in</b> from the description, as an ordinary fact.",
      add: [
        { id: "p2", x: 500, y: 320, w: 282, h: 92, kind: "piece", text: "one generic judge\n(reads the value)" }
      ],
      edges: [{ id: "e1", from: "r1", to: "p1" }, { id: "e2", from: "r2", to: "p2" }]
    },
    {
      caption: "<b>Compute</b> — the piece is a <b>tool</b>. The rule language cannot count, so anything that must enumerate or calculate is named as a computation, never smuggled into a rule.",
      add: [
        { id: "p3", x: 825, y: 320, w: 282, h: 92, kind: "tool", text: "a tool\n(computes the cells)" }
      ],
      edges: [
        { id: "e1", from: "r1", to: "p1" },
        { id: "e2", from: "r2", to: "p2" },
        { id: "e3", from: "r3", to: "p3" }
      ]
    },
    {
      caption: "<b>Bind pays.</b> Two shipping games each carry their own \u201Cplayable\u201D judge only because one thing differs \u2014 whether a piece <i>falls</i>. One generic judge plus the value replaces both; and the value is load-bearing (on a 3\u00D73 board, <code>false</code> makes nine cells playable, <code>true</code> only the bottom three).",
      add: [
        { id: "note", x: 500, y: 430, w: 380, h: 40, kind: "muted", text: "two apps \u2192 one piece + a value", small: true }
      ]
    }
  ]
};

/* The honest end of the pipe: a description that leaves a requirement open yields an ask, and no
   machine runs. */
window.LRScenes.ask = {
  title: "When the description is silent: the ask",
  width: 1000,
  height: 440,
  steps: [
    {
      caption: "A sentence that leaves something out.",
      add: [
        { id: "say", x: 165, y: 130, w: 272, h: 124, kind: "note",
          text: "\u201CA board seven by six,\nand four in a row.\u201D\n\u2014 nothing about placing" }
      ],
      edges: []
    },
    {
      caption: "The description names a move, but nothing says <i>how</i> a piece is placed \u2014 so that slot stays open (\u201C?\u201D).",
      add: [
        { id: "desc", x: 505, y: 135, w: 300, h: 150, kind: "description",
          text: "a game description\nboard : 7 \u00D7 6\nlength : 4\nmove : place\nfalls : ?" }
      ],
      edges: [{ id: "say-desc", from: "say", to: "desc", label: "the packs' words" }]
    },
    {
      caption: "The <b>assembler</b> reads it, requirement by requirement.",
      add: [
        { id: "asm", x: 505, y: 330, w: 300, h: 72, kind: "assembler", text: "the assembler" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" }
      ]
    },
    {
      caption: "A requirement that finds <b>no piece</b> is not guessed at. It becomes an <b>ask</b> \u2014 the requirement, stated plainly as the thing that could not be decided.",
      add: [
        { id: "ask", x: 858, y: 135, w: 224, h: 92, kind: "ask",
          text: "the ask\n\u201Chow is a\npiece placed?\u201D" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" },
        { id: "asm-ask", from: "asm", to: "ask", label: "unmet" }
      ]
    },
    {
      caption: "And <b>no machine runs</b>. The honest end of the pipe is a question, never a confident default \u2014 the same discipline every seam of the machine keeps.",
      add: [
        { id: "nomachine", x: 858, y: 330, w: 224, h: 72, kind: "muted", text: "no machine runs" }
      ],
      edges: [
        { id: "say-desc", from: "say", to: "desc", label: "the packs' words" },
        { id: "desc-asm", from: "desc", to: "asm", label: "land each requirement" },
        { id: "asm-ask", from: "asm", to: "ask", label: "unmet" },
        { id: "asm-nomachine", from: "asm", to: "nomachine", dashed: true }
      ]
    }
  ]
};

/* The tower: a machine assembled from submachines, the recursion bottoming out at the machinery, and
   a submachine (grid) shared by two apps \u2014 a DAG, not a tree. */
window.LRScenes.tower = {
  title: "The tower: machines assembled from machines",
  width: 1000,
  height: 470,
  steps: [
    {
      caption: "Every machine is assembled from smaller machines \u2014 and the recursion has to stop somewhere.",
      add: [
        { id: "machinery", x: 500, y: 415, w: 840, h: 56, kind: "muted",
          text: "the machinery \u2014 triples \u00B7 the control \u00B7 the tool seam", small: true }
      ],
      edges: []
    },
    {
      caption: "The <b>submachines</b>: whose turn it is, the space of cells, the rules of winning and drawing. Each is itself assembled.",
      add: [
        { id: "turn", x: 210, y: 275, w: 180, h: 62, kind: "piece", text: "turn\nalternation", small: true },
        { id: "game", x: 500, y: 275, w: 180, h: 62, kind: "piece", text: "game\nwin \u00B7 draw", small: true },
        { id: "grid", x: 790, y: 275, w: 180, h: 62, kind: "piece", text: "grid\ncells and lines", small: true }
      ],
      edges: [
        { id: "m-turn", from: "machinery", to: "turn" },
        { id: "m-game", from: "machinery", to: "game" },
        { id: "m-grid", from: "machinery", to: "grid" }
      ]
    },
    {
      caption: "Two apps are just <b>descriptions</b>; the assembler wires the same submachines under each \u2014 <b>turn</b>, <b>grid</b> and <b>game</b>, described once and reused.",
      add: [
        { id: "ttt", x: 330, y: 105, w: 220, h: 62, kind: "machine", text: "tic-tac-toe" },
        { id: "c4", x: 670, y: 105, w: 220, h: 62, kind: "machine", text: "four-in-a-row" }
      ],
      edges: [
        { id: "m-turn", from: "machinery", to: "turn" },
        { id: "m-game", from: "machinery", to: "game" },
        { id: "m-grid", from: "machinery", to: "grid" },
        { id: "turn-ttt", from: "turn", to: "ttt" },
        { id: "turn-c4", from: "turn", to: "c4" },
        { id: "game-ttt", from: "game", to: "ttt" },
        { id: "game-c4", from: "game", to: "c4" },
        { id: "grid-ttt", from: "grid", to: "ttt" },
        { id: "grid-c4", from: "grid", to: "c4" }
      ]
    },
    {
      caption: "One <b>grid</b> serves both \u2014 so the tower is a DAG, not a tree. And below everything, the <b>machinery</b>: the triple substrate, the fixed control, the tool seam \u2014 where the recursion bottoms out.",
      add: [
        { id: "shared", x: 790, y: 352, w: 210, h: 38, kind: "muted", text: "one grid, two games", small: true }
      ]
    }
  ]
};
