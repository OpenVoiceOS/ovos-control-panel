/* ovos-control-panel — a page described in controlpanel.json, drawn here.
 *
 * The server checked the file and put it in the page (#cp-desc), or in a
 * step of the Setup guide (/api/setup/guide). Every
 * request names a part of the page (ref); the server decides which bus
 * message that is and what it may carry. Values from the skill are put on the
 * page as text, never as HTML. */
(function () {
  "use strict";
  // One described page, drawn into root. A described page's own document
  // draws itself (below); the Setup guide draws a page as one of its steps
  // (OvosWebUI.drawDescribed).
  function drawPage(root, page) {
    var el = OvosWebUI.el, esc = OvosWebUI.esc, say = OvosWebUI.say;
    var base = "/api/cp/" + encodeURIComponent(page.id);
    var EN = page.en || {};
    // The panel's own words, in English; their translations are the panel's.
    var COMMON = {
      "common.save": "Save", "common.delete": "Delete", "common.play": "Play", "common.stop": "Stop",
      "common.download": "Download", "common.upload": "Upload", "common.refresh": "Refresh",
      "common.job.details": "What it did", "common.search": "Search",
      "common.cancel": "Cancel", "common.rename": "Save name", "common.sure": "Are you sure?",
      "common.saved": "Saved.", "common.done": "Done.", "common.nomatch": "That did not match, so nothing was sent.", "common.loading": "Loading …",
      "common.newer": "This part of the page needs a newer control panel.",
      "common.name": "Name", "common.none": "Nothing here yet.", "common.password_set": "A password is set; leave empty to keep it.",
      "common.noanswer": "The skill or plugin did not answer. Is it running?",
      "common.needed": "Fill in: {fields}",
      "common.nofile": "The answer carried no file.",
      "common.noqr": "The answer carried no code to show.",
      "common.qr.here": "No camera? Open it here",
      "common.qr.copy": "Copy the link",
      "common.qr.copied": "Copied.",
      "common.upload.pick": "Choose a file first.",
      "common.upload.kind": "It can take: {accept}",
      "common.upload.big": "The file is larger than {mb} MB.",
      "common.upload.busy": "Sending …",
      "common.lock.pass": "Passphrase",
      "common.lock.optional": "Optional. With one, the file can only be opened with it – it is locked here in your browser, and the device never sees it.",
      "common.lock.required": "Needed. The file is locked here in your browser, and the device never sees it.",
      "common.lock.needed": "This needs a passphrase.",
      "common.lock.locking": "Locking the file …",
      "common.lock.locked": "Saved, locked with your passphrase. Without it, the file cannot be opened – not even by us.",
      "common.lock.ask": "This file is locked. Its passphrase:",
      "common.lock.wrong": "That passphrase does not open this file.",
      "common.lock.open": "Open",
      "common.all": "All",
      "common.advanced": "Advanced",
      "module.tts.title": "The voice",
      "module.stt.title": "Speech recognition",
      "module.ww.title": "The wake word",
      "module.ww.none": "No wake word uses this plugin yet. A wake word is added under hotwords in the configuration, on the Settings page.",
      "module.ww.inUse": "in use",
      "module.ww.use": "Use as the wake word",
      "module.active": "This is the one in use.",
      "module.fallback": "This is the fallback, used when the one in use fails.",
      "module.unused": "This is not in use.",
      "module.use": "Use this",
      "module.useFallback": "Use as fallback",
      "module.test": "Hear it",
      "module.test.sentence": "Hello, this is how I sound.",
      "provider.title": "The provider",
      "provider.on": "It is on: the assistant searches it when you ask for something to play.",
      "provider.off": "It is off: the assistant does not search it.",
      "provider.allOff": "All media providers are turned off in the OCP pipeline's configuration, so none is searched.",
      "provider.turnOn": "Turn on",
      "provider.turnOff": "Turn off",
      "provider.restart": "The assistant picks a change up when it starts again."
    };
    // What the server says, in the words of the page: its known answers have
    // keys here, and a skill may answer with a key of its own page.
    var SERVER = {
      "the skill or plugin did not answer; is it running?": "common.noanswer",
      "the answer carried no file": "common.nofile"
    };
    function why(e) {
      var m = e && e.message ? e.message : String(e);
      if (SERVER[m]) { return t(SERVER[m]); }
      if (EN[m]) { return t(m); }
      return m;
    }
    var params = {};

    function t(label) {
      if (!label) { return ""; }
      var key = typeof label === "string" ? label : label.key;
      var en = EN[key] || COMMON[key] || (typeof label === "object" && label.en) || key;
      return OvosWebUI.t(key, en);
    }
    function day(value, withTime) {
      try {
        var opts = {day: "numeric", month: "short", year: "numeric"};
        if (withTime) { opts.hour = "2-digit"; opts.minute = "2-digit"; }
        return new Date(value * 1000).toLocaleString(document.documentElement.lang || undefined, opts);
      } catch (e) { return ""; }
    }
    // a field of an answer, maybe nested ("ports.outputs")
    function get(data, path) {
      return String(path).split(".").reduce(function (d, k) { return d == null ? undefined : d[k]; }, data);
    }
    function truthy(v) { return Array.isArray(v) ? v.length > 0 : !!v; }
    // "{name}", "{saved:date}", and "{engine@midi.engine}": the value as a
    // label (midi.engine.fluidsynth); a list is joined with commas
    function fill(text, data) {
      return String(text).replace(/\{([a-z_][a-z0-9_.]*)(?::(date|time))?(?:@([A-Za-z0-9_.-]+))?\}/g,
        function (all, name, fmt, prefix) {
          var v = get(data, name);
          if (v === undefined || v === null) { return ""; }
          if (fmt) { return day(v, fmt === "time"); }
          if (prefix) {
            // a label per value; one that is not there shows nothing, and the
            // label may carry the answer's values ({ha_version})
            var key = prefix + "." + v, text = t(key);
            return text === key ? "" : fill(text, data);
          }
          return Array.isArray(v) ? v.join(", ") : String(v);
        });
    }
    function holds(when, data) {
      if (!when) { return true; }
      var not = when.charAt(0) === "!", v = truthy(get(data, not ? when.slice(1) : when));
      return not ? !v : v;
    }
    function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
    function post(path, body) {
      return OvosWebUI.api(base + path, {method: "POST", headers: {"Content-Type": "application/json"},
                                         body: JSON.stringify(body || {})});
    }
    function msgEl(card) {
      var m = document.createElement("div");
      m.className = "msg"; m.setAttribute("role", "status"); m.setAttribute("aria-live", "polite"); m.hidden = true;
      m.id = "cp-msg-" + Math.random().toString(36).slice(2);
      card.appendChild(m);
      return m.id;
    }
    function button(action, onClick) {
      var b = document.createElement("button");
      b.textContent = t(action.label);
      var danger = action.send && /delete|remove|forget|reset|wipe|erase/i.test(action.send);
      b.className = danger ? "danger" : (action.download || action.secondary ? "secondary" : "");
      b.addEventListener("click", onClick);
      return b;
    }
    function run(action, key, msg, after) {
      if (action.confirm_text) {
        // what cannot be undone: the reader types the word the label asks for
        var typed = window.prompt(t(action.confirm));
        if (typed === null) { return; }
        if (typed.trim() !== action.confirm_text) { say(msg, t("common.nomatch"), true); return; }
      } else if (action.confirm && !OvosWebUI.confirmed(t(action.confirm))) { return; }
      if (action.download) {
        var url = base + (action.privileged ? "/download-locked" : "/download") + "?ref="
          + encodeURIComponent(action.ref) + "&key=" + encodeURIComponent(key || "");
        if (action.lock) { lockedDownload(action, url, msg); return; }
        window.location.href = url;
        return;
      }
      // a button whose answer is an address to open (a login elsewhere, an
      // editor on another port): the window is opened now, on the tap, so no
      // popup blocker stops it, and goes there once the answer comes
      var win = action.open ? window.open("", "_blank") : null;
      post(action.install ? "/act-install" : action.privileged ? "/act" : "/act-open", {ref: action.ref, key: key, params: params})
        .then(function (r) {
          if (action.open) {
            var url = get(r, action.open);
            if (typeof url === "string" && /^https?:\/\//i.test(url)) {
              if (win) { win.opener = null; win.location.href = url; }
              else { openLink(msg, url, t(action.label)); return; }
            } else if (win) { win.close(); }
          }
          say(msg, t(action.done || "common.done"));
          if (after) { after(r); }
        })
        .catch(function (e) { if (win) { win.close(); } say(msg, why(e), true); });
    }
    // where the browser would not open a window: the address as a link to tap
    function openLink(msg, url, label) {
      var at = document.getElementById(msg);
      at.textContent = "";
      var a = document.createElement("a");
      a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer";
      a.textContent = label + " ↗";
      at.appendChild(a);
      at.className = "msg ok";
      at.hidden = false;
    }

    // ── a passphrase, asked on the page, under the button (never sent anywhere) ──
    function askPass(msg, hint, okLabel) {
      return new Promise(function (done) {
        var at = document.getElementById(msg);
        var box = document.createElement("div");
        box.className = "card cp-ask";
        var label = document.createElement("label");
        label.className = "field";
        var span = document.createElement("span");
        span.textContent = t("common.lock.pass");
        var input = document.createElement("input");
        input.type = "password";
        input.autocomplete = "new-password";
        label.appendChild(span); label.appendChild(input);
        box.appendChild(label);
        if (hint) { var p = document.createElement("p"); p.className = "hint"; p.textContent = t(hint); box.appendChild(p); }
        var row = document.createElement("div");
        row.className = "row";
        var ok = document.createElement("button");
        ok.textContent = t(okLabel);
        var no = document.createElement("button");
        no.className = "secondary";
        no.textContent = t("common.cancel");
        row.appendChild(ok); row.appendChild(no);
        box.appendChild(row);
        at.parentNode.insertBefore(box, at);
        var end = function (v) { box.remove(); done(v); };
        ok.addEventListener("click", function () { end(input.value); });
        no.addEventListener("click", function () { end(null); });
        input.addEventListener("keydown", function (e) { if (e.key === "Enter") { end(input.value); } });
        input.focus();
      });
    }
    // the locking code (static/locked.js), loaded the first time a page needs it
    function lockedLib() {
      if (window.OvosLocked) { return Promise.resolve(window.OvosLocked); }
      if (!lockedLib.loading) {
        lockedLib.loading = new Promise(function (ok, fail) {
          var s = document.createElement("script");
          s.src = "/static/locked.js";
          s.onload = function () { window.OvosLocked ? ok(window.OvosLocked) : fail(new Error("no locking code")); };
          s.onerror = function () { fail(new Error("no locking code")); };
          document.head.appendChild(s);
        });
      }
      return lockedLib.loading;
    }
    /** A download that may be locked: a passphrase first (needed or not), then the file, locked here. */
    function lockedDownload(action, url, msg) {
      askPass(msg, action.lock === "required" ? "common.lock.required" : "common.lock.optional", "common.download")
        .then(function (pass) {
          if (pass === null) { return; }
          if (!pass && action.lock === "required") { say(msg, t("common.lock.needed"), true); return; }
          if (!pass) { window.location.href = url; return; }
          say(msg, t("common.lock.locking"));
          return Promise.all([lockedLib(), fetch(url, {credentials: "same-origin"})]).then(function (got) {
            var L = got[0], r = got[1];
            if (!r.ok) {
              return r.json().catch(function () { return {}; }).then(function (b) {
                throw new Error(b.detail || r.statusText);
              });
            }
            var cd = r.headers.get("content-disposition") || "";
            var name = decodeURIComponent((/filename\*=UTF-8''([^;]+)/.exec(cd) || [])[1] || "")
              || (/filename="([^"]+)"/.exec(cd) || [])[1] || "download";
            var type = r.headers.get("content-type") || "";
            return r.arrayBuffer().then(function (bytes) { return L.lock(bytes, pass, name, type); })
              .then(function (text) {
                L.save(text, L.lockedName(name), "application/json");
                say(msg, t("common.lock.locked"));
              });
          });
        })
        .catch(function (e) { say(msg, why(e), true); });
    }

    // the QR library, loaded the first time a qr block needs it
    // (static/vendor/qrcode, MIT), from the panel's own origin
    function qrLib() {
      if (window.qrcode) { return Promise.resolve(window.qrcode); }
      if (!qrLib.loading) {
        qrLib.loading = new Promise(function (ok, fail) {
          var s = document.createElement("script");
          s.src = "/static/vendor/qrcode/qrcode.js";
          s.onload = function () { window.qrcode ? ok(window.qrcode) : fail(new Error("no QR library")); };
          s.onerror = function () { fail(new Error("no QR library")); };
          document.head.appendChild(s);
        });
      }
      return qrLib.loading;
    }
    // the code on a canvas, dark on light with a quiet zone, whatever the theme
    function drawQr(canvas, qrcode, value) {
      qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];
      var code = qrcode(0, "M");
      code.addData(value, "Byte");
      code.make();
      var n = code.getModuleCount(), quiet = 4, cell = Math.max(3, Math.floor(240 / (n + 2 * quiet)));
      var size = (n + 2 * quiet) * cell;
      canvas.width = size; canvas.height = size;
      var ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, size, size);
      ctx.fillStyle = "#000000";
      for (var y = 0; y < n; y++) {
        for (var x = 0; x < n; x++) {
          if (code.isDark(y, x)) { ctx.fillRect((x + quiet) * cell, (y + quiet) * cell, cell, cell); }
        }
      }
    }

    var refreshers = [];
    function section(block) {
      var card = document.createElement("section");
      card.className = "card";
      if (block.heading) {
        var h = document.createElement("h2");
        h.textContent = t(block.heading);
        card.appendChild(h);
      }
      return card;
    }

    // ── the blocks ───────────────────────────────────────────────────────────
    var draw = {
      text: function (block) {
        var p = document.createElement("p");
        p.className = "hint";
        if (block.text) { p.textContent = t(block.text); }
        if (block.link) {
          // a link under the text, opened beside the panel (checked http(s) by the panel)
          var a = document.createElement("a");
          a.href = block.link.url;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          a.textContent = t(block.link.label);
          p.appendChild(document.createElement("br"));
          p.appendChild(a);
        }
        if (!block.steps && !block.heading) { return p; }
        // with a heading it is a card of its own, like the other blocks
        var wrap = block.heading ? section(block) : document.createElement("div");
        if (!block.steps) { wrap.appendChild(p); return wrap; }
        if (block.text) { wrap.appendChild(p); }
        var ol = document.createElement("ol");
        ol.className = "cp-steps";
        block.steps.forEach(function (s) {
          var li = document.createElement("li");
          li.textContent = t(s);
          ol.appendChild(li);
        });
        wrap.appendChild(ol);
        return wrap;
      },
      unknown: function () {
        var p = document.createElement("p");
        p.className = "hint";
        p.textContent = t("common.newer");
        return p;
      },
      choice: function (block) {
        var wrap = document.createElement("div");
        wrap.className = "tabs";
        wrap.setAttribute("role", "group");
        params[block.param] = block.options[0].value;
        block.options.forEach(function (o, i) {
          var b = document.createElement("button");
          b.textContent = t(o.label);
          b.setAttribute("aria-pressed", i === 0 ? "true" : "false");
          b.addEventListener("click", function () {
            params[block.param] = o.value;
            wrap.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
            refreshers.forEach(function (f) { f(); });
          });
          wrap.appendChild(b);
        });
        return wrap;
      },
      status: function (block) {
        var card = section(block);
        var line = document.createElement("p");
        card.appendChild(line);
        var rows = document.createElement("dl");
        rows.className = "cp-rows";
        card.appendChild(rows);
        var row = document.createElement("div");
        row.className = "row";
        card.appendChild(row);
        var msg = msgEl(card);
        card.hidden = true;
        function load() {
          return post("/query", {ref: block.ref, params: params}).then(function (data) {
            card.hidden = !holds(block.show, data);
            line.hidden = !block.text;
            line.textContent = block.text ? fill(t(block.text), data) : "";
            rows.innerHTML = "";
            (block.rows || []).forEach(function (r) {
              if (!holds(r.when, data)) { return; }
              var dd = document.createElement("dd");
              var value = r.text ? fill(t(r.text), data) : fill(r.value, data);
              dd.textContent = value || (r.empty ? t(r.empty) : "");
              if (r.label) {
                var dt = document.createElement("dt");
                dt.textContent = t(r.label);
                rows.appendChild(dt);
              } else {
                dd.className = "cp-note";
              }
              rows.appendChild(dd);
            });
            row.innerHTML = "";
            (block.actions || []).forEach(function (a) {
              if (holds(a.when, data)) { row.appendChild(button(a, function () { run(a, null, msg, function () { load(); reloadAll(); }); })); }
            });
          }).catch(function (e) {
            // a status that is always there says why it is empty; one shown
            // only for a state (playing now) just stays away
            card.hidden = !!block.show;
            if (!block.show) { say(msg, why(e), true); }
          });
        }
        refreshers.push(load);
        load();
        if (block.refresh) { setInterval(load, block.refresh * 1000); }
        return card;
      },
      job: function (block) {
        // a long task and how far it is: running, with a bar and its last
        // lines; then how it went. Asked every second while it runs, and
        // every few seconds otherwise, so one started elsewhere shows too
        var card = section(block);
        card.classList.add("cp-job");
        var line = document.createElement("p");
        var bar = document.createElement("progress");
        bar.max = 100;
        var log = document.createElement("details");
        var summary = document.createElement("summary");
        summary.textContent = t("common.job.details");
        var pre = document.createElement("pre");
        log.appendChild(summary);
        log.appendChild(pre);
        card.appendChild(line);
        card.appendChild(bar);
        card.appendChild(log);
        card.hidden = true;
        var timer = null;
        function load() {
          clearTimeout(timer);
          return post("/query", {ref: block.ref, params: params}).then(function (data) {
            var state = (data && data.state) || "idle";
            var idle = state === "idle";
            card.hidden = idle && !block.empty;
            line.className = state === "failed" ? "bad" : (state === "done" ? "ok" : "");
            line.textContent = idle ? t(block.empty) : fill(t(data.text || ""), data);
            bar.hidden = state !== "running";
            if (typeof data.progress === "number") { bar.value = data.progress; } else { bar.removeAttribute("value"); }
            var lines = (data && data.lines) || [];
            log.hidden = !lines.length;
            pre.textContent = lines.join("\n");
            timer = setTimeout(load, state === "running" ? 1000 : 5000);
            if (state !== "running" && card.dataset.state === "running") { reloadAll(); }
            card.dataset.state = state;
          }).catch(function () {
            card.hidden = true;
            timer = setTimeout(load, 5000);
          });
        }
        refreshers.push(function () { if (card.dataset.state !== "running") { load(); } });
        load();
        return card;
      },
      qr: function (block) {
        // a button; the answer's field drawn as a QR code here – as a link
        // too only with "link": true – and gone again when it expires
        var card = section(block);
        if (block.text) {
          var intro = document.createElement("p");
          intro.textContent = t(block.text);
          card.appendChild(intro);
        }
        var row = document.createElement("div");
        row.className = "row";
        card.appendChild(row);
        var shown = document.createElement("div");
        shown.className = "cp-qr";
        shown.hidden = true;
        var canvas = document.createElement("canvas");
        canvas.setAttribute("role", "img");
        canvas.setAttribute("aria-label", t(block.action.label));
        shown.appendChild(canvas);
        var note = document.createElement("p");
        note.className = "hint";
        shown.appendChild(note);
        // "link": true – the same address to open here or copy, for a PC with no camera
        var here = document.createElement("p");
        here.className = "hint cp-qr-link";
        here.hidden = true;
        var open = document.createElement("a");
        open.target = "_blank";
        open.rel = "noopener";
        open.textContent = t("common.qr.here");
        var copy = document.createElement("button");
        copy.type = "button";
        copy.className = "linklike";
        copy.textContent = t("common.qr.copy");
        here.appendChild(open);
        here.appendChild(document.createTextNode(" · "));
        here.appendChild(copy);
        // only for "link": true – a page without it has one button, as before
        if (block.link) shown.appendChild(here);
        card.appendChild(shown);
        var msg = msgEl(card);
        var timer = null;
        function hide() { shown.hidden = true; if (timer) { clearTimeout(timer); timer = null; } }
        row.appendChild(button(block.action, function () {
          run(block.action, null, msg, function (answer) {
            var value = get(answer || {}, block.field);
            if (typeof value !== "string" || !value || value.length > 2000) {
              say(msg, t("common.noqr"), true);
              return;
            }
            qrLib().then(function (qrcode) {
              drawQr(canvas, qrcode, value);
              note.textContent = block.note ? fill(t(block.note), answer) : "";
              note.hidden = !block.note;
              here.hidden = !(block.link && /^https?:\/\//i.test(value));
              if (!here.hidden) {
                open.href = value;
                copy.textContent = t("common.qr.copy");
                copy.onclick = function () {
                  var done = function () { copy.textContent = t("common.qr.copied"); };
                  if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(value).then(done, function () { window.prompt(t("common.qr.copy"), value); });
                  } else { window.prompt(t("common.qr.copy"), value); }
                };
              }
              shown.hidden = false;
              var left = block.expires ? Number(get(answer, block.expires)) : 0;
              if (timer) { clearTimeout(timer); }
              timer = left > 0 ? setTimeout(hide, Math.min(left, 86400) * 1000) : null;
            }).catch(function (e) { say(msg, why(e), true); });
          });
        }));
        return card;
      },
      actions: function (block) {
        var card = section(block);
        var row = document.createElement("div");
        row.className = "row";
        card.appendChild(row);
        var msg = msgEl(card);
        block.actions.forEach(function (a) {
          row.appendChild(button(a, function () { run(a, null, msg, reloadAll); }));
        });
        return card;
      },
      list: function (block) {
        var holder = document.createElement("div");
        var msgCard = document.createElement("div");
        function rowFor(item) {
          var li = document.createElement("li");
          var key = item[block.key];
          var title = fill(block.title, item);
          if (block.rename && holds(block.rename.when, item)) {
            var r = document.createElement("span");
            r.className = "row";
            var input = document.createElement("input");
            input.type = "text"; input.maxLength = block.rename.max_length; input.value = item[block.rename.field] || title;
            input.setAttribute("aria-label", t("common.name"));
            r.appendChild(input);
            r.appendChild(button({label: block.rename.label || "common.rename", secondary: true}, function () {
              post(block.rename.privileged ? "/act" : "/act-open",
                   {ref: block.ref + ".rename", key: key, value: input.value.trim(), params: params})
                .then(function () { say(msgId, t("common.saved")); load(); })
                .catch(function (e) { say(msgId, why(e), true); });
            }));
            li.appendChild(r);
          } else {
            var name = document.createElement("span");
            name.className = "cp-title";
            name.textContent = title;
            li.appendChild(name);
          }
          if (block.text) {
            var text = document.createElement("span");
            text.className = "cp-text";
            text.textContent = fill(block.text, item);
            li.appendChild(text);
          }
          if (block.meta) {
            var meta = document.createElement("span");
            meta.className = "cp-meta";
            meta.textContent = fill(t(block.meta), item);
            li.appendChild(meta);
          }
          var acts = document.createElement("span");
          acts.className = "row";
          (block.actions || []).forEach(function (a) {
            if (holds(a.when, item)) { acts.appendChild(button(a, function () { run(a, key, msgId, function () { load(); reloadAll(); }); })); }
          });
          if (acts.children.length) { li.appendChild(acts); }
          // a picture from the page's own pictures folder, beside the row
          // (a row without one keeps the place, so the rows line up)
          if (block.picture) {
            var file = item[block.picture];
            var img = document.createElement(typeof file === "string"
              && /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/.test(file) ? "img" : "span");
            if (img.tagName === "IMG") {
              img.src = "/pages/" + encodeURIComponent(page.id) + "/" + encodeURIComponent(file);
              img.alt = "";
            }
            img.className = "cp-picture";
            var body = document.createElement("div");
            body.className = "cp-row-body";
            while (li.firstChild) { body.appendChild(li.firstChild); }
            li.className = "cp-with-picture";
            li.appendChild(img);
            li.appendChild(body);
          }
          return li;
        }
        function listCard(heading, items) {
          var card = section({heading: heading});
          var ul = document.createElement("ul");
          ul.className = "cp-list";
          if (!items.length) {
            var li = document.createElement("li");
            li.className = "empty";
            li.textContent = t(block.empty || "common.none");
            ul.appendChild(li);
          }
          items.forEach(function (item) { ul.appendChild(rowFor(item)); });
          card.appendChild(ul);
          return card;
        }
        var msgId;
        // a filter: the rows with one value of a field, chosen here (the
        // choice is kept while the list is read again)
        var chosen = "", choose = null, chooser = null;
        if (block.filter) {
          chooser = document.createElement("label");
          chooser.className = "cp-filter";
          chooser.textContent = t(block.filter.label) + " ";
          choose = document.createElement("select");
          chooser.appendChild(choose);
          choose.addEventListener("change", function () { chosen = choose.value; draw(lastItems); });
        }
        function fillChooser(items) {
          var seen = {};
          items.forEach(function (i) {
            var v = i[block.filter.by];
            if (v !== undefined && v !== null && v !== "") { seen[String(v)] = true; }
          });
          var values = Object.keys(seen).sort();
          if (chosen && !seen[chosen]) { chosen = ""; }
          choose.innerHTML = "";
          [""].concat(values).forEach(function (v) {
            var o = document.createElement("option");
            o.value = v;
            o.textContent = v || t(block.filter.all);
            if (v === chosen) { o.selected = true; }
            choose.appendChild(o);
          });
        }
        var lastItems = [];
        // a search box over the list ("search": true): the text goes with the
        // list's query as "search", and the rows are matched here as well
        var searched = "", searchBox = null, searchTimer = null;
        if (block.search) {
          searchBox = document.createElement("input");
          searchBox.type = "search";
          searchBox.className = "cp-search";
          searchBox.maxLength = 100;
          var hint = t((block.search && block.search.placeholder) || "common.search");
          searchBox.placeholder = hint;
          searchBox.setAttribute("aria-label", hint);
          searchBox.addEventListener("input", function () {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(function () { searched = searchBox.value.trim(); load(); }, 300);
          });
        }
        function matches(item) {
          if (!searched) { return true; }
          var q = searched.toLowerCase();
          return [fill(block.title, item), block.text ? fill(block.text, item) : ""].join(" ").toLowerCase().indexOf(q) >= 0;
        }
        function draw(all) {
          var items = (chosen ? all.filter(function (i) { return String(i[block.filter.by]) === chosen; }) : all).filter(matches);
          holder.innerHTML = "";
          holder.hidden = !!block.hide_empty && !all.length;
          if (chooser) { holder.appendChild(chooser); }
          if (block.split) {
            var no = items.filter(function (i) { return !i[block.split.by]; });
            var yes = items.filter(function (i) { return !!i[block.split.by]; });
            holder.appendChild(listCard(block.split["false"], no));
            if (yes.length) { holder.appendChild(listCard(block.split["true"], yes)); }
          } else {
            holder.appendChild(listCard(block.heading, items));
          }
          holder.appendChild(msgCard);
        }
        function load() {
          var asked = params;
          if (searched) { asked = Object.assign({}, params, {search: searched}); }
          return post("/query", {ref: block.ref, params: asked}).then(function (data) {
            // a list of text is rows with that text as their key
            lastItems = (get(data, block.items) || []).map(function (i) {
              if (typeof i !== "string") { return i; }
              var row = {};
              row[block.key] = i;
              return row;
            });
            if (choose) { fillChooser(lastItems); }
            draw(lastItems);
          }).catch(function (e) {
            // the list's own heading over what went wrong
            holder.innerHTML = "";
            var heading = block.heading || (block.split && block.split["false"]);
            var card = heading ? section({heading: heading}) : holder;
            card.appendChild(msgCard);
            if (card !== holder) { holder.appendChild(card); }
            say(msgId, why(e), true);
          });
        }
        msgId = msgEl(msgCard);
        holder.appendChild(msgCard);
        refreshers.push(load);
        load();
        if (block.refresh) { setInterval(load, block.refresh * 1000); }
        if (!searchBox) { return holder; }
        // the box stays put while the rows under it are drawn again, so typing goes on
        var wrap = document.createElement("div");
        wrap.className = "cp-searched";
        wrap.appendChild(searchBox);
        wrap.appendChild(holder);
        return wrap;
      },
      module: function (block) {
        // whether this plugin is the one in use, to make it so, and to hear it
        var card = section({heading: block.heading || ("module." + block.kind + ".title")});
        var line = document.createElement("p");
        card.appendChild(line);
        var row = document.createElement("div");
        row.className = "row";
        card.appendChild(row);
        var msg = msgEl(card);
        var ref = block.ref + ".module";
        function show(state) {
          if (block.kind === "ww") { return showWords(state); }
          line.textContent = t(state.active ? "module.active" : state.fallback ? "module.fallback" : "module.unused");
          row.innerHTML = "";
          if (!state.active) {
            row.appendChild(button({label: "module.use"}, function () { use("module"); }));
          }
          if (!state.active && !state.fallback) {
            row.appendChild(button({label: "module.useFallback", secondary: true}, function () { use("fallback_module"); }));
          }
          if (state.active && block.kind === "tts") {
            row.appendChild(button({label: "module.test", secondary: true}, function () {
              post("/module/test", {ref: ref, text: t("module.test.sentence"), lang: document.documentElement.lang || ""})
                .then(function () { say(msg, t("common.done")); })
                .catch(function (e) { say(msg, why(e), true); });
            }));
          }
        }
        // a wake word plugin: the words it hears, which is in use, and a
        // button to make one of them the wake word
        function showWords(state) {
          row.innerHTML = "";
          if (!state.words.length) { line.textContent = t("module.ww.none"); return; }
          line.textContent = t(state.active ? "module.active" : "module.unused");
          var list = document.createElement("ul");
          list.className = "plain";
          state.words.forEach(function (w) {
            var li = document.createElement("li");
            var name = document.createElement("strong");
            name.textContent = w.name;
            li.appendChild(name);
            li.appendChild(document.createTextNode(" "));
            if (w.active) {
              var badge = document.createElement("span");
              badge.className = "badge ready";
              badge.textContent = t("module.ww.inUse");
              li.appendChild(badge);
            } else {
              li.appendChild(button({label: "module.ww.use", secondary: true}, function () {
                post("/module", {ref: ref, as: "wake_word", word: w.name})
                  .then(function (next) { show(next); say(msg, t("common.done")); })
                  .catch(function (e) { say(msg, why(e), true); });
              }));
            }
            list.appendChild(li);
          });
          row.appendChild(list);
        }
        function use(role) {
          post("/module", {ref: ref, as: role})
            .then(function (state) { show(state); say(msg, t("common.done")); })
            .catch(function (e) { say(msg, why(e), true); });
        }
        function load() {
          return OvosWebUI.api(base + "/module?ref=" + encodeURIComponent(ref)).then(show)
            .catch(function (e) { say(msg, why(e), true); });
        }
        refreshers.push(load);
        load();
        return card;
      },
      provider: function (block) {
        // whether the assistant searches this media provider, and a switch
        var card = section({heading: block.heading || "provider.title"});
        var line = document.createElement("p");
        card.appendChild(line);
        var note = document.createElement("p");
        note.className = "hint";
        card.appendChild(note);
        var row = document.createElement("div");
        row.className = "row";
        card.appendChild(row);
        var msg = msgEl(card);
        var ref = block.ref + ".provider";
        function show(state) {
          line.textContent = t(state.enabled ? "provider.on" : "provider.off");
          note.textContent = state.all_off ? t("provider.allOff") : "";
          note.hidden = !state.all_off;
          row.innerHTML = "";
          row.appendChild(button({label: state.enabled ? "provider.turnOff" : "provider.turnOn",
                                  secondary: state.enabled}, function () {
            post("/provider", {ref: ref, enabled: !state.enabled})
              .then(function (next) { show(next); say(msg, t("provider.restart")); })
              .catch(function (e) { say(msg, why(e), true); });
          }));
        }
        function load() {
          return OvosWebUI.api(base + "/provider?ref=" + encodeURIComponent(ref)).then(show)
            .catch(function (e) { say(msg, why(e), true); });
        }
        refreshers.push(load);
        load();
        return card;
      },
      upload: function (block) {
        var card = section(block);
        var file = document.createElement("input");
        file.type = "file";
        file.accept = block.accept.join(",");
        var pick = document.createElement("label");
        pick.appendChild(file);
        card.appendChild(pick);
        var kinds = document.createElement("p");
        kinds.className = "hint";
        kinds.textContent = t("common.upload.kind").replace("{accept}", block.accept.join(", "));
        card.appendChild(kinds);
        var extra = null;
        if (block.field) {
          var label = document.createElement("label");
          label.textContent = t(block.field.label);
          extra = document.createElement("input");
          extra.type = "text";
          extra.maxLength = block.field.max_length;
          label.appendChild(extra);
          card.appendChild(label);
        }
        var row = document.createElement("div");
        row.className = "row";
        var send = document.createElement("button");
        send.textContent = t("common.upload");
        row.appendChild(send);
        card.appendChild(row);
        var msg = msgEl(card);
        send.addEventListener("click", function () {
          var f = file.files && file.files[0];
          if (!f) { say(msg, t("common.upload.pick"), true); return; }
          var dot = f.name.lastIndexOf(".");
          var ending = dot >= 0 ? f.name.slice(dot).toLowerCase() : "";
          if (block.accept.indexOf(ending) < 0) {
            say(msg, t("common.upload.kind").replace("{accept}", block.accept.join(", ")), true);
            return;
          }
          if (f.size > block.max_mb * 1024 * 1024) {
            say(msg, t("common.upload.big").replace("{mb}", block.max_mb), true);
            return;
          }
          send.disabled = true;
          // a locked file is opened here first: the passphrase never leaves the page
          var opened = !block.unlock || ending !== ".ovosbackup" ? Promise.resolve({file: f, name: f.name})
            : Promise.all([lockedLib(), f.text()]).then(function (got) {
              var L = got[0], locked = L.read(got[1]);
              if (!locked) { throw new Error(t("common.upload.kind").replace("{accept}", block.accept.join(", "))); }
              return askPass(msg, "common.lock.ask", "common.lock.open").then(function (pass) {
                if (!pass) { return null; }
                return L.unlock(locked, pass, f.name).then(function (o) {
                  return {file: new Blob([o.bytes], {type: o.type}), name: o.name};
                }, function () { throw new Error(t("common.lock.wrong")); });
              });
            });
          opened.then(function (got) {
            if (!got) { return; }
            var fd = new FormData();
            fd.append("ref", block.ref + ".upload");
            fd.append("file", got.file, got.name);
            if (extra) { fd.append(block.field.name, extra.value.trim()); }
            say(msg, t("common.upload.busy"));
            return OvosWebUI.api(base + "/upload", {method: "POST", body: fd})
            .then(function () {
              say(msg, t("common.done"));
              file.value = "";
              if (extra) { extra.value = ""; }
              reloadAll();
            });
          })
            .catch(function (e) { say(msg, why(e), true); })
            .then(function () { send.disabled = false; });
        });
        return card;
      },
      form: function (block) {
        var card = section(block);
        if (block.show) { card.hidden = true; }   // until its answer says so
        var inputs = {};
        block.fields.forEach(function (f) {
          var label = document.createElement("label");
          var span = document.createElement("span");
          span.textContent = t(f.label);
          var input;
          if (f.type === "checkbox") {
            label.className = "check";
            input = document.createElement("input");
            input.type = "checkbox";
            label.appendChild(input);
            label.appendChild(span);
          } else {
            label.appendChild(span);
            if (f.type === "select") {
              input = document.createElement("select");
              (f.options || []).forEach(function (o) {
                var opt = document.createElement("option");
                opt.value = o.value; opt.textContent = t(o.label);
                input.appendChild(opt);
              });
              if (f.voices) {
                // the plugin's own voices for the reader's language
                OvosWebUI.api(base + "/voices?ref=" + encodeURIComponent(block.ref + ".form") + "&field="
                  + encodeURIComponent(f.name) + "&lang=" + encodeURIComponent(document.documentElement.lang || "en"))
                  .then(function (data) {
                    (data.voices || []).forEach(function (o) {
                      var opt = document.createElement("option");
                      opt.value = o.value; opt.textContent = o.label;
                      input.appendChild(opt);
                    });
                    var want = input.dataset.want;
                    if (want && !Array.prototype.some.call(input.options, function (o) { return o.value === want; })) {
                      // a voice set by hand stays, even if the plugin does not list it
                      var own = document.createElement("option");
                      own.value = want; own.textContent = want;
                      input.appendChild(own);
                    }
                    if (want) { input.value = want; }
                  }).catch(function () { /* the fixed options stay */ });
              }
              if (f.options_from) {
                post("/options", {ref: block.ref + ".form", field: f.name}).then(function (data) {
                  var src = f.options_from;
                  (get(data, src.items) || []).forEach(function (o) {
                    var opt = document.createElement("option");
                    var plain = typeof o !== "object" || o === null;
                    opt.value = String(plain ? o : o[src.value]);
                    opt.textContent = String(plain ? o : o[src.label]);
                    input.appendChild(opt);
                  });
                  if (input.dataset.want) { input.value = input.dataset.want; }
                }).catch(function () { /* the fixed options stay */ });
              }
            } else if (f.type === "lines") {
              input = document.createElement("textarea");
              input.rows = 4; input.spellcheck = false;
            } else {
              input = document.createElement("input");
              input.type = {password: "password", number: "number", slider: "range", url: "url", time: "time"}[f.type] || "text";
              if (f.type === "password") { input.autocomplete = "new-password"; }
              ["min", "max", "step"].forEach(function (k) { if (f[k] !== undefined) { input[k] = f[k]; } });
              if (f.type === "text" || f.type === "password" || f.type === "url") { input.maxLength = f.max_length; }
              if (f.type === "url") { input.placeholder = "https://"; input.spellcheck = false; }
              if (f.required) { input.required = true; }
            }
            if (f.type === "slider") {
              // the value beside it: a percent for 0..1
              var wrap = document.createElement("span"), out = document.createElement("output");
              wrap.className = "cp-range";
              var show = function () {
                out.textContent = f.max === 1 && (f.min || 0) === 0 ? Math.round(input.value * 100) + " %" : input.value;
              };
              input.addEventListener("input", show);
              input.addEventListener("change", show);
              wrap.appendChild(input); wrap.appendChild(out);
              label.appendChild(wrap);
              input.cpShow = show;
            } else {
              label.appendChild(input);
            }
          }
          card.appendChild(label);
          var hint = null;
          if (f.hint) {
            hint = document.createElement("p");
            hint.className = "hint";
            hint.textContent = t(f.hint);
            card.appendChild(hint);
          }
          inputs[f.name] = {field: f, input: input, label: label, hint: hint};
        });
        // a field shown only for one value of another (the port, for "a MIDI port")
        function showFields() {
          Object.keys(inputs).forEach(function (name) {
            var f = inputs[name].field;
            if (!f.show_when || !inputs[f.show_when.field]) { return; }
            var other = inputs[f.show_when.field].input;
            var v = other.type === "checkbox" ? other.checked : other.value;
            inputs[name].label.hidden = String(v) !== String(f.show_when.value);
            if (inputs[name].hint) { inputs[name].hint.hidden = inputs[name].label.hidden; }
          });
        }
        Object.keys(inputs).forEach(function (name) {
          inputs[name].input.addEventListener("change", showFields);
        });
        var row = document.createElement("div");
        row.className = "row";
        var save = document.createElement("button");
        save.textContent = t(block.button || "common.save");
        row.appendChild(save);
        card.appendChild(row);
        var msg = msgEl(card);
        OvosWebUI.api(base + "/form?ref=" + encodeURIComponent(block.ref + ".form")).then(function (r) {
          var values = r.values || {};
          if (block.show) { card.hidden = r.shown === false; }
          Object.keys(inputs).forEach(function (name) {
            var f = inputs[name].field, input = inputs[name].input, v = values[name];
            if (v === undefined) { return; }
            if (f.type === "checkbox") { input.checked = "on" in f ? !same(v, f.off) : !!v; }
            else if (f.type === "password") { input.placeholder = v.set ? t("common.password_set") : ""; inputs[name].set = !!v.set; }
            else if (f.type === "lines") { input.value = (Array.isArray(v) ? v : (v ? [String(v)] : [])).join("\n"); }
            else {
              if (f.voices && input.tagName === "SELECT" && v !== "" &&
                  !Array.prototype.some.call(input.options, function (o) { return o.value === String(v); })) {
                var own = document.createElement("option");
                own.value = String(v); own.textContent = String(v);
                input.appendChild(own);
              }
              input.value = v; input.dataset.want = v;
            }
            if (input.cpShow) { input.cpShow(); }
          });
          showFields();
        }).catch(function (e) { say(msg, why(e), true); });
        save.addEventListener("click", function () {
          var values = {};
          Object.keys(inputs).forEach(function (name) {
            var f = inputs[name].field, input = inputs[name].input;
            if (f.type === "checkbox") { values[name] = input.checked; }
            else if (f.type === "number" || f.type === "slider") { if (input.value !== "") { values[name] = Number(input.value); } }
            else if (f.type === "lines") { values[name] = input.value.split("\n").map(function (s) { return s.trim(); }).filter(Boolean); }
            else if (f.type === "password") { if (input.value) { values[name] = input.value; } }
            else { values[name] = input.value; }
          });
          var lacking = Object.keys(inputs).filter(function (name) {
            var i = inputs[name];
            var v = values[name];
            var empty = v === undefined || v === "" || v === null || (Array.isArray(v) && !v.length);
            return i.field.required && !i.set && !i.label.hidden && empty;
          }).map(function (name) { return t(inputs[name].field.label); });
          if (lacking.length) { say(msg, t("common.needed").replace("{fields}", lacking.join(", ")), true); return; }
          post("/form", {ref: block.ref + ".form", values: values})
            .then(function () { say(msg, t("common.saved")); reloadAll(); })
            .catch(function (e) { say(msg, why(e), true); });
        });
        return card;
      }
    };

    function reloadAll() { refreshers.forEach(function (f) { f(); }); }

    // the simple part on top; the blocks a page marks "advanced" folded
    // away together under Advanced at its foot
    var advanced = null;
    page.blocks.forEach(function (block) {
      var made = (draw[block.type] || draw.unknown)(block);
      if (!made) { return; }
      if (!block.advanced) { root.appendChild(made); return; }
      if (!advanced) {
        advanced = document.createElement("details");
        advanced.className = "cp-advanced";
        var summary = document.createElement("summary");
        summary.textContent = t("common.advanced");
        advanced.appendChild(summary);
      }
      advanced.appendChild(made);
    });
    if (advanced) { root.appendChild(advanced); }
  }

  OvosWebUI.drawDescribed = drawPage;
  // a described page's own document: the server put the page in #cp-desc
  var node = document.getElementById("cp-desc");
  if (node) {
    OvosWebUI.ready(function () {
      var root = document.getElementById("cp-page");
      if (root) { drawPage(root, JSON.parse(node.textContent)); }
    });
  }
})();
