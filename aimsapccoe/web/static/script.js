/**
 * script.js — Frontend controller for aimsapccoe (v2)
 * ============================================================================
 * Fixes:
 *   - FormData collected BEFORE disableForm() (disabled fields are excluded)
 *   - Level ID mapping: API key "level1" → DOM id prefix "l1"
 *   - Metric dropdowns populated with detailed analysis data
 *   - Progress bars animated after section is visible
 * ============================================================================
 */

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("evaluation-form");
  if (!form) return;

  const formType = form.getAttribute("data-type"); // "secretary" or "student"

  // ── DOM References ──────────────────────────────────────────────────────────
  const btnSubmit               = document.getElementById("btn-submit");
  const idleState               = document.getElementById("idle-state");
  const loadingState            = document.getElementById("loading-state");
  const errorState              = document.getElementById("error-state");
  const errorMsg                = document.getElementById("error-message");
  const errorTraceback          = document.getElementById("error-traceback");
  const errorTracebackContainer = document.getElementById("error-details-container");
  const resultsContent          = document.getElementById("results-content");
  const resScore                = document.getElementById("res-score");
  const resRecBadge             = document.getElementById("res-rec-badge");
  const resWarningBox           = document.getElementById("res-warning-box");
  const resWarningList          = document.getElementById("res-warning-list");
  const resScrapedInfo          = document.getElementById("res-scraped-info");

  // Level mapping: API response key → HTML ID prefix
  // The breakdown dict uses "level1".."level5" but DOM IDs use "l1".."l5"
  const LEVELS = [
    { key: "level1", id: "l1" },
    { key: "level2", id: "l2" },
    { key: "level3", id: "l3" },
    { key: "level4", id: "l4" },
    { key: "level5", id: "l5" },
  ];

  // ── Form Submit Handler ─────────────────────────────────────────────────────
  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    // !! IMPORTANT: Collect FormData BEFORE calling disableForm(true).
    // Browsers exclude disabled inputs from FormData — so if we disable first,
    // every field value becomes empty, causing "field required" errors.
    const payload = {};
    const formData = new FormData(form);
    formData.forEach((val, key) => {
      payload[key] = typeof val === "string" ? val.trim() : val;
    });

    // Now show loading and lock the form
    showSection(loadingState);
    disableForm(true);

    // Client-side validation
    if (formType === "secretary") {
      if (!payload.position_description) {
        showError("Position description cannot be empty. Please describe the role.", null);
        disableForm(false);
        return;
      }
      if (!payload.github_url) {
        showError("Candidate GitHub URL is required.", null);
        disableForm(false);
        return;
      }
    } else {
      if (!payload.club_website_url) {
        showError("Club website URL is required.", null);
        disableForm(false);
        return;
      }
      if (!payload.github_url) {
        showError("Your GitHub URL is required.", null);
        disableForm(false);
        return;
      }
    }

    const endpoint = formType === "secretary"
      ? "/api/evaluate-student"
      : "/api/evaluate-fit";

    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      let data;
      try {
        data = await response.json();
      } catch (_) {
        throw { message: `Server returned HTTP ${response.status} with non-JSON body.`, detail: null };
      }

      if (!response.ok || !data.ok) {
        throw {
          message: data.error || `HTTP ${response.status} — evaluation failed.`,
          detail: data.detail || null,
        };
      }

      // Render content, then show, then animate bars
      renderResults(data);
      showSection(resultsContent);
      requestAnimationFrame(() => animateBars(data));

    } catch (err) {
      showError(
        err.message || "An unexpected error occurred during scoring.",
        err.detail || null
      );
    } finally {
      disableForm(false);
    }
  });

  // ── showError ───────────────────────────────────────────────────────────────
  function showError(message, detail) {
    showSection(errorState);
    if (errorMsg) errorMsg.textContent = message;
    if (errorTracebackContainer) {
      if (detail) {
        if (errorTraceback) errorTraceback.textContent = detail;
        errorTracebackContainer.classList.remove("hidden");
      } else {
        errorTracebackContainer.classList.add("hidden");
      }
    }
  }

  // ── showSection ─────────────────────────────────────────────────────────────
  function showSection(target) {
    [idleState, loadingState, errorState, resultsContent].forEach(p => {
      if (p) p.classList.add("hidden");
    });
    if (target) target.classList.remove("hidden");
  }

  // ── disableForm ─────────────────────────────────────────────────────────────
  function disableForm(disabled) {
    form.querySelectorAll("input, textarea, button").forEach(el => {
      el.disabled = disabled;
    });
    if (btnSubmit) {
      btnSubmit.textContent = disabled
        ? "PROCESSING..."
        : formType === "secretary" ? "RUN EVALUATION" : "EVALUATE MY FIT";
    }
  }

  // ── renderResults ───────────────────────────────────────────────────────────
  function renderResults(data) {
    // Total score
    if (resScore) resScore.textContent = data.score ?? 0;

    // Recommendation badge
    if (resRecBadge) {
      const rec = data.recommendation ?? "—";
      resRecBadge.textContent = rec;
      resRecBadge.className = "rec-badge";
      resRecBadge.classList.add(`badge--${rec.toLowerCase()}`);
    }

    // Scraped text info
    if (resScrapedInfo && data.candidate_text_length != null) {
      resScrapedInfo.textContent =
        `Scraped ${data.candidate_text_length.toLocaleString()} characters of candidate text.`;
    }

    // Warnings
    const warns = (data.warnings || []).filter(Boolean);
    if (resWarningBox) {
      if (warns.length > 0) {
        resWarningBox.classList.remove("hidden");
        if (resWarningList) {
          resWarningList.innerHTML = "";
          warns.forEach(w => {
            const li = document.createElement("li");
            li.textContent = w;
            resWarningList.appendChild(li);
          });
        }
      } else {
        resWarningBox.classList.add("hidden");
      }
    }

    // Per-level breakdown
    if (!data.breakdown) return;

    LEVELS.forEach(({ key, id }) => {
      const ld = data.breakdown[key];
      if (!ld) return;

      // Score number
      const scoreEl = document.getElementById(`res-${id}-score`);
      if (scoreEl) scoreEl.textContent = ld.score ?? 0;

      // Summary description
      const descEl = document.getElementById(`res-${id}-desc`);
      if (descEl) descEl.textContent = ld.details ?? "";

      // Populate the dropdown detail content
      const detailEl = document.getElementById(`res-${id}-detail`);
      if (detailEl) {
        detailEl.innerHTML = buildLevelDetail(key, ld);
      }
    });
  }

  // ── animateBars ─────────────────────────────────────────────────────────────
  function animateBars(data) {
    if (!data.breakdown) return;
    LEVELS.forEach(({ key, id }) => {
      const ld = data.breakdown[key];
      if (!ld) return;
      const bar = document.getElementById(`res-${id}-bar`);
      if (bar) {
        const pct = Math.round(((ld.score ?? 0) / (ld.max || 1)) * 100);
        bar.style.width = `${pct}%`;
      }
    });
  }

  // ── buildLevelDetail — generate HTML for each level's dropdown ─────────────
  function buildLevelDetail(levelKey, ld) {
    const parts = [];

    // Shared: full detail string
    if (ld.details) {
      parts.push(detailRow("Processing Summary", ld.details));
    }

    if (levelKey === "level1") {
      parts.push(detailRow("Detected Language", ld.language ?? "—"));
      parts.push(detailRow("Word Count", ld.word_count != null ? `${ld.word_count} words` : "—"));
      parts.push(detailRow("English Content?", ld.is_english ? "✅ Yes" : "⚠️ Non-English (penalty applied)"));
      parts.push(detailRow("Score Rationale",
        `Word count ${ld.word_count} → saturating curve scoring. ` +
        `Range: 0–30 = sparse (0–3 pts), 30–200 = growing (3–7 pts), 200+ = rich (7–10 pts).`
      ));

    } else if (levelKey === "level2") {
      parts.push(detailRow("Type-Token Ratio (TTR)",
        ld.ttr != null ? `${ld.ttr} — measures vocabulary diversity (unique / total words)` : "—"
      ));
      parts.push(detailRow("Avg Word Length",
        ld.avg_word_length != null ? `${ld.avg_word_length} chars/word (ideal: 4–8)` : "—"
      ));
      if (ld.top_words && ld.top_words.length > 0) {
        parts.push(tagsRow("Top Frequent Words (excl. stopwords)", ld.top_words));
      }

    } else if (levelKey === "level3") {
      parts.push(detailRow("TF-IDF Cosine Similarity",
        ld.similarity != null ? `${ld.similarity} (0.0 = no match, 1.0 = identical vocabulary)` : "—"
      ));
      parts.push(detailRow("Method",
        "TF-IDF vectors built for both texts; cosine angle measured. " +
        "Bigrams (1-2 word phrases) included. English stopwords removed."
      ));
      if (ld.matched_keywords && ld.matched_keywords.length > 0) {
        parts.push(tagsRow("Keywords Found in Both Texts", ld.matched_keywords));
      } else {
        parts.push(detailRow("Matched Keywords", "None found — texts have little vocabulary overlap."));
      }

    } else if (levelKey === "level4") {
      parts.push(detailRow("Flesch Reading Ease Score",
        ld.flesch_score != null
          ? `${ld.flesch_score} / 100 (60–70 = plain English ideal; <30 = too complex; >80 = too simple)`
          : "—"
      ));
      parts.push(detailRow("Scoring Curve",
        "0–40 Flesch → 0–9 pts (difficult). 40–70 → 9–15 pts (readable). 70–100 → 15–10 pts (too simple)."
      ));

    } else if (levelKey === "level5") {
      parts.push(detailRow("Action Verb Ratio",
        ld.action_verb_ratio != null
          ? `${(ld.action_verb_ratio * 100).toFixed(1)}% of words are action verbs ` +
            `(VB/VBD/VBG/VBN/VBP/VBZ tags). Ideal: 8–20%.`
          : "—"
      ));
      parts.push(detailRow("Noun Ratio",
        ld.noun_ratio != null
          ? `${(ld.noun_ratio * 100).toFixed(1)}% of words are nouns ` +
            `(NN/NNS/NNP/NNPS tags). Ideal: 25–40%.`
          : "—"
      ));
      if (ld.action_verbs_found && ld.action_verbs_found.length > 0) {
        parts.push(tagsRow("Action Verbs Detected", ld.action_verbs_found));
      } else {
        parts.push(detailRow("Action Verbs", "None detected — text lacks concrete achievement language."));
      }
    }

    return parts.join("");
  }

  // ── Helper: single detail row ───────────────────────────────────────────────
  function detailRow(label, value) {
    return `
      <div class="detail-section">
        <div class="detail-label">${label}</div>
        <div class="detail-value">${escapeHtml(String(value))}</div>
      </div>`;
  }

  // ── Helper: tags detail row ─────────────────────────────────────────────────
  function tagsRow(label, items) {
    const tags = items.map(t => `<span class="tag">${escapeHtml(t)}</span>`).join("");
    return `
      <div class="detail-section">
        <div class="detail-label">${label}</div>
        <div class="tags" style="margin-top:6px;">${tags}</div>
      </div>`;
  }

  // ── Helper: HTML escape ─────────────────────────────────────────────────────
  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
});
