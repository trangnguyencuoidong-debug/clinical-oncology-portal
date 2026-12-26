(function () {
  const STORAGE_KEY = "clinical_oncology_completed_chapters_v1";

  /* BEGIN AUTO-GENERATED CHAPTERS */
  const PUBLISHED_CHAPTERS = [
    "/01-neuro-oncology/glioma",
    "/02-hematologic-malignancies/aml",
    "/02-hematologic-malignancies/all",
    "/02-hematologic-malignancies/multiple-myeloma",
    "/02-hematologic-malignancies/lymphoma",
    "/02-hematologic-malignancies/cll",
    "/03-gi-hpb-oncology/gastric-cancer",
    "/03-gi-hpb-oncology/liver-cancer-hcc",
    "/03-gi-hpb-oncology/pancreatic-cancer",
    "/03-gi-hpb-oncology/colorectal-cancer",
    "/03-gi-hpb-oncology/esophageal-cancer",
    "/04-thoracic-head-neck/lung-cancer",
    "/04-thoracic-head-neck/nasopharyngeal-cancer",
    "/04-thoracic-head-neck/thyroid-cancer",
    "/05-breast-gyn-gu/breast-cancer",
    "/05-breast-gyn-gu/cervical-cancer",
    "/05-breast-gyn-gu/ovarian-cancer",
    "/05-breast-gyn-gu/prostate-cancer",
    "/05-breast-gyn-gu/renal-bladder-cancer"
  ];
  const TOTAL_PLANNED_DISEASES = 19;
/* END AUTO-GENERATED CHAPTERS */

  const PUBLISHED_SET = new Set(PUBLISHED_CHAPTERS);

  const I18N = {
    en: {
      overallLabel: "Clinical Reading Progress",
      chaptersCompleted: (done, liveTotal) =>
        liveTotal > 0
          ? `${done} / ${liveTotal} peer-reviewed chapters completed`
          : `0 live chapters yet (${TOTAL_PLANNED_DISEASES} cancers in peer-review pipeline)`,
      trackPill: (done, total) => `Track: ${done}/${total}`,
      markComplete: "Mark Chapter as Completed",
      completed: "Completed ✓",
      exportBtn: "Export Progress",
      importBtn: "Import Progress",
      exportToast: "Reading progress exported to JSON.",
      importToast: (n) => `Imported ${n} completed chapters.`,
      importError: "Invalid JSON progress file.",
      tickAria: "Completed"
    },
    vi: {
      overallLabel: "Tiến độ Đọc Lâm sàng",
      chaptersCompleted: (done, liveTotal) =>
        liveTotal > 0
          ? `Đã hoàn thành ${done} / ${liveTotal} chương đã thẩm định`
          : `Chưa có chương xuất bản (${TOTAL_PLANNED_DISEASES} bệnh lý đang trong lộ trình thẩm định)`,
      trackPill: (done, total) => `Nhóm bệnh này: ${done}/${total}`,
      markComplete: "Đánh dấu đã học xong chương này",
      completed: "Đã hoàn thành ✓",
      exportBtn: "Xuất Tiến độ (JSON)",
      importBtn: "Nhập Tiến độ (JSON)",
      exportToast: "Đã xuất tệp tiến độ JSON.",
      importToast: (n) => `Đã nhập ${n} chương đã hoàn thành.`,
      importError: "Tệp JSON tiến độ không hợp lệ.",
      tickAria: "Đã hoàn thành"
    }
  };

  function getLang() {
    const htmlLang = (document.documentElement.getAttribute("lang") || "").toLowerCase();
    if (htmlLang.startsWith("vi")) return "vi";
    if (/\/vi(\/|$)/.test(window.location.pathname)) return "vi";
    return "en";
  }

  function t() {
    return I18N[getLang()] || I18N.en;
  }

  /**
   * Canonicalizes any EN, VI, or subpath-prefixed URL to its standard chapter slug:
   * e.g. "/clinical-oncology-portal/vi/01-neuro-oncology/glioma/"
   *   -> "/01-neuro-oncology/glioma"
   */
  function normalizePath(inputPath) {
    let pathname = "";
    try {
      const url = new URL(inputPath, window.location.href);
      pathname = url.pathname;
    } catch (_) {
      pathname = String(inputPath || "/");
    }

    pathname = pathname
      .replace(/[?#].*$/, "")
      .replace(/\/index\.html$/i, "")
      .replace(/\/+$/, "");

    for (const expected of PUBLISHED_CHAPTERS) {
      if (pathname === expected || pathname.endsWith(expected)) {
        return expected;
      }
    }

    pathname = pathname.replace(/^.*\/vi$/, "/");
    return pathname || "/";
  }

  function getChapterKey() {
    return normalizePath(window.location.pathname);
  }

  function isChapterPage() {
    return PUBLISHED_SET.has(getChapterKey());
  }

  function getTrackSlug(chapterKey) {
    const match = String(chapterKey || "").match(/^\/([^/]+)\//);
    return match ? match[1] : null;
  }

  function getTrackStats(trackSlug, completedSet) {
    const prefix = "/" + trackSlug + "/";
    const trackChapters = PUBLISHED_CHAPTERS.filter((p) => p.startsWith(prefix));
    const done = trackChapters.filter((p) => completedSet.has(p)).length;
    const total = trackChapters.length;
    const pct = total > 0 ? Math.round((done / total) * 100) : 0;
    return { done, total, pct };
  }

  function loadCompleted() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(parsed)) return new Set();
      const normalized = parsed
        .map(normalizePath)
        .filter((slug) => PUBLISHED_SET.has(slug));
      return new Set(normalized);
    } catch (_) {
      return new Set();
    }
  }

  function saveCompleted(setObj) {
    try {
      const clean = Array.from(setObj).filter((slug) => PUBLISHED_SET.has(slug));
      localStorage.setItem(STORAGE_KEY, JSON.stringify(clean));
    } catch (_) {}
  }

  function updateSidebarTicks(completedSet) {
    const labels = t();
    const currentKey = getChapterKey();
    const navAnchors = Array.from(
      document.querySelectorAll(".md-nav--primary a[href]")
    ).filter((a) => !a.closest(".md-nav--secondary"));

    navAnchors.forEach((a) => {
      const href = a.getAttribute("href");
      if (!href || href.startsWith("#")) return;

      let resolvedUrl;
      try {
        resolvedUrl = new URL(href, window.location.href);
      } catch (_) {
        return;
      }
      if (resolvedUrl.origin !== window.location.origin || resolvedUrl.hash) return;

      const clean = normalizePath(resolvedUrl.pathname);
      const existingTick = a.querySelector(".onc-nav-tick");
      if (existingTick) existingTick.remove();
      a.classList.remove("onc-nav-completed");
      a.removeAttribute("data-onc-completed");

      if (PUBLISHED_SET.has(clean) && completedSet.has(clean)) {
        const tick = document.createElement("span");
        tick.className = "onc-nav-tick";
        tick.textContent = "✓";
        tick.setAttribute("aria-label", labels.tickAria);
        const ellipsis = a.querySelector(".md-ellipsis");
        (ellipsis || a).appendChild(tick);
        a.classList.add("onc-nav-completed");
        a.setAttribute("data-onc-completed", "true");
      }
    });

    const activeLabels = Array.from(
      document.querySelectorAll(".md-nav--primary label.md-nav__link--active")
    ).filter((lbl) => !lbl.closest(".md-nav--secondary"));
    activeLabels.forEach((lbl) => {
      const existingTick = lbl.querySelector(".onc-nav-tick");
      if (existingTick) existingTick.remove();
      lbl.classList.remove("onc-nav-completed");
      lbl.removeAttribute("data-onc-completed");

      if (PUBLISHED_SET.has(currentKey) && completedSet.has(currentKey)) {
        const tick = document.createElement("span");
        tick.className = "onc-nav-tick";
        tick.textContent = "✓";
        tick.setAttribute("aria-label", labels.tickAria);
        const ellipsis = lbl.querySelector(".md-ellipsis");
        (ellipsis || lbl).appendChild(tick);
        lbl.classList.add("onc-nav-completed");
        lbl.setAttribute("data-onc-completed", "true");
      }
    });
  }

  function hydrateDashboardCards(completedSet) {
    const cards = Array.from(document.querySelectorAll("[data-onc-chapter]"));
    cards.forEach((card) => {
      const chapterSlug = card.getAttribute("data-onc-chapter");
      if (!chapterSlug) return;
      if (completedSet.has(chapterSlug)) {
        card.classList.add("is-chapter-done");
      } else {
        card.classList.remove("is-chapter-done");
      }
    });

    const kpiCompleted = document.querySelector("[data-onc-kpi='completed']");
    if (kpiCompleted) {
      const total = PUBLISHED_CHAPTERS.length;
      const done = PUBLISHED_CHAPTERS.filter((p) => completedSet.has(p)).length;
      kpiCompleted.textContent = `${done} / ${total}`;
    }
  }

  function renderUI(statusMessage) {
    const labels = t();
    const completed = loadCompleted();
    const total = PUBLISHED_CHAPTERS.length;
    const validCompletedCount = PUBLISHED_CHAPTERS.filter((p) => completed.has(p)).length;
    const pct = total > 0 ? Math.round((validCompletedCount / total) * 100) : 0;

    updateSidebarTicks(completed);
    hydrateDashboardCards(completed);

    const oldBox = document.getElementById("onc-study-progress-widget");
    if (oldBox) oldBox.remove();

    const anchor = document.getElementById("onc-progress-anchor");
    const content =
      document.querySelector(".md-content__inner") ||
      document.querySelector("article") ||
      document.querySelector("main");
    const h1 = content ? content.querySelector("h1") : null;

    if (!anchor && (!content || !h1)) return;

    const currentKey = getChapterKey();
    const onChapter = isChapterPage();
    const currentDone = completed.has(currentKey);
    const currentTrackSlug = onChapter ? getTrackSlug(currentKey) : null;
    const currentTrackStats = currentTrackSlug
      ? getTrackStats(currentTrackSlug, completed)
      : null;

    const box = document.createElement("section");
    box.id = "onc-study-progress-widget";
    box.className = "onc-progress-box";
    box.setAttribute("aria-label", labels.overallLabel);

    const trackPillHtml = currentTrackStats
      ? `<span class="onc-progress-track-pill">${labels.trackPill(
          currentTrackStats.done,
          currentTrackStats.total
        )}</span>`
      : "";

    box.innerHTML = `
      <div class="onc-progress-header">
        <div class="onc-progress-title-group">
          <span class="onc-progress-label">${labels.overallLabel}</span>
          <span class="onc-progress-sub">${labels.chaptersCompleted(validCompletedCount, total)}</span>
          ${trackPillHtml}
        </div>
        <span class="onc-progress-pct">${pct}%</span>
      </div>
      <div class="onc-progress-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
        <div class="onc-progress-fill" style="width: ${pct}%;"></div>
      </div>
      <div class="onc-actions-row"></div>
    `;

    const actionsRow = box.querySelector(".onc-actions-row");

    if (onChapter) {
      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "onc-btn " + (currentDone ? "is-completed" : "is-primary");
      toggleBtn.textContent = currentDone ? labels.completed : labels.markComplete;
      toggleBtn.addEventListener("click", function () {
        const latest = loadCompleted();
        if (latest.has(currentKey)) {
          latest.delete(currentKey);
        } else {
          latest.add(currentKey);
        }
        saveCompleted(latest);
        renderUI();
      });
      actionsRow.appendChild(toggleBtn);
    }

    const exportBtn = document.createElement("button");
    exportBtn.type = "button";
    exportBtn.className = "onc-btn";
    exportBtn.textContent = labels.exportBtn;
    exportBtn.addEventListener("click", function () {
      const dataStr = JSON.stringify(Array.from(loadCompleted()), null, 2);
      const blob = new Blob([dataStr], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "oncology-reading-progress.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      renderUI(labels.exportToast);
    });
    actionsRow.appendChild(exportBtn);

    const importInput = document.createElement("input");
    importInput.type = "file";
    importInput.accept = "application/json,.json";
    importInput.style.display = "none";
    importInput.addEventListener("change", function (e) {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = function (ev) {
        try {
          const arr = JSON.parse(ev.target.result);
          if (Array.isArray(arr)) {
            const validSet = new Set(
              arr.map(normalizePath).filter((slug) => PUBLISHED_SET.has(slug))
            );
            saveCompleted(validSet);
            renderUI(labels.importToast(validSet.size));
          } else {
            renderUI(labels.importError);
          }
        } catch (_) {
          renderUI(labels.importError);
        }
      };
      reader.readAsText(file);
    });

    const importBtn = document.createElement("button");
    importBtn.type = "button";
    importBtn.className = "onc-btn";
    importBtn.textContent = labels.importBtn;
    importBtn.addEventListener("click", function () {
      importInput.value = "";
      importInput.click();
    });

    actionsRow.appendChild(importInput);
    actionsRow.appendChild(importBtn);

    if (statusMessage) {
      const msg = document.createElement("span");
      msg.className = "onc-status-msg";
      msg.setAttribute("role", "status");
      msg.textContent = statusMessage;
      actionsRow.appendChild(msg);
    }

    if (anchor) {
      anchor.innerHTML = "";
      anchor.appendChild(box);
    } else if (h1) {
      h1.insertAdjacentElement("afterend", box);
    }
  }

  function onPageReady() {
    renderUI();
    // Gently re-typeset MathJax 3 equations after Material instant navigation
    if (window.MathJax && typeof window.MathJax.typesetPromise === "function") {
      window.MathJax.typesetPromise().catch(function () {});
    }
  }

  if (typeof document$ !== "undefined" && document$.subscribe) {
    document$.subscribe(onPageReady);
  } else {
    document.addEventListener("DOMContentLoaded", onPageReady);
  }
})();
