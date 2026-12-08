"use strict";

(function () {
  const VIEW_TITLES = {
    overview: "Overview & Owner Journey",
    business: "Business Profile & Products",
    content: "Content Studio",
    audiences: "Audiences & Promotional Offers",
    campaigns: "Campaign Planner",
    analytics: "Analytics & Improvement Insights",
    model: "Small Business Value & Pricing",
  };

  const state = {
    activeView: "overview",
    data: null,
  };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attrs || {}).forEach(([k, v]) => {
      node.setAttribute(k, String(v));
    });
    return node;
  }

  function formatMoney(num) {
    const val = Number(num || 0);
    return "$" + val.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).replace(/\.00$/, "");
  }

  function formatInt(num) {
    return Number(num || 0).toLocaleString("en-US");
  }

  function showToast(message, type) {
    const region = document.getElementById("live-status");
    region.textContent = "";
    const box = el("div", "toast-msg " + (type === "error" ? "is-error" : "is-success"), message);
    region.appendChild(box);
    window.clearTimeout(showToast._timer);
    showToast._timer = window.setTimeout(() => {
      region.textContent = "";
    }, 4500);
  }

  async function apiRequest(url, options) {
    const opts = Object.assign(
      {
        headers: { "Content-Type": "application/json" },
      },
      options || {}
    );
    const resp = await fetch(url, opts);
    let payload = {};
    try {
      payload = await resp.json();
    } catch (_err) {
      payload = {};
    }
    if (!resp.ok) {
      throw new Error(payload.error || "Request failed (" + resp.status + ").");
    }
    return payload;
  }

  function setOptions(selectEl, items, selectedValue) {
    selectEl.textContent = "";
    items.forEach((item) => {
      const opt = document.createElement("option");
      if (typeof item === "object") {
        opt.value = String(item.value);
        opt.textContent = item.label;
      } else {
        opt.value = item;
        opt.textContent = item;
      }
      if (selectedValue !== undefined && String(selectedValue) === opt.value) {
        opt.selected = true;
      }
      selectEl.appendChild(opt);
    });
  }

  function switchView(viewName, focusMain) {
    if (!VIEW_TITLES[viewName]) {
      return;
    }
    state.activeView = viewName;

    document.querySelectorAll(".view-section").forEach((sec) => {
      sec.classList.toggle("hidden", sec.id !== "view-" + viewName);
    });

    document.querySelectorAll(".nav-btn").forEach((btn) => {
      const isCurrent = btn.dataset.view === viewName;
      btn.classList.toggle("is-active", isCurrent);
      if (isCurrent) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    });

    document.getElementById("topbar-view-title").textContent = VIEW_TITLES[viewName];

    if (focusMain) {
      document.getElementById("main-content").focus();
    }
  }

  function renderHeaderAndMeta() {
    const { business, meta } = state.data;
    document.getElementById("topbar-business-meta").textContent =
      business.name + " • " + business.category + " • " + business.location;

    const pill = document.getElementById("sidebar-engine-pill");
    const pillText = document.getElementById("sidebar-engine-text");
    const badge = document.getElementById("topbar-ai-badge");
    const aiDesc = document.getElementById("ai-mode-description");

    pill.classList.toggle("is-live", Boolean(meta.ai_configured));
    pillText.textContent = meta.engine_label;
    badge.textContent = meta.ai_configured ? "Configured AI" : "Demo AI Mode";
    aiDesc.textContent = meta.ai_configured
      ? "Using server-configured AI model (" + meta.engine_label + ") with automatic local fallback."
      : "Running on MarketMate's deterministic local marketing engine. No external AI API key or social platform is connected.";
  }

  function renderOverview() {
    const { business, products, campaigns, contents, analytics } = state.data;
    const summary = analytics.summary;

    document.getElementById("overview-category-badge").textContent = business.category;
    document.getElementById("overview-business-name").textContent = business.name;
    document.getElementById("overview-tagline").textContent = business.tagline;
    document.getElementById("overview-location-budget").textContent =
      business.location + " • Target: " + business.target_area + " • Budget: " + formatMoney(business.monthly_budget) + "/mo";

    document.getElementById("kpi-products").textContent = formatInt(products.length);
    document.getElementById("kpi-campaigns").textContent = formatInt(campaigns.length);
    const activeCount = campaigns.filter((c) => c.status === "Active").length;
    document.getElementById("kpi-campaigns-sub").textContent = activeCount + " currently active";
    document.getElementById("kpi-revenue").textContent = formatMoney(summary.total_revenue);
    document.getElementById("kpi-redemptions-sub").textContent = formatInt(summary.total_redemptions) + " sample redemptions";
    document.getElementById("kpi-suggestions").textContent = formatInt(analytics.suggestions.length);

    const milestones = [
      {
        label: "Set up your business profile & brand voice",
        done: Boolean(business.name && business.location),
        target: "business",
      },
      {
        label: "Add at least 1 product or service with selling points",
        done: products.length > 0,
        target: "business",
      },
      {
        label: "Generate promotional captions & WhatsApp copy",
        done: contents.length > 0,
        target: "content",
      },
      {
        label: "Plan a targeted marketing campaign with checklist",
        done: campaigns.length > 0,
        target: "campaigns",
      },
      {
        label: "Review sample analytics & improvement suggestions",
        done: analytics.suggestions.length > 0,
        target: "analytics",
      },
    ];

    const completedCount = milestones.filter((m) => m.done).length;
    document.getElementById("journey-progress-badge").textContent =
      completedCount + "/" + milestones.length + " complete";

    const listEl = document.getElementById("journey-list");
    listEl.textContent = "";
    milestones.forEach((step, idx) => {
      const li = el("li", "journey-item" + (step.done ? " is-done" : ""));
      const left = el("div", "journey-left");
      const check = el("span", "journey-check", step.done ? "✓" : String(idx + 1));
      check.setAttribute("aria-hidden", "true");
      left.appendChild(check);
      left.appendChild(el("span", null, step.label));

      const jumpBtn = el("button", "btn btn-secondary btn-sm", step.done ? "Review" : "Start");
      jumpBtn.type = "button";
      jumpBtn.addEventListener("click", () => switchView(step.target, true));

      li.appendChild(left);
      li.appendChild(jumpBtn);
      listEl.appendChild(li);
    });

    const topBox = document.getElementById("overview-top-suggestion");
    topBox.textContent = "";
    const topSug = analytics.suggestions[0];
    if (!topSug) {
      topBox.appendChild(el("p", "muted-meta", "Create a campaign to unlock improvement recommendations."));
    } else {
      topBox.appendChild(buildSuggestionCard(topSug));
    }
  }

  function renderBusinessAndProducts() {
    const { business, products, meta } = state.data;

    setOptions(document.getElementById("biz-category"), meta.categories, business.category);
    setOptions(document.getElementById("biz-voice"), meta.brand_voices, business.brand_voice);

    document.getElementById("biz-name").value = business.name || "";
    document.getElementById("biz-location").value = business.location || "";
    document.getElementById("biz-budget").value = business.monthly_budget ?? 0;
    document.getElementById("biz-target-area").value = business.target_area || "";
    document.getElementById("biz-tagline").value = business.tagline || "";
    document.getElementById("biz-description").value = business.description || "";

    document.getElementById("catalog-count-badge").textContent = products.length + " item" + (products.length === 1 ? "" : "s");

    const list = document.getElementById("products-list");
    list.textContent = "";
    if (products.length === 0) {
      list.appendChild(el("p", "muted-meta", "No products added yet. Use the form above to add your first item or service."));
      return;
    }

    products.forEach((prod) => {
      const card = el("article", "mini-card");
      const top = el("div", "mini-card-top");
      top.appendChild(el("h4", null, prod.name));
      top.appendChild(
        el("span", "badge " + (prod.in_stock ? "badge-success" : "badge-neutral"), prod.in_stock ? "Available" : "Paused")
      );

      const priceLine = formatMoney(prod.price) + (prod.cost > 0 ? " • Unit profit: " + formatMoney(prod.price - prod.cost) : "");
      card.appendChild(top);
      card.appendChild(el("p", null, prod.category + " • " + priceLine));
      card.appendChild(el("p", null, prod.selling_points));
      card.appendChild(el("p", "muted-meta", "Best time: " + prod.ideal_occasion));

      const actions = el("div", "card-actions");

      const writeBtn = el("button", "btn btn-primary btn-sm", "Write Caption");
      writeBtn.type = "button";
      writeBtn.addEventListener("click", () => {
        document.getElementById("content-product").value = String(prod.id);
        switchView("content", true);
      });

      const editBtn = el("button", "btn btn-secondary btn-sm", "Edit");
      editBtn.type = "button";
      editBtn.addEventListener("click", () => populateProductForm(prod));

      const delBtn = el("button", "btn btn-danger-ghost btn-sm", "Delete");
      delBtn.type = "button";
      delBtn.addEventListener("click", () => handleDeleteProduct(prod.id, prod.name));

      actions.appendChild(writeBtn);
      actions.appendChild(editBtn);
      actions.appendChild(delBtn);
      card.appendChild(actions);
      list.appendChild(card);
    });
  }

  function populateProductForm(prod) {
    document.getElementById("prod-id").value = String(prod.id);
    document.getElementById("prod-name").value = prod.name;
    document.getElementById("prod-category").value = prod.category;
    document.getElementById("prod-price").value = prod.price;
    document.getElementById("prod-cost").value = prod.cost > 0 ? prod.cost : "";
    document.getElementById("prod-points").value = prod.selling_points;
    document.getElementById("prod-occasion").value = prod.ideal_occasion;
    document.getElementById("prod-stock").checked = Boolean(prod.in_stock);

    document.getElementById("product-form-title").textContent = "Editing: " + prod.name;
    document.getElementById("btn-save-product").textContent = "Update Product";
    document.getElementById("btn-cancel-product-edit").classList.remove("hidden");
    document.getElementById("prod-name").focus();
  }

  function resetProductForm() {
    document.getElementById("product-form").reset();
    document.getElementById("prod-id").value = "";
    document.getElementById("prod-stock").checked = true;
    document.getElementById("product-form-title").textContent = "2. Add or Edit Product / Service";
    document.getElementById("btn-save-product").textContent = "Add Product / Service";
    document.getElementById("btn-cancel-product-edit").classList.add("hidden");
  }

  function renderContentStudio() {
    const { products, contents, meta } = state.data;

    const prodSelect = document.getElementById("content-product");
    const currentProdVal = prodSelect.value;
    if (products.length === 0) {
      setOptions(prodSelect, [{ value: "", label: "Add a product first in Business & Products" }]);
    } else {
      setOptions(
        prodSelect,
        products.map((p) => ({ value: p.id, label: p.name + " (" + formatMoney(p.price) + ")" })),
        currentProdVal || products[0].id
      );
    }

    const platSelect = document.getElementById("content-platform");
    setOptions(platSelect, meta.platforms, platSelect.value || meta.platforms[0]);

    const goalSelect = document.getElementById("content-goal");
    setOptions(goalSelect, meta.goals, goalSelect.value || meta.goals[0]);

    const toneSelect = document.getElementById("content-tone");
    setOptions(toneSelect, meta.tones, toneSelect.value || meta.tones[0]);

    document.getElementById("btn-generate-content").disabled = products.length === 0;

    const preview = document.getElementById("latest-content-preview");
    preview.textContent = "";
    const latest = contents[0];
    if (!latest) {
      document.getElementById("content-preview-meta").textContent = "No drafts yet.";
      preview.appendChild(el("p", "muted-meta", "Pick a product and channel on the left to generate your first post."));
    } else {
      document.getElementById("content-preview-meta").textContent =
        latest.platform + " • " + latest.product_name + " • " + latest.engine_mode;

      const blocks = [
        { label: "Headline", value: latest.headline },
        { label: "Post Caption", value: latest.caption },
        { label: "Call to Action", value: latest.cta },
        { label: "Hashtags", value: latest.hashtags },
        { label: "WhatsApp / SMS Quick Blurb", value: latest.short_message },
      ];

      blocks.forEach((blk) => {
        const box = el("div", "preview-box");
        const header = el("div", "preview-box-header");
        header.appendChild(el("span", "preview-label", blk.label));
        const copyBtn = el("button", "btn btn-ghost btn-sm", "Copy");
        copyBtn.type = "button";
        copyBtn.setAttribute("aria-label", "Copy " + blk.label);
        copyBtn.addEventListener("click", () => copyText(blk.value, blk.label));
        header.appendChild(copyBtn);
        box.appendChild(header);
        box.appendChild(el("p", "preview-text", blk.value));
        preview.appendChild(box);
      });
    }

    const library = document.getElementById("content-library-list");
    library.textContent = "";
    if (contents.length === 0) {
      library.appendChild(el("p", "muted-meta", "Your generated promotional drafts will be saved here."));
      return;
    }

    contents.forEach((item) => {
      const card = el("article", "mini-card");
      const top = el("div", "mini-card-top");
      top.appendChild(el("h4", null, item.headline));
      top.appendChild(el("span", "badge badge-accent", item.platform));
      card.appendChild(top);
      card.appendChild(el("p", "muted-meta", item.product_name + " • " + item.tone));
      card.appendChild(el("p", null, item.caption));
      card.appendChild(el("p", "muted-meta", item.hashtags));

      const actions = el("div", "card-actions");
      const copyAllBtn = el("button", "btn btn-secondary btn-sm", "Copy Full Post");
      copyAllBtn.type = "button";
      copyAllBtn.addEventListener("click", () =>
        copyText(item.headline + "\n\n" + item.caption + "\n\n" + item.hashtags, "Full post")
      );

      const delBtn = el("button", "btn btn-danger-ghost btn-sm", "Remove");
      delBtn.type = "button";
      delBtn.addEventListener("click", () => handleDeleteContent(item.id));

      actions.appendChild(copyAllBtn);
      actions.appendChild(delBtn);
      card.appendChild(actions);
      library.appendChild(card);
    });
  }

  function renderAudiencesAndOffers() {
    const { audiences, offers } = state.data.recommendations;

    const audContainer = document.getElementById("audience-cards");
    audContainer.textContent = "";
    audiences.forEach((seg) => {
      const card = el("article", "mini-card");
      const top = el("div", "mini-card-top");
      top.appendChild(el("h4", null, seg.name));
      top.appendChild(el("span", "badge badge-neutral", seg.peak_window));
      card.appendChild(top);
      card.appendChild(el("p", null, seg.fit_reason));
      card.appendChild(el("p", "muted-meta", "Best channels: " + seg.best_channels.join(", ")));
      card.appendChild(el("p", "muted-meta", "Angle: " + seg.messaging_angle));

      const actions = el("div", "card-actions");
      const campBtn = el("button", "btn btn-primary btn-sm", "Plan Campaign");
      campBtn.type = "button";
      campBtn.addEventListener("click", () => {
        if (seg.recommended_product_id) {
          document.getElementById("camp-product").value = String(seg.recommended_product_id);
        }
        document.getElementById("camp-audience").value = seg.name;
        document.getElementById("camp-channel").value = seg.best_channels[0] || "Instagram";
        document.getElementById("camp-title").value = seg.name + " Spotlight";
        switchView("campaigns", true);
        showToast("Pre-filled Campaign Planner for " + seg.name + ".", "success");
      });

      const postBtn = el("button", "btn btn-secondary btn-sm", "Draft Post");
      postBtn.type = "button";
      postBtn.addEventListener("click", () => {
        if (seg.recommended_product_id) {
          document.getElementById("content-product").value = String(seg.recommended_product_id);
        }
        document.getElementById("content-platform").value = seg.best_channels[0] || "Instagram";
        switchView("content", true);
      });

      actions.appendChild(campBtn);
      actions.appendChild(postBtn);
      card.appendChild(actions);
      audContainer.appendChild(card);
    });

    const offerContainer = document.getElementById("offer-cards");
    offerContainer.textContent = "";
    offers.forEach((offer) => {
      const card = el("article", "mini-card");
      const top = el("div", "mini-card-top");
      top.appendChild(el("h4", null, offer.title));
      top.appendChild(el("span", "badge badge-accent", offer.offer_type));
      card.appendChild(top);
      card.appendChild(el("p", null, offer.guardrail));
      card.appendChild(el("p", "muted-meta", offer.margin_note));

      const actions = el("div", "card-actions");
      const useInContent = el("button", "btn btn-secondary btn-sm", "Use in Content Studio");
      useInContent.type = "button";
      useInContent.addEventListener("click", () => {
        if (offer.recommended_product_id) {
          document.getElementById("content-product").value = String(offer.recommended_product_id);
        }
        document.getElementById("content-goal").value = offer.best_goal;
        document.getElementById("content-offer").value = offer.title;
        switchView("content", true);
      });

      const useInCamp = el("button", "btn btn-primary btn-sm", "Launch as Campaign");
      useInCamp.type = "button";
      useInCamp.addEventListener("click", () => {
        if (offer.recommended_product_id) {
          document.getElementById("camp-product").value = String(offer.recommended_product_id);
        }
        document.getElementById("camp-offer").value = offer.title;
        document.getElementById("camp-goal").value = offer.best_goal;
        document.getElementById("camp-title").value = offer.offer_type + " Campaign";
        switchView("campaigns", true);
      });

      actions.appendChild(useInContent);
      actions.appendChild(useInCamp);
      card.appendChild(actions);
      offerContainer.appendChild(card);
    });
  }

  function renderCampaignPlanner() {
    const { products, campaigns, recommendations, meta } = state.data;

    const prodSel = document.getElementById("camp-product");
    if (products.length === 0) {
      setOptions(prodSel, [{ value: "", label: "Add a product first" }]);
    } else {
      setOptions(
        prodSel,
        products.map((p) => ({ value: p.id, label: p.name })),
        prodSel.value || products[0].id
      );
    }

    const chSel = document.getElementById("camp-channel");
    setOptions(chSel, meta.platforms, chSel.value || meta.platforms[0]);

    const goalSel = document.getElementById("camp-goal");
    setOptions(goalSel, meta.goals, goalSel.value || meta.goals[0]);

    const audDatalist = document.getElementById("audience-suggestions-list");
    audDatalist.textContent = "";
    recommendations.audiences.forEach((seg) => {
      const opt = document.createElement("option");
      opt.value = seg.name;
      audDatalist.appendChild(opt);
    });

    if (!document.getElementById("camp-start").value) {
      const today = new Date().toISOString().slice(0, 10);
      const twoWeeks = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10);
      document.getElementById("camp-start").value = today;
      document.getElementById("camp-end").value = twoWeeks;
    }

    document.getElementById("btn-create-campaign").disabled = products.length === 0;

    const listEl = document.getElementById("campaigns-list");
    listEl.textContent = "";
    if (campaigns.length === 0) {
      listEl.appendChild(el("p", "muted-meta", "No campaigns yet. Use the planner above to organize your next local promotion."));
      return;
    }

    campaigns.forEach((camp) => {
      const card = el("article", "campaign-card");
      const header = el("div", "campaign-header");

      const titleWrap = el("div");
      titleWrap.appendChild(el("h4", null, camp.title));
      titleWrap.appendChild(
        el("p", "muted-meta", camp.product_name + " • Audience: " + camp.audience_name + " • Offer: " + camp.offer_title)
      );

      const controls = el("div", "card-actions");
      const statusSel = document.createElement("select");
      statusSel.setAttribute("aria-label", "Status for " + camp.title);
      setOptions(statusSel, meta.statuses, camp.status);
      statusSel.addEventListener("change", () =>
        handlePatchCampaign(camp.id, { status: statusSel.value }, "Campaign status updated.")
      );

      const delBtn = el("button", "btn btn-danger-ghost btn-sm", "Delete");
      delBtn.type = "button";
      delBtn.addEventListener("click", () => handleDeleteCampaign(camp.id, camp.title));

      controls.appendChild(statusSel);
      controls.appendChild(delBtn);

      header.appendChild(titleWrap);
      header.appendChild(controls);
      card.appendChild(header);

      const metaRow = el("div", "campaign-meta-row");
      metaRow.appendChild(el("span", null, "Channel: " + camp.channel));
      metaRow.appendChild(el("span", null, "Goal: " + camp.goal));
      metaRow.appendChild(el("span", null, "Dates: " + camp.start_date + " to " + camp.end_date));
      metaRow.appendChild(el("span", null, "Budget: " + formatMoney(camp.budget)));
      card.appendChild(metaRow);

      const checklist = el("ul", "checklist-items");
      (camp.checklist || []).forEach((step, idx) => {
        const li = el("li", "checklist-item");
        const label = document.createElement("label");
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.checked = Boolean(step.done);
        checkbox.addEventListener("change", () => {
          const updatedChecklist = camp.checklist.map((item, i) =>
            i === idx ? { label: item.label, done: checkbox.checked } : item
          );
          handlePatchCampaign(camp.id, { checklist: updatedChecklist }, "Checklist saved.");
        });
        label.appendChild(checkbox);
        label.appendChild(el("span", null, step.label));
        li.appendChild(label);
        checklist.appendChild(li);
      });

      card.appendChild(checklist);
      listEl.appendChild(card);
    });
  }

  function buildSuggestionCard(sug) {
    const card = el("article", "mini-card");
    const top = el("div", "mini-card-top");
    top.appendChild(el("h4", null, sug.title));
    const sevClass =
      sug.severity === "win"
        ? "badge-success"
        : sug.severity === "attention"
        ? "badge-attention"
        : "badge-accent";
    const sevText =
      sug.severity === "win" ? "Strong Signal" : sug.severity === "attention" ? "Needs Attention" : "Opportunity";
    top.appendChild(el("span", "badge " + sevClass, sevText));

    card.appendChild(top);
    card.appendChild(el("p", "muted-meta", "Evidence: " + sug.metric_evidence));
    card.appendChild(el("p", null, sug.recommendation));

    const actions = el("div", "card-actions");
    const btn = el("button", "btn btn-primary btn-sm", sug.action_label || "Take Action");
    btn.type = "button";
    btn.addEventListener("click", () => {
      if (sug.prefill) {
        if (sug.prefill.product_id) {
          document.getElementById("content-product").value = String(sug.prefill.product_id);
        }
        if (sug.prefill.platform) {
          document.getElementById("content-platform").value = sug.prefill.platform;
        }
        if (sug.prefill.tone) {
          document.getElementById("content-tone").value = sug.prefill.tone;
        }
        if (sug.prefill.goal) {
          document.getElementById("content-goal").value = sug.prefill.goal;
        }
      }
      switchView(sug.action_target || "content", true);
    });
    actions.appendChild(btn);
    card.appendChild(actions);
    return card;
  }

  function renderAnalyticsChart(channels) {
    const container = document.getElementById("channel-chart-container");
    container.textContent = "";

    if (!channels || channels.length === 0) {
      container.appendChild(el("p", "muted-meta", "No channel data yet."));
      return;
    }

    const maxVal = Math.max(
      10,
      ...channels.map((c) => Math.max(c.clicks, c.redemptions))
    );

    const width = 520;
    const height = 220;
    const leftPad = 148;
    const rightPad = 48;
    const barAreaWidth = width - leftPad - rightPad;
    const rowHeight = Math.min(54, Math.floor((height - 32) / channels.length));

    const svg = svgEl("svg", {
      viewBox: "0 0 " + width + " " + height,
      class: "chart-svg",
      role: "img",
      "aria-label": "Sample clicks and offer redemptions by marketing channel",
    });

    // Legend
    svg.appendChild(svgEl("rect", { x: leftPad, y: 6, width: 12, height: 12, rx: 3, fill: "#c2410c" }));
    const leg1 = svgEl("text", { x: leftPad + 18, y: 16, "font-size": 11, fill: "#57534e" });
    leg1.textContent = "Sample Clicks";
    svg.appendChild(leg1);

    svg.appendChild(svgEl("rect", { x: leftPad + 115, y: 6, width: 12, height: 12, rx: 3, fill: "#166534" }));
    const leg2 = svgEl("text", { x: leftPad + 133, y: 16, "font-size": 11, fill: "#57534e" });
    leg2.textContent = "Redemptions";
    svg.appendChild(leg2);

    channels.forEach((ch, idx) => {
      const yBase = 34 + idx * rowHeight;
      const label = svgEl("text", {
        x: 4,
        y: yBase + 18,
        "font-size": 12,
        "font-weight": "600",
        fill: "#1c1917",
      });
      label.textContent = ch.channel.length > 21 ? ch.channel.slice(0, 20) + "…" : ch.channel;
      svg.appendChild(label);

      const clickWidth = Math.max(2, Math.round((ch.clicks / maxVal) * barAreaWidth));
      svg.appendChild(
        svgEl("rect", {
          x: leftPad,
          y: yBase + 2,
          width: clickWidth,
          height: 12,
          rx: 4,
          fill: "#c2410c",
        })
      );
      const clickVal = svgEl("text", {
        x: leftPad + clickWidth + 6,
        y: yBase + 12,
        "font-size": 11,
        fill: "#1c1917",
      });
      clickVal.textContent = String(ch.clicks);
      svg.appendChild(clickVal);

      const redWidth = Math.max(2, Math.round((ch.redemptions / maxVal) * barAreaWidth));
      svg.appendChild(
        svgEl("rect", {
          x: leftPad,
          y: yBase + 17,
          width: redWidth,
          height: 12,
          rx: 4,
          fill: "#166534",
        })
      );
      const redVal = svgEl("text", {
        x: leftPad + redWidth + 6,
        y: yBase + 27,
        "font-size": 11,
        fill: "#166534",
      });
      redVal.textContent = String(ch.redemptions);
      svg.appendChild(redVal);
    });

    container.appendChild(svg);

    // Screen-reader text alternative: the SVG bars are invisible to assistive tech.
    const summary = document.createElement("ul");
    summary.className = "sr-only";
    channels.forEach((ch) => {
      const item = document.createElement("li");
      item.textContent = ch.channel + ": " + ch.clicks + " clicks, " + ch.redemptions + " redemptions";
      summary.appendChild(item);
    });
    container.appendChild(summary);
  }

  function renderAnalytics() {
    const { analytics } = state.data;
    const s = analytics.summary;

    document.getElementById("sample-analytics-notice").textContent = analytics.sample_notice;
    document.getElementById("an-impressions").textContent = formatInt(s.total_impressions);
    document.getElementById("an-clicks").textContent = formatInt(s.total_clicks);
    document.getElementById("an-ctr-note").textContent = s.overall_ctr + "% click-through rate";
    document.getElementById("an-redemptions").textContent = formatInt(s.total_redemptions);
    document.getElementById("an-conv-note").textContent = s.overall_conversion + "% click-to-redemption";
    document.getElementById("an-revenue").textContent = formatMoney(s.total_revenue);
    document.getElementById("an-roas-note").textContent = s.roas + "x sample return on " + formatMoney(s.total_budget) + " budget";

    renderAnalyticsChart(analytics.channels);

    const sugContainer = document.getElementById("suggestions-list");
    sugContainer.textContent = "";
    analytics.suggestions.forEach((sug) => {
      sugContainer.appendChild(buildSuggestionCard(sug));
    });

    const tbody = document.getElementById("analytics-table-body");
    tbody.textContent = "";
    if (analytics.campaigns.length === 0) {
      const tr = document.createElement("tr");
      const td = el("td", "muted-meta", "No campaigns found.");
      td.colSpan = 7;
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    analytics.campaigns.forEach((row) => {
      const tr = document.createElement("tr");
      tr.appendChild(el("td", null, row.title));
      tr.appendChild(el("td", null, row.channel));
      tr.appendChild(el("td", null, formatInt(row.impressions)));
      tr.appendChild(el("td", null, formatInt(row.clicks) + " (" + row.ctr + "%)"));
      tr.appendChild(el("td", null, formatInt(row.redemptions) + " (" + row.conversion_rate + "%)"));
      tr.appendChild(el("td", null, formatMoney(row.revenue)));

      const tdAction = document.createElement("td");
      const simBtn = el("button", "btn btn-secondary btn-sm", "Adjust Sample");
      simBtn.type = "button";
      simBtn.addEventListener("click", () => openMetricsSim(row));
      tdAction.appendChild(simBtn);
      tr.appendChild(tdAction);

      tbody.appendChild(tr);
    });
  }

  let simReturnFocus = null;

  function closeMetricsSim() {
    document.getElementById("metrics-sim-form").classList.add("hidden");
    if (simReturnFocus && typeof simReturnFocus.focus === "function") {
      simReturnFocus.focus();
    }
    simReturnFocus = null;
  }

  function openMetricsSim(row) {
    document.getElementById("sim-campaign-id").value = String(row.id);
    document.getElementById("sim-campaign-label").textContent = "Campaign: " + row.title + " (" + row.channel + ")";
    document.getElementById("sim-impressions").value = row.impressions;
    document.getElementById("sim-clicks").value = row.clicks;
    document.getElementById("sim-redemptions").value = row.redemptions;
    document.getElementById("sim-revenue").value = row.revenue;
    simReturnFocus = document.activeElement;
    document.getElementById("metrics-sim-form").classList.remove("hidden");
    document.getElementById("sim-impressions").focus();
  }

  function renderBusinessModel() {
    const { competitors, revenue_tiers, growth_path } = state.data.meta;

    const compBody = document.getElementById("competitor-table-body");
    compBody.textContent = "";
    competitors.forEach((row) => {
      const tr = document.createElement("tr");
      tr.appendChild(el("th", null, row.criterion));
      tr.appendChild(el("td", null, row.marketmate));
      tr.appendChild(el("td", null, row.generic_chatbots));
      tr.appendChild(el("td", null, row.enterprise_suites));
      tr.appendChild(el("td", null, row.agencies));
      compBody.appendChild(tr);
    });

    const tiersGrid = document.getElementById("revenue-tiers-grid");
    tiersGrid.textContent = "";
    revenue_tiers.forEach((tier) => {
      const card = el("article", "mini-card" + (tier.highlight ? " is-highlighted" : ""));
      const top = el("div", "mini-card-top");
      top.appendChild(el("h4", null, tier.name));
      top.appendChild(el("span", "badge " + (tier.highlight ? "badge-accent" : "badge-neutral"), tier.price));
      card.appendChild(top);
      card.appendChild(el("p", null, tier.target));
      card.appendChild(el("p", "muted-meta", tier.limits));
      tiersGrid.appendChild(card);
    });

    const roadmap = document.getElementById("growth-roadmap-list");
    roadmap.textContent = "";
    growth_path.forEach((step) => {
      const box = el("article", "mini-card");
      box.appendChild(el("h4", null, step.phase));
      box.appendChild(el("p", null, step.detail));
      roadmap.appendChild(box);
    });
  }

  function renderAll() {
    if (!state.data) {
      return;
    }
    renderHeaderAndMeta();
    renderOverview();
    renderBusinessAndProducts();
    renderContentStudio();
    renderAudiencesAndOffers();
    renderCampaignPlanner();
    renderAnalytics();
    renderBusinessModel();
  }

  async function copyText(text, label) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const temp = document.createElement("textarea");
        temp.value = text;
        temp.setAttribute("readonly", "");
        temp.style.position = "absolute";
        temp.style.left = "-9999px";
        document.body.appendChild(temp);
        temp.select();
        document.execCommand("copy");
        document.body.removeChild(temp);
      }
      showToast(label + " copied to clipboard.", "success");
    } catch (_err) {
      showToast("Could not copy automatically. Please select and copy manually.", "error");
    }
  }

  async function loadBootstrap() {
    const loadingEl = document.getElementById("loading-state");
    const errEl = document.getElementById("error-state");
    loadingEl.classList.remove("hidden");
    errEl.classList.add("hidden");

    try {
      state.data = await apiRequest("/api/bootstrap");
      loadingEl.classList.add("hidden");
      renderAll();
      switchView(state.activeView, false);
    } catch (err) {
      loadingEl.classList.add("hidden");
      document.getElementById("global-error-text").textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  async function handleSaveBusiness(event) {
    event.preventDefault();
    const payload = {
      name: document.getElementById("biz-name").value,
      category: document.getElementById("biz-category").value,
      location: document.getElementById("biz-location").value,
      brand_voice: document.getElementById("biz-voice").value,
      target_area: document.getElementById("biz-target-area").value,
      monthly_budget: document.getElementById("biz-budget").value || 0,
      tagline: document.getElementById("biz-tagline").value,
      description: document.getElementById("biz-description").value,
    };

    try {
      const res = await apiRequest("/api/business", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      state.data.business = res.business;
      state.data.recommendations = res.recommendations;
      state.data.analytics = res.analytics;
      renderAll();
      showToast("Business profile saved and recommendations updated.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleSaveProduct(event) {
    event.preventDefault();
    const editId = document.getElementById("prod-id").value;
    const payload = {
      name: document.getElementById("prod-name").value,
      category: document.getElementById("prod-category").value,
      price: document.getElementById("prod-price").value,
      cost: document.getElementById("prod-cost").value || 0,
      selling_points: document.getElementById("prod-points").value,
      ideal_occasion: document.getElementById("prod-occasion").value,
      in_stock: document.getElementById("prod-stock").checked,
    };

    try {
      const res = await apiRequest(editId ? "/api/products/" + editId : "/api/products", {
        method: editId ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      state.data.products = res.products;
      state.data.recommendations = res.recommendations;
      state.data.analytics = res.analytics;
      resetProductForm();
      renderAll();
      showToast(editId ? "Product updated." : "Product added to catalog.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleDeleteProduct(id, name) {
    try {
      const res = await apiRequest("/api/products/" + id, { method: "DELETE" });
      state.data.products = res.products;
      state.data.campaigns = res.campaigns;
      state.data.recommendations = res.recommendations;
      state.data.analytics = res.analytics;
      if (document.getElementById("prod-id").value === String(id)) {
        resetProductForm();
      }
      renderAll();
      showToast("Removed '" + name + "' from catalog.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleGenerateContent(event) {
    event.preventDefault();
    const btn = document.getElementById("btn-generate-content");
    btn.disabled = true;
    btn.textContent = "Generating...";

    const payload = {
      product_id: document.getElementById("content-product").value,
      platform: document.getElementById("content-platform").value,
      goal: document.getElementById("content-goal").value,
      tone: document.getElementById("content-tone").value,
      offer_highlight: document.getElementById("content-offer").value,
    };

    try {
      const res = await apiRequest("/api/content/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.data.contents = res.contents;
      renderAll();
      showToast("Promotional copy generated and saved to library.", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = state.data.products.length === 0;
      btn.textContent = "Generate Promotional Copy";
    }
  }

  async function handleDeleteContent(id) {
    try {
      const res = await apiRequest("/api/content/" + id, { method: "DELETE" });
      state.data.contents = res.contents;
      renderAll();
      showToast("Draft removed.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleCreateCampaign(event) {
    event.preventDefault();
    const payload = {
      title: document.getElementById("camp-title").value,
      product_id: document.getElementById("camp-product").value,
      audience_name: document.getElementById("camp-audience").value,
      offer_title: document.getElementById("camp-offer").value,
      channel: document.getElementById("camp-channel").value,
      goal: document.getElementById("camp-goal").value,
      start_date: document.getElementById("camp-start").value,
      end_date: document.getElementById("camp-end").value,
      budget: document.getElementById("camp-budget").value || 0,
      status: "Planned",
    };

    try {
      const res = await apiRequest("/api/campaigns", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.data.campaigns = res.campaigns;
      state.data.analytics = res.analytics;
      document.getElementById("camp-title").value = "";
      document.getElementById("camp-offer").value = "";
      renderAll();
      showToast("Campaign plan created with launch checklist.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handlePatchCampaign(id, payload, successMsg) {
    try {
      const res = await apiRequest("/api/campaigns/" + id, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      state.data.campaigns = res.campaigns;
      state.data.analytics = res.analytics;
      renderAll();
      showToast(successMsg, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleDeleteCampaign(id, title) {
    try {
      const res = await apiRequest("/api/campaigns/" + id, { method: "DELETE" });
      state.data.campaigns = res.campaigns;
      state.data.analytics = res.analytics;
      renderAll();
      showToast("Deleted campaign '" + title + "'.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleSimSubmit(event) {
    event.preventDefault();
    const id = document.getElementById("sim-campaign-id").value;
    const payload = {
      sample_impressions: document.getElementById("sim-impressions").value,
      sample_clicks: document.getElementById("sim-clicks").value,
      sample_redemptions: document.getElementById("sim-redemptions").value,
      sample_revenue: document.getElementById("sim-revenue").value,
    };
    await handlePatchCampaign(id, payload, "Sample metrics updated and improvement suggestions recalculated.");
    document.getElementById("metrics-sim-form").classList.add("hidden");
  }

  async function handleResetDemo() {
    try {
      state.data = await apiRequest("/api/demo/reset", { method: "POST" });
      resetProductForm();
      renderAll();
      showToast("Demo dataset restored for Roast & Crumb Bakery Cafe.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function wireEvents() {
    const navButtons = Array.from(document.querySelectorAll(".nav-btn"));
    navButtons.forEach((btn, idx) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view, false));
      btn.addEventListener("keydown", (event) => {
        if (event.key === "ArrowDown" || event.key === "ArrowRight") {
          event.preventDefault();
          const next = navButtons[(idx + 1) % navButtons.length];
          next.focus();
          switchView(next.dataset.view, false);
        } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
          event.preventDefault();
          const prev = navButtons[(idx - 1 + navButtons.length) % navButtons.length];
          prev.focus();
          switchView(prev.dataset.view, false);
        }
      });
    });

    document.querySelectorAll("[data-jump]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.jump, true));
    });

    document.getElementById("btn-quick-content").addEventListener("click", () => switchView("content", true));
    document.getElementById("btn-retry-load").addEventListener("click", loadBootstrap);
    document.getElementById("btn-reset-demo").addEventListener("click", handleResetDemo);
    document.getElementById("btn-cancel-product-edit").addEventListener("click", resetProductForm);
    document.getElementById("btn-close-sim").addEventListener("click", closeMetricsSim);
    document.getElementById("metrics-sim-form").addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeMetricsSim();
      }
    });

    document.getElementById("business-form").addEventListener("submit", handleSaveBusiness);
    document.getElementById("product-form").addEventListener("submit", handleSaveProduct);
    document.getElementById("content-form").addEventListener("submit", handleGenerateContent);
    document.getElementById("campaign-form").addEventListener("submit", handleCreateCampaign);
    document.getElementById("metrics-sim-form").addEventListener("submit", handleSimSubmit);
  }

  document.addEventListener("DOMContentLoaded", () => {
    wireEvents();
    loadBootstrap();
  });
})();
