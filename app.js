/* FocusList page behaviour, shared by both designs.

   - Forms and links load in the background and swap the page content,
     so ticking a task does not flash the whole page or jump to the top.
     Without JavaScript every form still works as a normal page load.
   - Messages from the server appear as small pop-up notes (toasts).
   - Reminders, the visit clock, light / dark mode, and keyboard shortcuts
     that work on every page.

   Nothing here gives rewards. game.js adds sounds and celebrations for
   the game design only, by listening for the "focuslist:load" event. */

(function () {
  "use strict";

  var loggedIn = document.body.dataset.loggedIn === "1";

  function $(selector, root) { return (root || document).querySelector(selector); }
  function $all(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }

  function csrf() {
    var tag = $('meta[name="csrf"]');
    return tag ? tag.content : "";
  }

  window.studyCsrf = csrf;

  function postJson(url, data) {
    data = data || {};
    data.csrf = csrf();
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF": csrf() },
      body: JSON.stringify(data)
    }).then(function (response) {
      if (!response.ok) { throw new Error("Request failed: " + response.status); }
      return response.json();
    });
  }

  /* ---------- Toasts ---------- */

  var TOAST_MARKS = { level: "🚀", badge: "🏅", quest: "🎯", cleared: "🎉", error: "⚠️", reminder: "⏰" };

  function toast(text, kind, timeout) {
    var box = $("#toasts");
    if (!box || !text) { return; }
    kind = kind || "info";
    var node = document.createElement("div");
    node.className = "toast";
    node.dataset.kind = kind;

    // The plain design shows text only. Celebration marks belong to the game design.
    var game = document.body.classList.contains("game");
    var startsWithEmoji = (text.codePointAt(0) || 0) > 0x2100;
    if (game && TOAST_MARKS[kind] && !startsWithEmoji) {
      var mark = document.createElement("span");
      mark.className = "toast-mark";
      mark.setAttribute("aria-hidden", "true");
      mark.textContent = TOAST_MARKS[kind];
      node.appendChild(mark);
    }

    var body = document.createElement("span");
    body.className = "toast-text";
    body.textContent = text;
    node.appendChild(body);

    var close = document.createElement("button");
    close.type = "button";
    close.className = "icon-button";
    close.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-x"></use></svg><span class="sr-only">Close</span>';
    close.addEventListener("click", function () { removeToast(node); });
    node.appendChild(close);

    box.appendChild(node);
    // Keep the stack short.
    while (box.children.length > 4) { box.removeChild(box.firstChild); }
    var wait = timeout || (kind === "level" || kind === "badge" ? 6000 : 3800);
    window.setTimeout(function () { removeToast(node); }, wait);
  }

  function removeToast(node) {
    if (!node.parentNode || node.classList.contains("leaving")) { return; }
    node.classList.add("leaving");
    window.setTimeout(function () { if (node.parentNode) { node.parentNode.removeChild(node); } }, 220);
  }

  window.focusToast = toast;

  function showFlashes(root) {
    var list = $("#flash-data", root);
    if (!list) { return; }
    $all("li", list).forEach(function (item, index) {
      var kind = item.dataset.kind === "message" ? "info" : item.dataset.kind;
      window.setTimeout(function () { toast(item.textContent.trim(), kind); }, index * 180);
    });
    list.parentNode.removeChild(list);
  }

  /* ---------- Confirm dialog ---------- */

  function askConfirm(form) {
    var dialog = $("#confirm-dialog");
    var text = form.dataset.confirm;
    if (!dialog || typeof dialog.showModal !== "function") {
      return Promise.resolve(window.confirm(text));
    }
    $("#confirm-title").textContent = form.dataset.confirmTitle || "Are you sure?";
    $("#confirm-text").textContent = text;
    $("#confirm-ok").textContent = form.dataset.confirmOk || "Delete";
    return new Promise(function (resolve) {
      dialog.addEventListener("close", function onClose() {
        dialog.removeEventListener("close", onClose);
        resolve(dialog.returnValue === "ok");
      });
      dialog.returnValue = "";
      dialog.showModal();
      $("#confirm-ok").focus();
    });
  }

  /* ---------- Page swapping ---------- */

  var busy = false;

  function snapshot() {
    // Numbers before the swap, so game.js can animate what changed.
    var counts = {};
    $all("[data-count]").forEach(function (node) {
      var key = node.dataset.count;
      if (!(key in counts)) { counts[key] = Number(node.textContent.replace(/[^\d-]/g, "")) || 0; }
    });
    var bars = {};
    $all("[data-bar] > span").forEach(function (node) {
      var key = node.parentNode.dataset.bar;
      if (!(key in bars)) { bars[key] = node.style.width; }
    });
    return { counts: counts, bars: bars };
  }

  function cleanUrl(url) {
    // "just" only tells the server which task to animate. Keep it out of the address bar.
    var parsed = new URL(url, window.location.href);
    parsed.searchParams.delete("just");
    return parsed.pathname + parsed.search + parsed.hash;
  }

  function visit(url, options) {
    options = options || {};
    if (busy) { return Promise.resolve(); }
    busy = true;
    document.documentElement.classList.add("is-loading");
    var before = snapshot();
    var scrollY = window.scrollY;

    return fetch(url, {
      method: options.method || "GET",
      body: options.body || null,
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch" }
    }).then(function (response) {
      return response.text().then(function (html) { return { response: response, html: html }; });
    }).then(function (result) {
      var doc = new DOMParser().parseFromString(result.html, "text/html");
      var sameShell = doc.body && doc.body.dataset.loggedIn === "1" && doc.body.className === document.body.className &&
        assetList(doc) === assetList(document);
      if (!sameShell) {
        // Logged out, a different kind of page, or the CSS/JS changed since this tab opened: load it normally.
        window.location.assign(result.response.url);
        return;
      }
      swapIn(doc);
      var target = cleanUrl(result.response.url);
      var current = window.location.pathname + window.location.search;
      if (options.push !== false && target !== current) {
        window.history.pushState({ focuslist: true }, "", target);
      } else {
        window.history.replaceState({ focuslist: true }, "", target);
      }
      document.documentElement.dataset.shownPath = window.location.pathname + window.location.search;
      window.scrollTo(0, options.keepScroll ? scrollY : 0);
      initPage(document);
      if (options.focus) {
        var field = $(options.focus);
        if (field) { field.focus({ preventScroll: true }); }
      }
      document.dispatchEvent(new CustomEvent("focuslist:load", { detail: { before: before, swapped: true } }));
    }).catch(function () {
      toast("Could not reach FocusList. Check the connection and try again.", "error");
    }).then(function () {
      busy = false;
      document.documentElement.classList.remove("is-loading");
      $all(".task.is-pending").forEach(function (node) { node.classList.remove("is-pending"); });
    });
  }

  function assetList(doc) {
    // The versioned stylesheet and script links in <head>, which only a full load can replace.
    return $all('head link[rel="stylesheet"], head script[src]', doc).map(function (node) {
      return node.getAttribute("href") || node.getAttribute("src");
    }).join(" ");
  }

  function swapIn(doc) {
    var newMain = $("#main", doc);
    var oldMain = $("#main");
    if (newMain && oldMain) { oldMain.innerHTML = newMain.innerHTML; }
    var newHeader = $(".site-header", doc);
    var oldHeader = $(".site-header");
    if (newHeader && oldHeader) { oldHeader.innerHTML = newHeader.innerHTML; }
    document.title = doc.title;
    var theme = doc.documentElement.dataset.theme;
    if (theme) { document.documentElement.dataset.theme = theme; }
    var scheme = $('meta[name="color-scheme"]', doc);
    if (scheme) { $('meta[name="color-scheme"]').content = scheme.content; }
    var newCsrf = $('meta[name="csrf"]', doc);
    if (newCsrf) { $('meta[name="csrf"]').content = newCsrf.content; }
    document.body.dataset.sound = doc.body.dataset.sound || "";
  }

  function canSwap() {
    return loggedIn && window.fetch && window.DOMParser && window.history.pushState;
  }

  function sameOriginAppUrl(href) {
    var url = new URL(href, window.location.href);
    if (url.origin !== window.location.origin) { return null; }
    if (/^\/(research|admin|static|api)(\/|$)/.test(url.pathname)) { return null; }
    return url;
  }

  document.addEventListener("click", function (event) {
    if (!canSwap() || event.defaultPrevented || event.button !== 0) { return; }
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
    var link = event.target.closest("a[href]");
    if (!link || link.target || link.hasAttribute("download") || link.hasAttribute("data-no-swap")) { return; }
    var url = sameOriginAppUrl(link.href);
    if (!url) { return; }
    if (url.hash && url.pathname === window.location.pathname && url.search === window.location.search) { return; }
    event.preventDefault();
    visit(url.href);
  });

  // Read the attributes, not form.action / form.method. A field named
  // "action" inside the form hides form.action, which sent the avatar
  // and account forms to a page that does not exist.
  function formMethod(form) { return (form.getAttribute("method") || "get").toLowerCase(); }
  function formAction(form) { return form.getAttribute("action") || window.location.href; }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (event.defaultPrevented || formMethod(form) === "dialog") { return; }

    if (form.dataset.confirm && !form.dataset.confirmed) {
      event.preventDefault();
      var submitter = event.submitter;
      askConfirm(form).then(function (ok) {
        if (!ok) { return; }
        form.dataset.confirmed = "1";
        if (form.requestSubmit) { form.requestSubmit(submitter && submitter.form === form ? submitter : undefined); }
        else { form.submit(); }
        delete form.dataset.confirmed;
      });
      return;
    }

    if (!canSwap() || form.hasAttribute("data-no-swap")) { return; }
    var url = sameOriginAppUrl(formAction(form));
    if (!url) { return; }
    event.preventDefault();
    if (busy) { return; }

    var data;
    try { data = new FormData(form, event.submitter); }
    catch (error) { data = new FormData(form); }
    var params = new URLSearchParams(data);

    if (formMethod(form) === "get") {
      url.search = params.toString();
      visit(url.href);
      return;
    }

    // Instant feedback on the tick button while the server saves it.
    if (form.classList.contains("check-form")) {
      var row = form.closest(".task");
      var check = $(".check", form);
      if (row && check) {
        row.classList.add("is-pending");
        check.setAttribute("aria-pressed", check.getAttribute("aria-pressed") === "true" ? "false" : "true");
      }
    }
    visit(url.href, { method: "POST", body: params, keepScroll: true, focus: form.dataset.refocus });
  });

  window.addEventListener("popstate", function () {
    // Back and forward only swap between app pages. A change of #hash alone
    // (such as the admin sidebar) is not a new page, and /admin must never be
    // swapped: its own script would not run, so every view would stay hidden.
    var path = window.location.pathname + window.location.search;
    if (!canSwap() || !sameOriginAppUrl(window.location.href) || path === shownPath()) { return; }
    visit(window.location.href, { push: false });
  });

  function shownPath() {
    return document.documentElement.dataset.shownPath || "";
  }

  /* ---------- Small page helpers ---------- */

  document.addEventListener("click", function (event) {
    var toggle = event.target.closest(".edit-toggle");
    if (toggle) {
      var panel = document.getElementById(toggle.getAttribute("aria-controls"));
      if (!panel) { return; }
      var open = panel.hidden;
      panel.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        var field = $("input[name=title]", panel);
        if (field) { field.focus(); field.select(); }
      }
      return;
    }
    var cancel = event.target.closest(".edit-cancel");
    if (cancel) {
      var editor = cancel.closest(".task-editor");
      editor.hidden = true;
      var opener = $('[aria-controls="' + editor.id + '"]');
      if (opener) { opener.setAttribute("aria-expanded", "false"); opener.focus(); }
      return;
    }
    var copy = event.target.closest("[data-copy]");
    if (copy) {
      var source = $(copy.dataset.copy);
      if (source && navigator.clipboard) {
        navigator.clipboard.writeText(source.textContent.trim()).then(function () { toast("Copied."); });
      }
      return;
    }
    if (event.target.closest("[data-open-shortcuts]")) { openShortcuts(); return; }
    var allow = event.target.closest("[data-enable-notifications]");
    if (allow) {
      Notification.requestPermission().then(paintNotifyButtons);
      return;
    }
    var reveal = event.target.closest(".reveal");
    if (reveal && reveal.classList.contains("icon-button")) {
      var input = $("input", reveal.parentNode);
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      reveal.title = show ? "Hide password" : "Show password";
    }
  });

  // A pill in the task options row (Notes, Date, Reminder, Repeat) opens the
  // options and puts the cursor in that field, instead of only toggling them.
  document.addEventListener("click", function (event) {
    var chip = event.target.closest && event.target.closest("[data-option-field]");
    var details = chip && chip.closest("details");
    var field = details && details.querySelector('[name="' + chip.dataset.optionField + '"]');
    if (!field) { return; }
    event.preventDefault();
    details.open = true;
    field.focus();
  });

  document.addEventListener("change", function (event) {
    var field = event.target;
    if (field.matches && field.matches("[data-autosubmit]") && field.form) {
      if (field.type === "date" && !field.value) { return; }
      if (field.form.requestSubmit) { field.form.requestSubmit(); } else { field.form.submit(); }
    }
  });

  function openShortcuts() {
    var dialog = $("#shortcuts-dialog");
    if (dialog && typeof dialog.showModal === "function" && !dialog.open) { dialog.showModal(); }
  }

  function logShortcut(name) {
    postJson("/api/event", { event_type: "shortcut_used", title: name }).catch(function () {});
  }

  // One list of shortcuts for every page. Each one either clicks a link
  // marked on the page, or opens the page where that action lives.
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      var openEditor = $(".task-editor:not([hidden])");
      if (openEditor) { $(".edit-cancel", openEditor).click(); }
      return;
    }
    if (!loggedIn || event.metaKey || event.ctrlKey || event.altKey) { return; }
    var target = event.target;
    if (target.closest("input, textarea, select, [contenteditable], dialog[open]")) { return; }
    var key = event.key.toLowerCase();
    var link = null;
    var used = "";
    if (key === "n" || key === "/") {
      event.preventDefault();
      used = "new task";
      var add = $("#new-title");
      if (add) { add.focus(); add.scrollIntoView({ block: "center" }); }
      else if (canSwap()) { visit("/tasks?focus=new", { focus: "#new-title" }); }
      else { window.location.assign("/tasks?focus=new"); }
    } else if (event.key === "ArrowLeft") {
      link = $('[data-shortcut="prev"]');
      used = "previous";
    } else if (event.key === "ArrowRight") {
      link = $('[data-shortcut="next"]');
      used = "next";
    } else if (key === "t") {
      link = $('[data-shortcut="today"]');
      used = "today";
    } else if (/^[1-9]$/.test(key)) {
      link = $('.nav a[data-key="' + key + '"]');
      used = "tab " + key;
    } else if (key === "?") {
      event.preventDefault();
      openShortcuts();
      used = "help";
    } else if (key === "d" && $("#mode-toggle")) {
      $("#mode-toggle").click();
      used = "light or dark";
    } else if (key === "m" && $("#mute")) {
      $("#mute").click();
      used = "sound";
    }
    if (link) { event.preventDefault(); link.click(); }
    if (used && (link || !/previous|next|today|tab/.test(used))) { logShortcut(used); }
  });

  /* ---------- Light and dark (plain design) ---------- */

  // "Match my device" has no fixed colour, so the button flips to whichever
  // one the device is not showing right now.
  function paintModeButton() {
    var button = $("#mode-toggle");
    if (!button) { return; }
    var mode = document.documentElement.dataset.theme || "system";
    var dark = mode === "dark" || (mode === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    button.value = dark ? "light" : "dark";
    button.title = dark ? "Switch to light (D)" : "Switch to dark (D)";
  }

  /* ---------- Notifications ---------- */

  function paintNotifyButtons() {
    var ask = window.Notification && Notification.permission === "default";
    $all("[data-enable-notifications]").forEach(function (button) { button.hidden = !ask; });
  }

  /* ---------- Reminders ---------- */

  function renderReminders(reminders) {
    var box = $("#reminders");
    if (!box) { return; }
    box.textContent = "";
    if (!reminders.length) { box.hidden = true; return; }

    var head = document.createElement("div");
    head.className = "reminders-head";
    head.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-bell"></use></svg>';
    head.appendChild(document.createTextNode(reminders.length === 1 ? "Reminder" : reminders.length + " reminders"));
    box.appendChild(head);

    var list = document.createElement("ul");
    reminders.forEach(function (item) {
      var li = document.createElement("li");
      var title = document.createElement("strong");
      title.textContent = item.title;
      var time = document.createElement("span");
      time.className = "time";
      time.textContent = item.time;
      var button = document.createElement("button");
      button.type = "button";
      button.className = "button secondary small";
      button.textContent = "Dismiss";
      button.addEventListener("click", function () {
        button.disabled = true;
        postJson("/api/reminders/dismiss", { id: Number(item.id) }).then(pollReminders).catch(function () { button.disabled = false; });
      });
      li.appendChild(title);
      li.appendChild(time);
      li.appendChild(button);
      list.appendChild(li);
    });
    box.appendChild(list);

    if (window.Notification && Notification.permission === "default") {
      var allow = document.createElement("button");
      allow.type = "button";
      allow.className = "button ghost small";
      allow.textContent = "Also show reminders as browser notifications";
      allow.addEventListener("click", function () {
        Notification.requestPermission().then(function () { allow.remove(); });
      });
      box.appendChild(allow);
    }
    box.hidden = false;
  }

  function notifyOnce(reminders) {
    if (!window.Notification || Notification.permission !== "granted") { return; }
    reminders.forEach(function (item) {
      var key = "focuslist-notified-" + item.id;
      try {
        if (window.sessionStorage.getItem(key)) { return; }
        window.sessionStorage.setItem(key, "1");
      } catch (error) { /* Private mode: notify anyway. */ }
      try { new Notification("FocusList reminder", { body: item.title + " · " + item.time, tag: key }); }
      catch (error) { return; }
      postJson("/api/event", { event_type: "notification_shown", title: item.title }).catch(function () {});
    });
  }

  var seenReminders = {};

  function pollReminders() {
    return fetch("/api/reminders", { credentials: "same-origin" })
      .then(function (response) { return response.ok ? response.json() : { reminders: [] }; })
      .then(function (data) {
        var reminders = data.reminders || [];
        renderReminders(reminders);
        notifyOnce(reminders);
        var fresh = reminders.filter(function (item) { return !seenReminders[item.id]; });
        reminders.forEach(function (item) { seenReminders[item.id] = true; });
        if (fresh.length) { document.dispatchEvent(new CustomEvent("focuslist:reminder", { detail: { count: fresh.length } })); }
      })
      .catch(function () {});
  }

  /* ---------- Visit clock ---------- */

  // Only counts while the page is actually on screen. A tab left in the
  // background does not make a visit look longer than it was.
  function heartbeat() {
    if (document.visibilityState !== "visible") { return; }
    postJson("/api/heartbeat").catch(function () {});
  }

  /* ---------- Start ---------- */

  function initPage(root) {
    showFlashes(root);
    paintModeButton();
    paintNotifyButtons();
    var today = $("#today-cell", root);
    if (today && window.matchMedia("(max-width: 760px)").matches) {
      today.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  function start() {
    initPage(document);
    window.history.replaceState({ focuslist: true }, "", cleanUrl(window.location.href));
    document.documentElement.dataset.shownPath = window.location.pathname + window.location.search;
    if (loggedIn) {
      pollReminders();
      window.setInterval(pollReminders, 30000);
      heartbeat();
      window.setInterval(heartbeat, 60000);
      document.addEventListener("visibilitychange", function () {
        if (document.visibilityState === "visible") { heartbeat(); pollReminders(); }
      });
    }
    document.dispatchEvent(new CustomEvent("focuslist:load", { detail: { before: null, swapped: false } }));
  }

  // Wait for DOMContentLoaded so game.js (also deferred) is listening first.
  if (document.readyState === "complete") {
    start();
  } else {
    document.addEventListener("DOMContentLoaded", start);
  }
})();
