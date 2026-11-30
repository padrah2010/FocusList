/* Game design only: sounds, confetti, and animated numbers.
   The plain design never loads this file.

   Sounds are made in the browser with the Web Audio API, so there are no
   audio files to download or license. They play when you add or finish a
   task, finish a quest, clear the day, earn a badge, level up, buy
   something, open a mystery box, or get a reminder. The mute button (or M)
   turns all of them off. The choice is remembered on this computer. */

(function () {
  "use strict";

  if (!document.body.classList.contains("game")) { return; }

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Sound ---------- */

  var SOUNDS = {
    complete: [[523, 0.09], [784, 0.16]],
    quest: [[659, 0.08], [784, 0.08], [988, 0.18]],
    cleared: [[523, 0.08], [659, 0.08], [784, 0.08], [1046, 0.24]],
    badge: [[784, 0.08], [988, 0.08], [1175, 0.08], [1568, 0.3]],
    level: [[523, 0.1], [659, 0.1], [784, 0.1], [1046, 0.12], [784, 0.08], [1046, 0.36]],
    buy: [[1318, 0.06], [1568, 0.14]],
    add: [[880, 0.06], [1175, 0.1]],
    box: [[392, 0.07], [523, 0.07], [659, 0.07], [784, 0.07], [1046, 0.07], [1318, 0.28]],
    reminder: [[988, 0.12], [740, 0.12], [988, 0.2]],
    tick: [[1800, 0.025]]
  };

  var audio = null;

  function muted() {
    try { return window.localStorage.getItem("focuslist-muted") === "1"; }
    catch (error) { return false; }
  }

  function play(kind) {
    var steps = SOUNDS[kind];
    var Context = window.AudioContext || window.webkitAudioContext;
    if (!steps || !Context || muted()) { return Promise.resolve(false); }
    // Before the first tap or key press, browsers keep sound blocked. Wait for it.
    if (navigator.userActivation && !navigator.userActivation.hasBeenActive) { return Promise.resolve(false); }
    audio = audio || new Context();
    // Browsers may block sound until the person has tapped the page.
    return audio.resume().then(function () {
      if (audio.state !== "running") { return false; }
      var time = audio.currentTime + 0.02;
      steps.forEach(function (step) {
        var osc = audio.createOscillator();
        var gain = audio.createGain();
        osc.type = "triangle";
        osc.frequency.value = step[0];
        gain.gain.setValueAtTime(0.0001, time);
        gain.gain.exponentialRampToValueAtTime(0.09, time + 0.015);
        gain.gain.exponentialRampToValueAtTime(0.0001, time + step[1]);
        osc.connect(gain);
        gain.connect(audio.destination);
        osc.start(time);
        osc.stop(time + step[1] + 0.02);
        time += step[1] * 0.9;
      });
      return true;
    }).catch(function () { return false; });
  }

  function paintMute() {
    var button = document.getElementById("mute");
    if (!button) { return; }
    var off = muted();
    button.setAttribute("aria-pressed", off ? "true" : "false");
    button.title = off ? "Sound effects off · click or press M to turn on" : "Sound effects on · click or press M to mute";
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest("#mute");
    if (!button) { return; }
    try { window.localStorage.setItem("focuslist-muted", muted() ? "0" : "1"); } catch (error) { /* ignore */ }
    paintMute();
    if (muted()) {
      window.focusToast("Sound effects off. Rewards, reminders, and the shop are silent now.");
    } else {
      window.focusToast("Sound effects on. You will hear a chime for finished tasks, quests, level-ups, the shop, and reminders.");
      play("complete");
    }
  });

  // A sound waiting from the last page, for when the browser needs a tap first.
  var waiting = "";
  function playWaiting() {
    if (!waiting) { return; }
    var kind = waiting;
    waiting = "";
    play(kind);
  }
  document.addEventListener("pointerdown", playWaiting);
  document.addEventListener("keydown", playWaiting);

  /* ---------- Confetti ---------- */

  function confetti(amount) {
    if (reduceMotion) { return; }
    var canvas = document.createElement("canvas");
    canvas.className = "confetti";
    var ratio = window.devicePixelRatio || 1;
    canvas.width = window.innerWidth * ratio;
    canvas.height = window.innerHeight * ratio;
    document.body.appendChild(canvas);
    var ctx = canvas.getContext("2d");
    ctx.scale(ratio, ratio);
    var colours = ["#ffc83d", "#3ddc97", "#9d8cff", "#ff7cd1", "#4fc3ff", "#ffffff"];
    var pieces = [];
    for (var i = 0; i < amount; i += 1) {
      pieces.push({
        x: window.innerWidth / 2 + (Math.random() - 0.5) * 160,
        y: window.innerHeight * 0.35,
        vx: (Math.random() - 0.5) * 14,
        vy: -Math.random() * 13 - 4,
        size: 5 + Math.random() * 6,
        spin: Math.random() * Math.PI,
        turn: (Math.random() - 0.5) * 0.3,
        colour: colours[i % colours.length]
      });
    }
    var started = performance.now();
    function frame(now) {
      var age = now - started;
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
      pieces.forEach(function (p) {
        p.vy += 0.38;
        p.vx *= 0.99;
        p.x += p.vx;
        p.y += p.vy;
        p.spin += p.turn;
        ctx.save();
        ctx.globalAlpha = Math.max(0, 1 - age / 2200);
        ctx.translate(p.x, p.y);
        ctx.rotate(p.spin);
        ctx.fillStyle = p.colour;
        ctx.fillRect(-p.size / 2, -p.size / 3, p.size, p.size * 0.6);
        ctx.restore();
      });
      if (age < 2200) { window.requestAnimationFrame(frame); }
      else { canvas.remove(); }
    }
    window.requestAnimationFrame(frame);
  }

  /* ---------- Animated numbers and bars ---------- */

  function countTo(node, from, to) {
    if (reduceMotion || from === to) { node.textContent = String(to); return; }
    var start = performance.now();
    var length = 600;
    function step(now) {
      var t = Math.min(1, (now - start) / length);
      var eased = 1 - Math.pow(1 - t, 3);
      node.textContent = String(Math.round(from + (to - from) * eased));
      if (t < 1) { window.requestAnimationFrame(step); }
    }
    window.requestAnimationFrame(step);
    node.classList.remove("bump");
    void node.offsetWidth;
    node.classList.add("bump");
  }

  function floatChip(anchor, text, minus) {
    if (reduceMotion) { return; }
    var box = anchor.getBoundingClientRect();
    if (!box.width) { return; }
    var chip = document.createElement("span");
    chip.className = "float-chip" + (minus ? " minus" : "");
    chip.textContent = text;
    chip.style.left = box.left + box.width / 2 - 14 + "px";
    chip.style.top = box.top + box.height + 2 + "px";
    document.body.appendChild(chip);
    window.setTimeout(function () { chip.remove(); }, 1300);
  }

  function animateChanges(before) {
    if (!before) { return; }
    document.querySelectorAll("[data-count]").forEach(function (node) {
      var key = node.dataset.count;
      if (!(key in before.counts)) { return; }
      var to = Number(node.textContent.replace(/[^\d-]/g, "")) || 0;
      var from = before.counts[key];
      if (from === to) { return; }
      countTo(node, from, to);
      if (node.hasAttribute("data-float")) {
        var gap = to - from;
        floatChip(node, (gap > 0 ? "+" : "−") + Math.abs(gap) + " 🪙", gap < 0);
      }
    });
    document.querySelectorAll("[data-bar] > span").forEach(function (fill) {
      var key = fill.parentNode.dataset.bar;
      var old = before.bars[key];
      var target = fill.style.width;
      if (!old || old === target || reduceMotion) { return; }
      fill.style.transition = "none";
      fill.style.width = old;
      void fill.offsetWidth;
      fill.style.transition = "";
      fill.style.width = target;
    });
  }

  /* ---------- After each page load ---------- */

  document.addEventListener("focuslist:load", function (event) {
    // A crate overlay left open by the last page no longer exists.
    document.documentElement.classList.remove("has-overlay");
    paintMute();
    animateChanges(event.detail && event.detail.before);

    var kind = document.body.dataset.sound;
    document.body.dataset.sound = "";
    var crate = document.querySelector(".box-reveal[data-reveal]");
    if (kind && !crate) { play(kind).then(function (played) { if (!played) { waiting = kind; } }); }

    // A crate that was just opened: play the opening, then celebrate. Rarer prizes get more confetti.
    var reveal = document.querySelector(".box-reveal[data-reveal]");
    if (reveal) {
      var rarity = reveal.dataset.reveal;
      reveal.removeAttribute("data-reveal");
      openCrate(reveal, function () {
        if (kind) { play(kind); }
        confetti({ common: 40, rare: 90, epic: 160, legendary: 280, mythic: 340 }[rarity] || 40);
      });
      return;
    }
    if (kind === "level") { confetti(220); }
    else if (kind === "badge" || kind === "cleared") { confetti(140); }
    else if (kind === "quest") { confetti(70); }
  });

  document.addEventListener("focuslist:reminder", function () { play("reminder"); });

  /* ---------- Crate opening ---------- */

  // The opening fills the screen, one phase at a time:
  //   spin      the strip slides left and slows so the prize tile stops under
  //             the marker, a little off-centre so every opening looks different.
  //             A tick plays each time a tile passes the marker.
  //   landed    the prize tile glows and the others dim.
  //   open      the crate drops in, in the prize's rarity colour, and shakes.
  //   burst     the lid flies off in a flash.
  //   revealed  the prize appears. Continue or Esc puts it back in the page.
  // Skip jumps straight to the prize.
  var SPIN_MS = 6500;
  var PHASES = ["phase-spin", "phase-landed", "phase-open", "phase-burst", "phase-revealed"];

  function openCrate(reveal, done) {
    var box = reveal.querySelector("[data-case]");
    var strip = box && box.querySelector(".case-strip");
    var tiles = strip ? strip.children : [];
    var win = box ? Number(box.dataset.win) : -1;
    if (!strip || !tiles[win] || reduceMotion) { done(); return; }

    var timers = [];
    var finished = false;
    function phase(name) {
      PHASES.forEach(function (each) { reveal.classList.remove(each); });
      if (name) { reveal.classList.add(name); }
    }
    function later(ms, action) { timers.push(window.setTimeout(action, ms)); }

    function showPrize() {
      if (finished) { return; }
      finished = true;
      timers.forEach(window.clearTimeout);
      tiles[win].classList.add("is-win");
      phase("phase-revealed");
      var button = reveal.querySelector(".case-close");
      if (button) { button.focus({ preventScroll: true }); }
      done();
    }
    function close() {
      phase("");
      reveal.classList.remove("is-overlay");
      document.documentElement.classList.remove("has-overlay");
      document.removeEventListener("keydown", onKey);
      reveal.scrollIntoView({ block: "nearest" });
    }
    function onKey(event) {
      if (event.key !== "Escape") { return; }
      if (finished) { close(); } else { showPrize(); }
    }

    reveal.classList.add("is-overlay");
    document.documentElement.classList.add("has-overlay");
    document.addEventListener("keydown", onKey);
    reveal.querySelector(".case-close").addEventListener("click", close);
    box.querySelector(".case-skip").addEventListener("click", showPrize);
    phase("phase-spin");

    // Measured after the overlay opens, so the strip has its full width.
    var windowBox = box.querySelector(".case-window");
    var step = tiles[1].offsetLeft - tiles[0].offsetLeft;
    var width = tiles[0].offsetWidth;
    var jitter = (Math.random() - 0.5) * width * 0.7;
    var target = tiles[win].offsetLeft + width / 2 + jitter - windowBox.clientWidth / 2;
    strip.style.transition = "none";
    strip.style.transform = "translateX(0)";
    void strip.offsetWidth;
    strip.style.transition = "transform " + SPIN_MS + "ms cubic-bezier(0.06, 0.72, 0.12, 1)";
    strip.style.transform = "translateX(" + (-target) + "px)";

    var lastTile = -1;
    function watch() {
      if (!reveal.classList.contains("phase-spin")) { return; }
      var matrix = window.getComputedStyle(strip).transform;
      var x = matrix && matrix !== "none" ? -Number(matrix.split(",")[4]) : 0;
      var under = Math.floor((x + windowBox.clientWidth / 2) / step);
      if (under !== lastTile) { lastTile = under; play("tick"); }
      window.requestAnimationFrame(watch);
    }
    window.requestAnimationFrame(watch);

    function land() {
      if (finished || !reveal.classList.contains("phase-spin")) { return; }
      tiles[win].classList.add("is-win");
      phase("phase-landed");
      later(1000, function () { phase("phase-open"); });
      [1500, 1750, 1950, 2100, 2220].forEach(function (ms) { later(ms, function () { play("tick"); }); });
      later(2400, function () { phase("phase-burst"); play("add"); });
      later(2950, showPrize);
    }
    strip.addEventListener("transitionend", land, { once: true });
    later(SPIN_MS + 400, land);
  }

  /* ---------- Banner studio ---------- */

  // Tabs: Wallpapers, Titles, Badges. The open tab is remembered for this
  // visit, so equipping something (which reloads the page) keeps you there.
  var STUDIO_TAB = "focuslist-studio-tab";

  function pickStudioTab(name) {
    var tabs = document.querySelectorAll("[data-studio-tab]");
    if (!tabs.length) { return; }
    if (!document.querySelector('[data-studio-panel="' + name + '"]')) { name = "walls"; }
    tabs.forEach(function (tab) { tab.setAttribute("aria-selected", tab.dataset.studioTab === name ? "true" : "false"); });
    document.querySelectorAll("[data-studio-panel]").forEach(function (panel) {
      panel.classList.toggle("is-active", panel.dataset.studioPanel === name);
    });
    try { window.sessionStorage.setItem(STUDIO_TAB, name); } catch (error) { /* ignore */ }
  }

  document.addEventListener("click", function (event) {
    var tab = event.target.closest && event.target.closest("[data-studio-tab]");
    if (tab) { pickStudioTab(tab.dataset.studioTab); }
  });

  // Live preview. Pointing at (or tabbing to) a wallpaper or title shows it on
  // the banner. Clicking a locked one keeps it there with how to unlock it.
  // Clicking an owned one equips it: its radio button saves the form.
  var heldPreview = null;

  function paintStudio(tile) {
    var stage = document.getElementById("banner-preview");
    var card = stage && stage.querySelector(".banner");
    if (!card) { return; }
    var look = {
      key: stage.dataset.key, rarity: stage.dataset.rarity, name: stage.dataset.name,
      title: stage.dataset.title, titleRarity: stage.dataset.titleRarity
    };
    if (tile && tile.dataset.preview === "banner") {
      look.key = tile.dataset.key; look.rarity = tile.dataset.rarity; look.name = tile.dataset.name;
    } else if (tile && tile.dataset.preview === "title") {
      look.title = tile.dataset.name; look.titleRarity = tile.dataset.rarity;
    }
    card.className = "banner banner-" + look.key + " banner-lg card-" + look.rarity;
    var title = card.querySelector(".banner-title");
    if (title) {
      title.textContent = look.title;
      title.className = "banner-title" + (look.titleRarity ? " title-" + look.titleRarity : "");
    }
    var locked = tile && !tile.dataset.owned;
    stage.classList.toggle("is-trying", Boolean(tile) && !locked);
    stage.classList.toggle("is-locked-preview", Boolean(locked));
    var status = stage.querySelector("[data-status]");
    if (!status) { return; }
    if (!tile) { status.textContent = "Equipped · " + look.name + " wallpaper · " + look.title; }
    else if (locked) { status.textContent = "Preview · " + tile.dataset.name + " is locked: " + tile.dataset.how; }
    else { status.textContent = "Trying on · " + tile.dataset.name + " · click to equip"; }
  }

  function studioTile(node) { return node && node.closest ? node.closest("[data-preview]") : null; }

  document.addEventListener("mouseover", function (event) {
    var tile = studioTile(event.target);
    if (tile) { paintStudio(tile); }
  });
  document.addEventListener("mouseout", function (event) {
    if (studioTile(event.target) && !studioTile(event.relatedTarget)) { paintStudio(heldPreview); }
  });
  document.addEventListener("focusin", function (event) {
    var tile = studioTile(event.target);
    if (tile) { paintStudio(tile); }
  });
  document.addEventListener("click", function (event) {
    var tile = studioTile(event.target);
    if (!tile) { return; }
    heldPreview = tile.dataset.owned ? null : tile;
    paintStudio(tile);
  });

  // At most three pinned badges. Stop a fourth before the form saves.
  // Capture phase, so this runs before app.js sends the form.
  document.addEventListener("change", function (event) {
    var box = event.target;
    var grid = box.closest && box.closest("[data-max-pins]");
    if (!grid || !box.checked) { return; }
    var max = Number(grid.dataset.maxPins) || 3;
    if (grid.querySelectorAll("input:checked").length > max) {
      box.checked = false;
      event.stopPropagation();
      window.focusToast("Only " + max + " badges fit on your banner. Unpin one first.", "error");
    }
  }, true);

  document.addEventListener("focuslist:load", function () {
    heldPreview = null;
    if (!document.querySelector("[data-studio-tab]")) { return; }
    var saved = null;
    try { saved = window.sessionStorage.getItem(STUDIO_TAB); } catch (error) { /* ignore */ }
    pickStudioTab(saved || "walls");
  });

  /* ---------- Collection: binder filter ---------- */

  // All, Owned, Not yet, Banners, Titles. Without JavaScript every card shows.
  document.addEventListener("click", function (event) {
    var chip = event.target.closest && event.target.closest("[data-filter]");
    var section = chip && chip.closest("section");
    var list = section && section.querySelector("[data-filter-list]");
    if (!list) { return; }
    var want = chip.dataset.filter;
    section.querySelectorAll("[data-filter]").forEach(function (each) {
      each.setAttribute("aria-pressed", each === chip ? "true" : "false");
    });
    var shown = 0;
    Array.prototype.forEach.call(list.children, function (slot) {
      var match = want === "all" || slot.dataset.kind === want || slot.dataset.owned === want;
      slot.hidden = !match;
      if (match) { shown += 1; }
    });
    var empty = section.querySelector(".filter-empty");
    if (empty) { empty.hidden = shown > 0; }
  });

  /* ---------- Trophy road: league tabs ---------- */

  // Each league in the strip is a link, so it works without JavaScript.
  // With it, the divisions panel swaps in place without reloading the page.
  // Capture phase, so this runs before app.js turns the link into a page swap.
  document.addEventListener("click", function (event) {
    var step = event.target.closest && event.target.closest("[data-league]");
    if (!step || event.button !== 0 || event.metaKey || event.ctrlKey) { return; }
    var panel = document.querySelector('[data-league-panel="' + step.dataset.league + '"]');
    if (!panel) { return; }
    event.preventDefault();
    document.querySelectorAll("[data-league]").forEach(function (node) { node.removeAttribute("aria-current"); });
    step.setAttribute("aria-current", "true");
    document.querySelectorAll("[data-league-panel]").forEach(function (node) { node.hidden = node !== panel; });
    window.history.replaceState(window.history.state, "", step.href);
  }, true);

  /* ---------- Pages for long lists ---------- */

  // <ol data-pager="5"> shows five rows at a time with Previous / Next.
  function pageList(list) {
    var size = Number(list.dataset.pager) || 5;
    var rows = Array.prototype.slice.call(list.children);
    var pages = Math.ceil(rows.length / size);
    if (pages < 2 || list.dataset.paged) { return; }
    list.dataset.paged = "1";
    var nav = document.createElement("nav");
    nav.className = "pager";
    nav.setAttribute("aria-label", "Pages");
    nav.innerHTML = '<button type="button" class="button ghost small" data-step="-1">Previous</button>' +
      '<span aria-live="polite"></span>' +
      '<button type="button" class="button ghost small" data-step="1">Next</button>';
    list.after(nav);
    var current = 0;
    function show(page) {
      current = Math.max(0, Math.min(pages - 1, page));
      rows.forEach(function (row, index) {
        row.classList.toggle("is-paged-out", Math.floor(index / size) !== current);
      });
      nav.querySelector("span").textContent = "Page " + (current + 1) + " of " + pages;
      nav.querySelector('[data-step="-1"]').disabled = current === 0;
      nav.querySelector('[data-step="1"]').disabled = current === pages - 1;
    }
    nav.addEventListener("click", function (event) {
      var button = event.target.closest("[data-step]");
      if (button) { show(current + Number(button.dataset.step)); }
    });
    // Start on the page with your own row.
    var mine = rows.findIndex(function (row) { return row.classList.contains("is-me"); });
    show(mine >= 0 ? Math.floor(mine / size) : 0);
  }

  document.addEventListener("focuslist:load", function () {
    document.querySelectorAll("[data-pager]").forEach(pageList);
  });

  /* ---------- Holo trading cards ---------- */

  // Tilt and move the shine on rare cards with the pointer, like a foil card in the hand.
  document.addEventListener("pointermove", function (event) {
    if (reduceMotion) { return; }
    var card = event.target.closest && event.target.closest(".tcard:not(.is-missing)");
    if (!card) { return; }
    var box = card.getBoundingClientRect();
    var px = (event.clientX - box.left) / box.width;
    var py = (event.clientY - box.top) / box.height;
    card.style.setProperty("--mx", Math.round(px * 100) + "%");
    card.style.setProperty("--my", Math.round(py * 100) + "%");
    card.style.setProperty("--ry", ((px - 0.5) * 16).toFixed(1) + "deg");
    card.style.setProperty("--rx", ((0.5 - py) * 16).toFixed(1) + "deg");
  });
  document.addEventListener("pointerout", function (event) {
    var card = event.target.closest && event.target.closest(".tcard");
    if (card && !card.contains(event.relatedTarget)) {
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
    }
  });

  /* ---------- Try-on in the wardrobe ---------- */

  // Hovering (or tabbing to) an item shows it on the big character.
  // Moving away puts back what you are actually wearing.
  function tryOn(pick) {
    var stage = document.getElementById("try-on");
    var small = pick && pick.querySelector(".figure");
    if (!stage || !small) { return; }
    if (stage.dataset.saved !== "1") { stage._worn = stage.innerHTML; stage.dataset.saved = "1"; }
    var big = small.cloneNode(true);
    big.classList.remove("figure-pick");
    big.classList.add("figure-xl");
    stage.textContent = "";
    stage.appendChild(big);
  }

  function takeOff() {
    var stage = document.getElementById("try-on");
    if (stage && stage.dataset.saved === "1") { stage.innerHTML = stage._worn; stage.dataset.saved = ""; }
  }

  document.addEventListener("mouseover", function (event) {
    var pick = event.target.closest(".wardrobe .pick.try");
    if (pick) { tryOn(pick); }
    else if (!event.target.closest(".wardrobe-stage")) { takeOff(); }
  });
  document.addEventListener("focusin", function (event) {
    var pick = event.target.closest(".wardrobe .pick.try");
    if (pick) { tryOn(pick); } else { takeOff(); }
  });
})();
