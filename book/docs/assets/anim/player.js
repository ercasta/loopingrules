/* LoopingRules book — a small step player for 2D diagrams, drawn with Two.js.
 *
 * A page marks a figure like this:  <div class="lr-anim" data-scene="pipe"></div>
 * The player finds every such element, looks up the scene in window.LRScenes (scenes.js), and
 * builds: a stage (an SVG drawn by Two.js), a control bar (restart · prev · play · next · clickable
 * progress dots · a step counter) and a caption that changes with the step.
 *
 * A scene is a list of steps. Each step is a *diff* over the one before it:
 *
 *   { caption, add:[node…], remove:[id…], move:{id:{x,y}}, set:{id:{text?, kind?}}, edges:[edge…] }
 *
 * A node is  { id, x, y, w, h, text, kind }   (x,y is the centre; text may contain "\n").
 * An edge is  { id, from, to, label?, dashed? }   (from/to are node ids).
 * `edges`, when present, *replaces* the whole visible edge set; when omitted, edges are kept.
 *
 * Motion follows the reader's "reduce motion" setting: with it on, steps appear instantly and
 * nothing autoplays. Without JavaScript (or if Two.js fails) the page shows a plain step list.
 */
(function () {
  "use strict";

  var scenes = window.LRScenes || {};

  var REDUCED = false;
  try { REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) {}

  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
  var ARROW = 10;            // arrowhead length, in design units
  var DUR = 420;             // step transition, ms
  var STEP_MS = 3600;        // autoplay dwell per step, ms

  var PALETTE = {
    note:        { fill: "#eef2f7", stroke: "#94a3b8", text: "#0f172a" },
    description: { fill: "#fff7e6", stroke: "#f59e0b", text: "#3a2a00" },
    requirement: { fill: "#e7f1ff", stroke: "#3b82f6", text: "#0b2b52" },
    assembler:   { fill: "#e6fbf6", stroke: "#14b8a6", text: "#003b34" },
    piece:       { fill: "#e9f9ee", stroke: "#22c55e", text: "#06331a" },
    tool:        { fill: "#f3e8ff", stroke: "#a855f7", text: "#2c0a4d" },
    machine:     { fill: "#e8eaff", stroke: "#4f46e5", text: "#1b1a55" },
    ask:         { fill: "#fdecec", stroke: "#ef4444", text: "#5b0f0f" },
    muted:       { fill: "#f1f5f9", stroke: "#cbd5e1", text: "#334155" },
    // sober, unfilled shapes: white (no fill) with a black or blue outline and black text
    plain:       { fill: "#ffffff", stroke: "#111827", text: "#111827" },
    accent:      { fill: "#ffffff", stroke: "#1d4ed8", text: "#111827" }
  };
  var EDGE_COLOR = "#6b7280";

  function palette(kind) { return PALETTE[kind] || PALETTE.muted; }

  function resolvedBg() {
    try {
      var v = getComputedStyle(document.documentElement).getPropertyValue("--md-default-bg-color").trim();
      if (v) return v;
      var b = getComputedStyle(document.body).backgroundColor;
      if (b && b !== "rgba(0, 0, 0, 0)" && b !== "transparent") return b;
    } catch (e) {}
    return "#ffffff";
  }
  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }
  function clamp(i, n) { return i < 0 ? 0 : (i > n - 1 ? n - 1 : i); }
  function anchor(a, tx, ty) {
    var dx = tx - a.x, dy = ty - a.y;
    if (dx === 0 && dy === 0) return { x: a.x, y: a.y };
    var hw = a.w / 2, hh = a.h / 2;
    var sx = dx === 0 ? Infinity : hw / Math.abs(dx);
    var sy = dy === 0 ? Infinity : hh / Math.abs(dy);
    var s = Math.min(sx, sy);
    return { x: a.x + dx * s, y: a.y + dy * s };
  }

  /* --- one figure ------------------------------------------------------------------------- */

  function Figure(host, spec) {
    this.host = host;
    this.spec = spec;
    this.steps = spec.steps || [];
    this.index = 0;
    this.applied = -1;     // highest step whose diff has been applied
    this.playing = false;
    this.timer = 0;
    this.raf = 0;
    this.actors = [];

    this.defs = {};    // accumulated node definitions (source of truth for geometry + edges)
    this.nodes = {};   // id -> drawn node
    this.edges = {};   // id -> drawn edge
    this.labelBg = resolvedBg();
    this.edgeColor = spec.edge || EDGE_COLOR;  // a scene may set its own edge colour

    this._build();
    this.render(0, false);
    this._wire();
    if (host.dataset.autoplay === "true" && !REDUCED) this._autoplayWhenVisible();
  }

  Figure.prototype._build = function () {
    var spec = this.spec;
    var stage = document.createElement("div");
    stage.className = "lr-anim__stage";
    // Kept as a custom property (not an inline aspect-ratio) so fullscreen can override it.
    this.host.style.setProperty("--lr-anim-aspect", spec.width + " / " + spec.height);

    var bar = document.createElement("div");
    bar.className = "lr-anim__controls";
    bar.innerHTML =
      '<button class="lr-anim__btn" data-act="restart" aria-label="Restart" title="Restart">&#8634;</button>' +
      '<button class="lr-anim__btn" data-act="prev" aria-label="Previous step" title="Previous step">&lsaquo;</button>' +
      '<button class="lr-anim__btn lr-anim__btn--play" data-act="play" aria-label="Play" title="Play">&#9654; Play</button>' +
      '<button class="lr-anim__btn" data-act="next" aria-label="Next step" title="Next step">&rsaquo;</button>' +
      '<div class="lr-anim__dots" role="tablist" aria-label="Steps"></div>' +
      '<span class="lr-anim__counter" aria-hidden="true"></span>' +
      '<button class="lr-anim__btn lr-anim__btn--fs" data-act="fullscreen" ' +
        'aria-label="Fullscreen" title="Fullscreen (f)">&#9974; Fullscreen</button>';

    var caption = document.createElement("figcaption");
    caption.className = "lr-anim__caption";
    caption.setAttribute("aria-live", "polite");

    this.host.classList.add("lr-anim");
    this.host.appendChild(stage);
    this.host.appendChild(bar);
    this.host.appendChild(caption);

    this.stage = stage;
    this.bar = bar;
    this.caption = caption;
    this.playBtn = bar.querySelector('[data-act="play"]');
    this.counter = bar.querySelector(".lr-anim__counter");
    this.dots = bar.querySelector(".lr-anim__dots");

    var two = new Two({
      type: Two.Types.svg,
      width: spec.width,
      height: spec.height,
      autostart: false
    });
    two.appendTo(stage);
    var svg = stage.querySelector("svg");
    if (svg) {
      svg.setAttribute("viewBox", "0 0 " + spec.width + " " + spec.height);
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      svg.removeAttribute("width");
      svg.removeAttribute("height");
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", spec.title || "diagram");
    }
    this.two = two;

    for (var i = 0; i < this.steps.length; i++) {
      var dot = document.createElement("button");
      dot.className = "lr-anim__dot";
      dot.setAttribute("data-index", i);
      dot.setAttribute("aria-label", "Step " + (i + 1) + " of " + this.steps.length);
      var self = this;
      dot.addEventListener("click", (function (n) {
        return function () { self.pause(); self.render(n, true); };
      })(i));
      this.dots.appendChild(dot);
    }
  };

  Figure.prototype._wire = function () {
    var self = this;
    var fsBtn = this.bar.querySelector('[data-act="fullscreen"]');
    if (!(this.host.requestFullscreen || this.host.webkitRequestFullscreen || this.host.msRequestFullscreen)) {
      if (fsBtn) fsBtn.style.display = "none";
    }

    this.bar.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-act]");
      if (!btn) return;
      var act = btn.getAttribute("data-act");
      if (act === "restart") { self.pause(); self.render(0, true); }
      else if (act === "prev") { self.pause(); self.render(self.index - 1, true); }
      else if (act === "next") { self.pause(); self.render(self.index + 1, true); }
      else if (act === "play") { self.toggle(); }
      else if (act === "fullscreen") { self.toggleFullscreen(); }
    });

    var onFs = function () { self._syncFullscreen(); };
    document.addEventListener("fullscreenchange", onFs);
    document.addEventListener("webkitfullscreenchange", onFs);
    this.host.addEventListener("keydown", function (ev) {
      if ((ev.key === "f" || ev.key === "F") && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
        ev.preventDefault();
        self.toggleFullscreen();
      }
    });
    this._syncFullscreen();
  };

  Figure.prototype._fullscreenElement = function () {
    return document.fullscreenElement || document.webkitFullscreenElement ||
           document.msFullscreenElement || null;
  };

  Figure.prototype._isFullscreen = function () { return this._fullscreenElement() === this.host; };

  Figure.prototype.toggleFullscreen = function () {
    if (this._isFullscreen()) {
      var exit = document.exitFullscreen || document.webkitExitFullscreen || document.msExitFullscreen;
      if (exit) exit.call(document);
      return;
    }
    var req = this.host.requestFullscreen || this.host.webkitRequestFullscreen || this.host.msRequestFullscreen;
    if (req) {
      var p = req.call(this.host);
      if (p && typeof p.catch === "function") p.catch(function () {});
    }
  };

  Figure.prototype._syncFullscreen = function () {
    var on = this._isFullscreen();
    var b = this.bar.querySelector('[data-act="fullscreen"]');
    if (!b) return;
    b.innerHTML = on ? "\u26F6 Exit" : "\u26F6 Fullscreen";
    b.setAttribute("aria-label", on ? "Exit fullscreen" : "Fullscreen");
    b.setAttribute("title", on ? "Exit fullscreen (Esc)" : "Fullscreen (f)");
  };

  Figure.prototype._autoplayWhenVisible = function () {
    var self = this;
    if (!("IntersectionObserver" in window)) { this.play(); return; }
    var seen = false;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && !seen) { seen = true; self.play(); }
        else if (!en.isIntersecting && self.playing) { self.pause(); }
      });
    }, { threshold: 0.5 });
    io.observe(this.host);
  };

  /* --- the step engine --------------------------------------------------------------------- */

  Figure.prototype.render = function (index, animate) {
    index = clamp(index, this.steps.length);
    this.index = index;
    this._replay(index, animate);
    var step = this.steps[index];

    this.caption.innerHTML = step.caption || "";
    this.counter.textContent = (index + 1) + " / " + this.steps.length;
    var dots = this.dots.children;
    for (var i = 0; i < dots.length; i++) {
      if (i === index) dots[i].setAttribute("aria-current", "step");
      else dots[i].removeAttribute("aria-current");
    }
    this.bar.querySelector('[data-act="prev"]').disabled = index === 0;
    this.bar.querySelector('[data-act="next"]').disabled = index === this.steps.length - 1;

    this._pump();
  };

  /* Bring the drawing up to `target` by applying every diff from the last applied step on. Going
     backwards (or jumping a long way) rebuilds from the start; the final step animates, the ones
     passed through instantly. This is what lets the progress dots jump anywhere. */
  Figure.prototype._replay = function (target, animate) {
    if (target < this.applied) this._reset();
    while (this.applied < target) {
      this.applied++;
      this._applyStep(this.steps[this.applied], !!animate && this.applied === target);
    }
  };

  Figure.prototype._applyStep = function (step, animate) {
    var self = this;
    if (step.remove) step.remove.forEach(function (id) { self._wantGone(id, animate); });
    if (step.add) step.add.forEach(function (def) { self._wantNode(def, animate); });
    if (step.move) Object.keys(step.move).forEach(function (id) {
      var m = step.move[id];
      if (!self.defs[id]) return;
      self.defs[id].x = m.x; self.defs[id].y = m.y;
      self._wantNode(self.defs[id], animate);
    });
    if (step.set) Object.keys(step.set).forEach(function (id) {
      if (!self.defs[id]) return;
      var s = step.set[id];
      Object.keys(s).forEach(function (k) { self.defs[id][k] = s[k]; });
      self._wantNode(self.defs[id], animate);
    });
    if (step.edges) this._wantEdges(step.edges, animate);
  };

  Figure.prototype._reset = function () {
    var self = this;
    Object.keys(this.nodes).forEach(function (id) { self.two.remove(self.nodes[id].group); });
    Object.keys(this.edges).forEach(function (id) { self.two.remove(self.edges[id].group); });
    this.nodes = {};
    this.edges = {};
    this.defs = {};
    this.actors = [];
    this.applied = -1;
    if (this.raf) { cancelAnimationFrame(this.raf); this.raf = 0; }
  };

  Figure.prototype._wantNode = function (def, animate) {
    // Keep our own copy of the definition, so a later `set` never mutates the scene data itself.
    var current = this.defs[def.id];
    if (!current) {
      current = {};
      for (var k in def) current[k] = def[k];
      this.defs[def.id] = current;
    } else if (current !== def) {
      for (var k2 in def) current[k2] = def[k2];
    }

    var node = this.nodes[def.id];
    if (!node) {
      node = this._makeNode(current);
      this.nodes[current.id] = node;
      node.state = { x: current.x, y: current.y + 14, opacity: 0, scale: 0.97 };
      if (!animate || REDUCED) { node.state.x = current.x; node.state.y = current.y; node.state.opacity = 1; node.state.scale = 1; }
      node.apply();
      this._tween(node, { x: current.x, y: current.y, opacity: 1, scale: 1 }, animate);
      return;
    }
    if (current.kind !== node.renderedKind || current.text !== node.renderedText) this._restyleNode(node, current);
    node.def = current;
    node.leaving = false;
    this._tween(node, { x: current.x, y: current.y, opacity: 1, scale: 1 }, animate);
  };

  Figure.prototype._wantGone = function (id, animate) {
    var node = this.nodes[id];
    if (node) { node.leaving = true; this._tween(node, { opacity: 0, scale: 0.97 }, animate); }
    delete this.defs[id];
  };

  Figure.prototype._tween = function (actor, target, animate) {
    var to = {}, changed = false;
    Object.keys(target).forEach(function (k) {
      if (actor.state[k] !== target[k]) { to[k] = target[k]; changed = true; }
    });
    actor.anim = null;
    if (!changed) return;
    if (!animate || REDUCED) {
      Object.keys(to).forEach(function (k) { actor.state[k] = to[k]; });
      actor.apply();
      return;
    }
    var from = {};
    Object.keys(to).forEach(function (k) { from[k] = actor.state[k]; });
    actor.anim = { from: from, to: to, start: performance.now(), dur: DUR };
    if (this.actors.indexOf(actor) < 0) this.actors.push(actor);
  };

  Figure.prototype._pump = function () {
    var self = this;
    var busy = this.actors.some(function (a) { return a.anim; });
    if (!busy) { this.two.update(); this._settled(); return; }
    if (this.raf) return;
    var frame = function (now) {
      var moving = false;
      self.actors.forEach(function (a) {
        if (!a.anim) return;
        var t = Math.min(1, (now - a.anim.start) / a.anim.dur);
        var e = easeOutCubic(t);
        Object.keys(a.anim.to).forEach(function (k) {
          a.state[k] = a.anim.from[k] + (a.anim.to[k] - a.anim.from[k]) * e;
        });
        a.apply();
        if (t >= 1) a.anim = null; else moving = true;
      });
      self.actors = self.actors.filter(function (a) {
        if (!a.anim && a.leaving) { self._destroy(a); return false; }
        return !!a.anim;
      });
      self.two.update();
      if (moving) { self.raf = requestAnimationFrame(frame); }
      else { self.raf = 0; self._settled(); }
    };
    this.raf = requestAnimationFrame(frame);
  };

  Figure.prototype._settled = function () {
    if (!this.playing) return;
    var self = this;
    clearTimeout(this.timer);
    this.timer = setTimeout(function () {
      if (!self.playing) return;
      if (self.index >= self.steps.length - 1) { self.pause(); return; }
      self.render(self.index + 1, true);
    }, STEP_MS);
  };

  Figure.prototype.play = function () {
    if (this.playing) return;
    this.playing = true;
    this.playBtn.textContent = "\u275A\u275A Pause";
    if (this.index >= this.steps.length - 1) { this.render(0, true); return; }
    this._pump();
  };

  Figure.prototype.pause = function () {
    this.playing = false;
    clearTimeout(this.timer);
    if (this.playBtn) this.playBtn.textContent = "\u25B6 Play";
  };

  Figure.prototype.toggle = function () { if (this.playing) this.pause(); else this.play(); };

  /* --- drawing ----------------------------------------------------------------------------- */

  Figure.prototype._makeNode = function (def) {
    var pal = palette(def.kind);
    var g = new Two.Group();
    var rect = new Two.RoundedRectangle(0, 0, def.w, def.h, 10);
    rect.fill = pal.fill;
    rect.stroke = pal.stroke;
    rect.linewidth = 1.5;
    g.add(rect);
    var node = { id: def.id, def: def, group: g, rect: rect, texts: [], kind: "node",
                 renderedKind: def.kind, renderedText: def.text };
    node.apply = function () {
      g.translation.set(node.state.x, node.state.y);
      g.opacity = node.state.opacity;
      g.scale = node.state.scale;
    };
    this._addText(node, def);
    this.two.add(g);
    return node;
  };

  Figure.prototype._addText = function (node, def) {
    node.texts.forEach(function (t) { node.group.remove(t); });
    node.texts = [];
    var pal = palette(def.kind);
    var lines = String(def.text == null ? "" : def.text).split("\n");
    var lh = 16, dim = def.small ? 12.2 : 13.5;
    var start = -((lines.length - 1) * lh) / 2;
    for (var i = 0; i < lines.length; i++) {
      var t = new Two.Text(lines[i], 0, start + i * lh);
      t.family = FONT;
      t.size = i === 0 ? dim + 0.8 : dim;
      t.fill = pal.text;
      t.alignment = "center";
      t.baseline = "middle";
      node.group.add(t);
      node.texts.push(t);
    }
  };

  Figure.prototype._restyleNode = function (node, def) {
    var pal = palette(def.kind);
    node.rect.fill = pal.fill;
    node.rect.stroke = pal.stroke;
    this._addText(node, def);
    node.renderedKind = def.kind;
    node.renderedText = def.text;
  };

  Figure.prototype._destroy = function (actor) {
    if (actor.kind === "edge") {
      this.two.remove(actor.group);
      delete this.edges[actor.id];
    } else {
      this.two.remove(actor.group);
      delete this.nodes[actor.id];
    }
  };

  Figure.prototype._wantEdges = function (list, animate) {
    var self = this;
    var keep = {};
    list.forEach(function (e) { keep[e.id] = true; });
    Object.keys(this.edges).forEach(function (id) {
      if (keep[id]) return;
      var edge = self.edges[id];
      edge.leaving = true;
      self._tween(edge, { opacity: 0 }, animate);
      if (!edge.anim) self._destroy(edge);
    });
    list.forEach(function (e) { self._wantEdge(e, animate); });
  };

  Figure.prototype._wantEdge = function (e, animate) {
    var a = this.defs[e.from], b = this.defs[e.to];
    if (!a || !b) return;
    var edge = this.edges[e.id];
    if (!edge) {
      var g = new Two.Group();
      edge = { id: e.id, kind: "edge", group: g, state: { opacity: 0 }, def: e };
      edge.apply = function () { g.opacity = edge.state.opacity; };
      this.two.add(g);
      this.edges[e.id] = edge;
    }
    edge.def = e;
    edge.leaving = false;
    this._layoutEdge(edge, a, b, e);
    this._tween(edge, { opacity: 1 }, animate);
  };

  Figure.prototype._layoutEdge = function (edge, a, b, e) {
    var g = edge.group;
    while (g.children.length) g.remove(g.children[0]);

    var p1 = anchor(a, b.x, b.y);
    var p2 = anchor(b, a.x, a.y);
    var dx = p2.x - p1.x, dy = p2.y - p1.y;
    var len = Math.hypot(dx, dy) || 1;
    var ux = dx / len, uy = dy / len;
    var ex = p2.x, ey = p2.y;
    if (!e.dashed) { ex = p2.x - ux * ARROW; ey = p2.y - uy * ARROW; }

    var line = new Two.Path([new Two.Vector(p1.x, p1.y), new Two.Vector(ex, ey)], false, false);
    line.stroke = this.edgeColor;
    line.linewidth = 1.6;
    line.cap = "round";
    if (e.dashed) line.dashes = [6, 5];
    g.add(line);

    if (!e.dashed) {
      var bx = p1.x + ux * (len - ARROW), by = p1.y + uy * (len - ARROW);
      var nx = -uy, ny = ux, half = 5.5;
      var head = new Two.Path([
        new Two.Vector(p2.x, p2.y),
        new Two.Vector(bx + nx * half, by + ny * half),
        new Two.Vector(bx - nx * half, by - ny * half)
      ], true, false);
      head.fill = this.edgeColor;
      head.stroke = this.edgeColor;
      head.linewidth = 0.5;
      g.add(head);
    }

    if (e.label) {
      var mx = (p1.x + p2.x) / 2, my = (p1.y + p2.y) / 2;
      var wpx = Math.max(26, e.label.length * 6.3 + 10);
      var bg = new Two.RoundedRectangle(mx, my, wpx, 18, 5);
      bg.fill = this.labelBg;
      bg.stroke = this.labelBg;
      bg.linewidth = 0;
      g.add(bg);
      var lbl = new Two.Text(e.label, mx, my);
      lbl.family = FONT;
      lbl.size = 12;
      lbl.fill = this.edgeColor;
      lbl.alignment = "center";
      lbl.baseline = "middle";
      g.add(lbl);
    }
  };

  /* --- mount ------------------------------------------------------------------------------- */

  function fallback(host, spec) {
    var box = document.createElement("div");
    box.className = "lr-anim__fallback";
    var ol = document.createElement("ol");
    (spec.steps || []).forEach(function (s) {
      var li = document.createElement("li");
      li.textContent = String(s.caption || "").replace(/<[^>]+>/g, "");
      ol.appendChild(li);
    });
    box.appendChild(ol);
    host.appendChild(box);
  }

  function mount() {
    var hosts = document.querySelectorAll(".lr-anim[data-scene]");
    Array.prototype.forEach.call(hosts, function (host) {
      if (host.getAttribute("data-ready") === "true") return;
      var spec = scenes[host.getAttribute("data-scene")];
      if (!spec) return;
      host.setAttribute("data-ready", "true");
      try {
        if (typeof Two === "undefined") { fallback(host, spec); return; }
        var fig = new Figure(host, spec);
        if (window.LRAnimDebug && window.LRAnimDebug.figures) {
          window.LRAnimDebug.figures[host.getAttribute("data-scene")] = fig;
        }
      } catch (err) {
        if (window.console) console.error("lr-anim:", err);
        fallback(host, spec);
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();

  // Material's instant navigation swaps the page body; re-mount on each navigation.
  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(mount);
  }
})();
