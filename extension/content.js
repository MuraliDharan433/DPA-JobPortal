// Reads the job on the page YOU are viewing (you are already logged in) and sends it to your local dashboard.
(function () {
  const SITE_RULES = {
    linkedin: {
      title: [".job-details-jobs-unified-top-card__job-title", ".top-card-layout__title"],
      company: [".job-details-jobs-unified-top-card__company-name", ".topcard__org-name-link", ".top-card-layout__card a[href*='/company/']"],
      location: [".job-details-jobs-unified-top-card__primary-description-container", ".topcard__flavor--bullet"],
      description: [".jobs-description__content", ".jobs-box__html-content", ".show-more-less-html__markup", "#job-details"],
    },
    naukri: {
      title: ["h1.styles_jd-header-title__rZwM1", "h1[class*='jd-header-title']"],
      company: ["a[class*='comp-name']", "[class*='jd-header-comp-name'] a", "[class*='comp-name']"],
      location: ["[class*='location'] a", "[class*='location']"],
      description: ["[class*='JDC__dang-inner-html']", "[class*='job-desc']", "section[class*='job-desc']"],
    },
    indeed: {
      title: ["h1.jobsearch-JobInfoHeader-title", "[data-testid='jobsearch-JobInfoHeader-title']"],
      company: ["[data-company-name='true']", "[data-testid='inlineHeader-companyName']", "[data-testid='company-name']"],
      location: ["[data-testid='inlineHeader-companyLocation']", "[data-testid='job-location']"],
      description: ["#jobDescriptionText", ".jobsearch-JobComponent-description"],
    },
    glassdoor: {
      title: ["[data-test='job-title']"],
      company: ["[data-test='employer-name']"],
      location: ["[data-test='location']"],
      description: ["[class*='JobDetails_jobDescription']", "[data-test='jobDescriptionContent']"],
    },
  };

  function siteOf(host) {
    for (const s of ["linkedin", "naukri", "indeed", "glassdoor", "foundit", "instahyre", "wellfound"]) {
      if (host.includes(s)) return s;
    }
    return "manual";
  }

  const text = (el) => (el ? (el.innerText || el.textContent || "").trim() : "");
  function first(selectors) {
    for (const s of selectors || []) {
      try { const t = text(document.querySelector(s)); if (t) return t; } catch (e) {}
    }
    return "";
  }

  function fromJsonLd() {
    for (const tag of document.querySelectorAll('script[type="application/ld+json"]')) {
      try {
        const d = JSON.parse(tag.textContent);
        for (const item of Array.isArray(d) ? d : [d]) {
          if (item && item["@type"] === "JobPosting") {
            const tmp = document.createElement("div");
            tmp.innerHTML = item.description || "";
            const loc = Array.isArray(item.jobLocation) ? item.jobLocation[0] : item.jobLocation;
            return {
              title: item.title || "",
              company: (item.hiringOrganization && item.hiringOrganization.name) || "",
              location: (loc && loc.address && loc.address.addressLocality) || "",
              description: (tmp.innerText || tmp.textContent || "").trim(),
            };
          }
        }
      } catch (e) {}
    }
    return {};
  }

  function extract() {
    const site = siteOf(location.hostname);
    const rules = SITE_RULES[site] || {};
    const ld = fromJsonLd();
    const sel = (window.getSelection() || "").toString().trim();
    let description = first(rules.description) || ld.description || "";
    if (description.length < 150 && sel.length > 150) description = sel; // user highlighted the description
    if (description.length < 40) {
      const main = document.querySelector("main") || document.body;
      description = text(main).slice(0, 8000);
    }
    return {
      site,
      url: location.href,
      title: first(rules.title) || ld.title || first(["h1"]) || document.title,
      company: first(rules.company) || ld.company || "",
      location: first(rules.location) || ld.location || "",
      description: description.slice(0, 12000),
    };
  }

  // Exposed so the extractor can be tested outside Chrome.
  window.__jpExtract = extract;
  if (typeof chrome === "undefined" || !chrome.runtime || !chrome.runtime.sendMessage) return;
  if (window.top !== window) return;

  // ---- floating widget ----
  const box = document.createElement("div");
  box.id = "jp-widget";
  box.innerHTML = '<div id="jp-msg" hidden></div><div id="jp-row">' +
    '<button id="jp-save">Save to Job Portal</button><button id="jp-applied" title="Save and mark as applied">Mark applied</button>' +
    '<button id="jp-x" title="Hide">×</button></div>';
  document.documentElement.appendChild(box);
  const msg = box.querySelector("#jp-msg");
  const say = (html, kind) => { msg.hidden = false; msg.className = kind || ""; msg.innerHTML = html; };

  function send(applied) {
    const payload = Object.assign(extract(), { applied: !!applied });
    if (!payload.title) { say("Couldn't read a job title on this page.", "err"); return; }
    say("Saving…");
    chrome.runtime.sendMessage({ type: "capture", payload }, (res) => {
      if (chrome.runtime.lastError || !res) { say("Extension error. Reload the page.", "err"); return; }
      if (!res.ok) { say(res.error, "err"); return; }
      const d = res.data;
      const warn = d.has_description ? "" : " (no description found: select the job text and save again)";
      say((d.duplicate ? "Already on your board (same job found on another site). " : "") + (applied ? "Marked applied. " : (d.created ? "Saved. " : "Updated. ")) + "Match " + Math.round(d.score) + "%." + warn +
        ' <a target="_blank" href="' + res.dashboard + "/applications/" + d.application_id + '">Open</a>', "ok");
    });
  }
  box.querySelector("#jp-save").onclick = () => send(false);
  box.querySelector("#jp-applied").onclick = () => send(true);
  box.querySelector("#jp-x").onclick = () => box.remove();

  // After you click an Apply button, ask whether you actually applied.
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button, a");
    if (!b || box.contains(b)) return;
    if (/^(easy apply|apply( now| on company site)?|submit application|submit)$/i.test(text(b))) {
      setTimeout(() => say('Did you apply? <a href="#" id="jp-yes">Yes, mark applied</a>'), 2500);
      setTimeout(() => { const y = document.getElementById("jp-yes"); if (y) y.onclick = (ev) => { ev.preventDefault(); send(true); }; }, 2600);
    }
  }, true);
})();
