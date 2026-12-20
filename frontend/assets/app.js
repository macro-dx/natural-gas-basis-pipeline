(function () {
  "use strict";

  const NOTES = {
    scope:
      "Constructs 12-month physical basis forward curves across 6 US natural gas hubs anchored to Henry Hub. Values firm pipeline transportation capacity as a strip of location-spread call options net of FERC demand charges and compressor fuel loss, alongside seasonal storage arbitrage.",
    desk:
      "Built for physical gas trading, midstream origination, LNG feedgas, and wholesale credit desks evaluating firm transportation leases, basis hedging programs, and seasonal storage economics.",
    limits:
      "Forward basis strips reflect expected seasonal shapes rather than single-day extreme freeze prints (such as Winter Storm Uri or Elliott). Pipeline capacity valuations assume standard FERC max recourse tariffs rather than negotiated bilateral discounts.",
  };

  let universe = null;
  let activeHubId = "WAHA";
  let activeRegime = "baseline";

  const overrides = {
    hhShock: 0.0,
    tariffOverride: null,
    volMult: 1.0,
    fuelOverride: null,
  };

  function computeAdjustedRegime(hub, regimeKey) {
    const base = hub.regimes[regimeKey];
    const hhShock = overrides.hhShock;
    const tariff = overrides.tariffOverride !== null ? overrides.tariffOverride : base.ft_demand_tariff;
    const fuelPct = overrides.fuelOverride !== null ? overrides.fuelOverride : base.fuel_loss_pct;
    const volMult = overrides.volMult;

    const monthly = base.monthly.map((pt) => {
      const hh = Math.max(0.8, pt.henry_hub + hhShock);
      const hubPx = Math.max(0.15, pt.hub_price + hhShock);
      const sinkPx = Math.max(0.25, pt.sink_price + hhShock);
      const spread = sinkPx - hubPx;
      const fuelCost = hubPx * (fuelPct / 100);
      const hurdle = tariff + fuelCost + (hub.variable_commodity || 0.03);
      const intrinsic = Math.max(0, spread - fuelCost - (hub.variable_commodity || 0.03));
      const extrinsic = pt.extrinsic * volMult;
      const optVal = intrinsic + extrinsic;
      return {
        month: pt.month,
        hh,
        basis: pt.basis,
        hubPx,
        sinkPx,
        spread,
        fuelCost,
        hurdle,
        intrinsic,
        extrinsic,
        optVal,
        isItm: spread > hurdle,
      };
    });

    const avgHubPx = monthly.reduce((a, b) => a + b.hubPx, 0) / 12;
    const avgBasis = monthly.reduce((a, b) => a + b.basis, 0) / 12;
    const avgSpread = monthly.reduce((a, b) => a + b.spread, 0) / 12;
    const avgFuel = monthly.reduce((a, b) => a + b.fuelCost, 0) / 12;
    const avgHurdle = monthly.reduce((a, b) => a + b.hurdle, 0) / 12;
    const avgIntrinsic = monthly.reduce((a, b) => a + b.intrinsic, 0) / 12;
    const avgExtrinsic = monthly.reduce((a, b) => a + b.extrinsic, 0) / 12;
    const ftFairVal = avgIntrinsic + avgExtrinsic;
    const netFt = ftFairVal - tariff;
    const annualPnlM = (netFt * 10000 * 365) / 1e6;
    const itmMonths = monthly.filter((x) => x.isItm).length;
    const storSpread = monthly[0].hubPx - monthly[3].hubPx;
    const storNet = storSpread - 0.35;

    return {
      tariff,
      fuelPct,
      avgHubPx,
      avgBasis,
      avgSpread,
      avgFuel,
      avgHurdle,
      avgIntrinsic,
      avgExtrinsic,
      ftFairVal,
      netFt,
      annualPnlM,
      itmMonths,
      storSpread,
      storNet,
      monthly,
    };
  }

  function syncSlidersToHub(hub) {
    const slTariff = document.getElementById("sl-tariff");
    const slFuel = document.getElementById("sl-fuel");
    if (overrides.tariffOverride === null) {
      slTariff.value = String(hub.ft_demand_tariff);
      document.getElementById("val-tariff").textContent = `$${hub.ft_demand_tariff.toFixed(2)} (default)`;
    }
    if (overrides.fuelOverride === null) {
      slFuel.value = String(hub.fuel_loss_pct);
      document.getElementById("val-fuel").textContent = `${hub.fuel_loss_pct.toFixed(1)}% (default)`;
    }
  }

  function renderHubStrip() {
    const strip = document.getElementById("hub-strip");
    strip.innerHTML = "";
    universe.hubs.forEach((h) => {
      const m = computeAdjustedRegime(h, activeRegime);
      const isAct = h.id === activeHubId;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "hub-tile" + (isAct ? " active" : "");
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(isAct));
      btn.innerHTML = `
        <div class="hub-tile-top mono">
          <span>${h.code}</span>
          <span>${m.avgBasis >= 0 ? "+" : "-"}$${Math.abs(m.avgBasis).toFixed(2)}</span>
        </div>
        <div class="hub-tile-name">${h.short}</div>
      `;
      btn.addEventListener("click", () => {
        activeHubId = h.id;
        overrides.tariffOverride = null;
        overrides.fuelOverride = null;
        renderAll();
      });
      strip.appendChild(btn);
    });
  }

  function renderBasisChart(hub, m) {
    const W = 680;
    const H = 285;
    const pad = { top: 20, right: 18, bottom: 30, left: 48 };
    const plotW = W - pad.left - pad.right;
    const plotH = H - pad.top - pad.bottom;

    const allVals = [...m.monthly.map((x) => x.hh), ...m.monthly.map((x) => x.hubPx), 0];
    const minV = Math.min(...allVals) - 0.4;
    const maxV = Math.max(...allVals) * 1.08;
    const xS = (i) => pad.left + (i / 11) * plotW;
    const yS = (v) => pad.top + plotH - ((v - minV) / Math.max(maxV - minV, 1)) * plotH;

    const bars = m.monthly
      .map((pt, i) => {
        const bw = 20;
        const x = xS(i) - bw / 2;
        const y0 = yS(0);
        const y1 = yS(pt.basis);
        const top = Math.min(y0, y1);
        const ht = Math.max(2, Math.abs(y1 - y0));
        return `<rect x="${x.toFixed(1)}" y="${top.toFixed(1)}" width="${bw}" height="${ht.toFixed(1)}" fill="${pt.basis >= 0 ? "#D9D4CD" : "#E7D5D5"}" />`;
      })
      .join("");

    const pathHub = m.monthly
      .map((pt, i) => `${i === 0 ? "M" : "L"}${xS(i).toFixed(1)},${yS(pt.hubPx).toFixed(1)}`)
      .join(" ");
    const pathHh = m.monthly
      .map((pt, i) => `${i === 0 ? "M" : "L"}${xS(i).toFixed(1)},${yS(pt.hh).toFixed(1)}`)
      .join(" ");
    const labels = m.monthly
      .map(
        (pt, i) =>
          `<text x="${xS(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10.5" fill="#52605A">${pt.month}</text>`
      )
      .join("");

    document.getElementById("basis-chart").innerHTML = `
      <svg id="b-svg" viewBox="0 0 ${W} ${H}">
        <line x1="${pad.left}" y1="${pad.top}" x2="${W - pad.right}" y2="${pad.top}" stroke="#E3DFDA" />
        <line x1="${pad.left}" y1="${yS(0).toFixed(1)}" x2="${W - pad.right}" y2="${yS(0).toFixed(1)}" stroke="#D4CFC9" />
        <line x1="${pad.left}" y1="${pad.top + plotH}" x2="${W - pad.right}" y2="${pad.top + plotH}" stroke="#D4CFC9" />
        ${bars}
        <path d="${pathHh}" fill="none" stroke="#B45309" stroke-width="1.6" stroke-dasharray="5 4" />
        <path d="${pathHub}" fill="none" stroke="#142921" stroke-width="2.4" />
        <circle id="b-dot" cx="${xS(0).toFixed(1)}" cy="${yS(m.monthly[0].hubPx).toFixed(1)}" r="5" fill="#142921" stroke="#FAF9F6" stroke-width="2" />
        <text x="${pad.left - 8}" y="${pad.top + 4}" text-anchor="end" font-size="11" fill="#52605A">$${maxV.toFixed(1)}</text>
        <text x="${pad.left - 8}" y="${yS(0).toFixed(1)}" text-anchor="end" font-size="11" fill="#52605A">$0</text>
        ${labels}
      </svg>
    `;

    const svg = document.getElementById("b-svg");
    const setMo = (idx) => {
      const pt = m.monthly[idx];
      document.getElementById("b-dot").setAttribute("cx", xS(idx).toFixed(1));
      document.getElementById("b-dot").setAttribute("cy", yS(pt.hubPx).toFixed(1));
      document.getElementById("basis-readout").textContent =
        `${pt.month} Forward | ${hub.short} $${pt.hubPx.toFixed(2)} | Henry Hub $${pt.hh.toFixed(2)} | Basis ${pt.basis >= 0 ? "+" : "-"}$${Math.abs(pt.basis).toFixed(2)}/MMBtu`;
    };
    setMo(0);
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const rel = ((e.clientX - r.left) / r.width) * W;
      const idx = Math.max(0, Math.min(11, Math.round(((rel - pad.left) / plotW) * 11)));
      setMo(idx);
    });
  }

  function renderFtChart(m) {
    const W = 580;
    const H = 220;
    const pad = { top: 18, right: 16, bottom: 28, left: 46 };
    const plotW = W - pad.left - pad.right;
    const plotH = H - pad.top - pad.bottom;

    const maxV = Math.max(...m.monthly.map((x) => x.spread), m.avgHurdle) * 1.15;
    const xS = (i) => pad.left + (i / 11) * plotW;
    const yS = (v) => pad.top + plotH - (Math.max(0, v) / Math.max(maxV, 0.5)) * plotH;

    const bars = m.monthly
      .map((pt, i) => {
        const bw = 22;
        const x = xS(i) - bw / 2;
        const y = yS(pt.spread);
        const ht = pad.top + plotH - y;
        const fill = pt.spread >= pt.hurdle ? "#142921" : "#D9D4CD";
        return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw}" height="${ht.toFixed(1)}" fill="${fill}" />`;
      })
      .join("");

    const yHurdle = yS(m.avgHurdle).toFixed(1);
    const labels = m.monthly
      .map(
        (pt, i) =>
          `<text x="${xS(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10.5" fill="#52605A">${pt.month}</text>`
      )
      .join("");

    document.getElementById("ft-chart").innerHTML = `
      <svg id="ft-svg" viewBox="0 0 ${W} ${H}">
        <line x1="${pad.left}" y1="${pad.top}" x2="${W - pad.right}" y2="${pad.top}" stroke="#E3DFDA" />
        <line x1="${pad.left}" y1="${pad.top + plotH}" x2="${W - pad.right}" y2="${pad.top + plotH}" stroke="#D4CFC9" />
        ${bars}
        <line x1="${pad.left}" y1="${yHurdle}" x2="${W - pad.right}" y2="${yHurdle}" stroke="#B45309" stroke-width="1.8" stroke-dasharray="5 3" />
        <text x="${pad.left - 6}" y="${pad.top + 4}" text-anchor="end" font-size="11" fill="#52605A">$${maxV.toFixed(1)}</text>
        <text x="${pad.left - 6}" y="${pad.top + plotH}" text-anchor="end" font-size="11" fill="#52605A">$0</text>
        ${labels}
      </svg>
    `;

    const svg = document.getElementById("ft-svg");
    const setMo = (idx) => {
      const pt = m.monthly[idx];
      const net = pt.spread - pt.hurdle;
      document.getElementById("ft-readout").textContent =
        `${pt.month} Corridor | Spread $${pt.spread.toFixed(2)} | FT Hurdle $${pt.hurdle.toFixed(2)} | Net ${net >= 0 ? "+" : "-"}$${Math.abs(net).toFixed(2)}/MMBtu`;
    };
    setMo(0);
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const rel = ((e.clientX - r.left) / r.width) * W;
      const idx = Math.max(0, Math.min(11, Math.round(((rel - pad.left) / plotW) * 11)));
      setMo(idx);
    });
  }

  function renderFtBars(m) {
    const items = [
      { label: "Intrinsic Transport Value", val: m.avgIntrinsic, color: "#142921" },
      { label: "Spread-Option Extrinsic Value", val: m.avgExtrinsic, color: "#B45309" },
      { label: "FERC FT Demand Tariff", val: m.tariff, color: "#78716C" },
    ];
    const maxVal = Math.max(...items.map((x) => x.val), 0.5);
    document.getElementById("ft-bars").innerHTML = items
      .map(
        (it) => `
        <div>
          <div class="bar-row-top">
            <span class="strong">${it.label}</span>
            <span class="mono strong">$${it.val.toFixed(2)}/MMBtu</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${Math.max(4, (it.val / maxVal) * 100).toFixed(1)}%;background:${it.color};"></div>
          </div>
        </div>
      `
      )
      .join("");
  }

  function renderTables() {
    const compBody = document.getElementById("compare-tbody");
    compBody.innerHTML = "";
    universe.hubs.forEach((h) => {
      const m = computeAdjustedRegime(h, activeRegime);
      const tr = document.createElement("tr");
      tr.className = "clickable" + (h.id === activeHubId ? " active-row" : "");
      tr.innerHTML = `
        <td>${h.name}</td>
        <td>${h.region}</td>
        <td class="num mono">$${m.avgHubPx.toFixed(2)}</td>
        <td class="num mono ${m.avgBasis >= 0 ? "green" : "red"}">${m.avgBasis >= 0 ? "+" : "-"}$${Math.abs(m.avgBasis).toFixed(2)}</td>
        <td class="num mono">+$${m.avgSpread.toFixed(2)}</td>
        <td class="num mono">$${m.tariff.toFixed(2)}</td>
        <td class="num mono green">$${m.ftFairVal.toFixed(2)}</td>
        <td class="num mono ${m.netFt >= 0 ? "copper" : "red"}">${m.netFt >= 0 ? "+" : "-"}$${Math.abs(m.netFt).toFixed(2)}</td>
        <td class="num mono">${m.annualPnlM >= 0 ? "+" : "-"}$${Math.abs(m.annualPnlM).toFixed(2)}M</td>
        <td class="num mono">${m.storSpread >= 0 ? "+" : "-"}$${Math.abs(m.storSpread).toFixed(2)}</td>
      `;
      tr.addEventListener("click", () => {
        activeHubId = h.id;
        overrides.tariffOverride = null;
        overrides.fuelOverride = null;
        renderAll();
      });
      compBody.appendChild(tr);
    });

    const corrBody = document.getElementById("corridors-tbody");
    corrBody.innerHTML = "";
    universe.hubs.forEach((h) => {
      const m = computeAdjustedRegime(h, activeRegime);
      const tr = document.createElement("tr");
      tr.className = h.id === activeHubId ? "active-row" : "";
      tr.innerHTML = `
        <td>${h.corridor.replace("->", "&rarr;")}</td>
        <td>${h.pipeline_name}</td>
        <td class="num mono">$${h.ft_demand_tariff.toFixed(2)}</td>
        <td class="num mono">${h.fuel_loss_pct.toFixed(1)}%</td>
        <td class="num mono">${m.itmMonths}/12</td>
        <td class="num mono">${h.storage_fill_pct}%</td>
        <td class="num mono ${h.storage_diff_bcf >= 0 ? "green" : "red"}">${h.storage_diff_bcf >= 0 ? "+" : ""}${h.storage_diff_bcf} Bcf</td>
        <td class="num mono copper">${h.pipe_util_pct}%</td>
      `;
      corrBody.appendChild(tr);
    });
  }

  function renderAll() {
    if (!universe) return;
    const hub = universe.hubs.find((h) => h.id === activeHubId) || universe.hubs[0];
    syncSlidersToHub(hub);
    const m = computeAdjustedRegime(hub, activeRegime);

    document.getElementById("spec-fuel").textContent =
      `Henry Hub $${Number(universe.henry_hub_usd).toFixed(2)} (${universe.henry_hub_date})`;
    document.getElementById("footer-source").textContent =
      `Source: ${universe.data_source} | Anchor Date: ${universe.henry_hub_date}`;

    document.getElementById("hub-title").innerHTML =
      `${hub.name} <span class="mono copper hub-code">${hub.code}</span>`;
    document.getElementById("hub-sub").innerHTML =
      `${hub.region} &nbsp;&middot;&nbsp; Corridor: ${hub.corridor.replace("->", "&rarr;")} &nbsp;&middot;&nbsp; FT Tariff <span class="mono strong">$${m.tariff.toFixed(2)}/MMBtu</span> &nbsp;&middot;&nbsp; Fuel ${m.fuelPct.toFixed(1)}%`;

    const bEl = document.getElementById("d-basis");
    bEl.textContent = `${m.avgBasis >= 0 ? "+" : "-"}$${Math.abs(m.avgBasis).toFixed(2)}`;
    bEl.className = `mono ledger-val-lg ${m.avgBasis >= 0 ? "green" : "red"}`;
    document.getElementById("d-hub-px").textContent = `Avg delivered $${m.avgHubPx.toFixed(2)}/MMBtu`;
    document.getElementById("d-win-sum").textContent =
      `Jan/Apr ${m.storSpread >= 0 ? "+" : "-"}$${Math.abs(m.storSpread).toFixed(2)}`;

    document.getElementById("d-spread").textContent = `+$${m.avgSpread.toFixed(2)}`;
    document.getElementById("d-tariff").textContent =
      `Tariff $${m.tariff.toFixed(2)} + fuel $${m.avgFuel.toFixed(2)}`;
    document.getElementById("d-util").textContent = `${m.itmMonths}/12 mos ITM`;

    document.getElementById("d-ftval").textContent = `$${m.ftFairVal.toFixed(2)}`;
    document.getElementById("d-extrinsic").textContent =
      `Intr $${m.avgIntrinsic.toFixed(2)} + Opt $${m.avgExtrinsic.toFixed(2)}`;

    const netEl = document.getElementById("d-netft");
    netEl.textContent = `${m.netFt >= 0 ? "+" : "-"}$${Math.abs(m.netFt).toFixed(2)}`;
    netEl.className = `mono ledger-val ${m.netFt >= 0 ? "copper" : "red"}`;
    document.getElementById("d-pnl").textContent =
      `${m.annualPnlM >= 0 ? "+" : "-"}$${Math.abs(m.annualPnlM).toFixed(2)}M/yr`;

    document.getElementById("d-stor").textContent =
      `${m.storSpread >= 0 ? "+" : "-"}$${Math.abs(m.storSpread).toFixed(2)}`;
    document.getElementById("d-stor-net").textContent =
      `Net ${m.storNet >= 0 ? "+" : "-"}$${Math.abs(m.storNet).toFixed(2)} after carry`;

    document.getElementById("s-fill").textContent = `${hub.storage_fill_pct}%`;
    const sDiff = document.getElementById("s-diff");
    sDiff.textContent = `${hub.storage_diff_bcf >= 0 ? "+" : ""}${hub.storage_diff_bcf} Bcf`;
    sDiff.className = `mono storage-v ${hub.storage_diff_bcf >= 0 ? "green" : "red"}`;
    document.getElementById("s-util").textContent = `${hub.pipe_util_pct}%`;
    document.getElementById("desk-thesis").innerHTML =
      `<strong class="strong">Desk thesis:</strong> ${hub.desk_thesis}`;

    renderHubStrip();
    renderBasisChart(hub, m);
    renderFtChart(m);
    renderFtBars(m);
    renderTables();
  }

  function wireControls() {
    document.querySelectorAll(".note-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".note-tab").forEach((t) => {
          t.classList.remove("active");
          t.setAttribute("aria-selected", "false");
        });
        tab.classList.add("active");
        tab.setAttribute("aria-selected", "true");
        document.getElementById("note-body").textContent = NOTES[tab.dataset.note];
      });
    });

    document.querySelectorAll(".regime-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeRegime = btn.dataset.regime;
        document.querySelectorAll(".regime-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        renderAll();
      });
    });

    document.querySelectorAll(".wb-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".wb-tab").forEach((t) => {
          t.classList.remove("active");
          t.setAttribute("aria-selected", "false");
        });
        document.querySelectorAll(".wb-panel").forEach((p) => p.classList.remove("active"));
        tab.classList.add("active");
        tab.setAttribute("aria-selected", "true");
        document.getElementById(`wb-${tab.dataset.wb}`).classList.add("active");
      });
    });

    const slHh = document.getElementById("sl-hh");
    const slTariff = document.getElementById("sl-tariff");
    const slVol = document.getElementById("sl-vol");
    const slFuel = document.getElementById("sl-fuel");

    slHh.addEventListener("input", () => {
      overrides.hhShock = parseFloat(slHh.value);
      document.getElementById("val-hh").textContent =
        `${overrides.hhShock >= 0 ? "+" : "-"}$${Math.abs(overrides.hhShock).toFixed(2)}/MMBtu`;
      renderAll();
    });

    slTariff.addEventListener("input", () => {
      overrides.tariffOverride = parseFloat(slTariff.value);
      document.getElementById("val-tariff").textContent = `$${overrides.tariffOverride.toFixed(2)}/MMBtu`;
      renderAll();
    });

    slVol.addEventListener("input", () => {
      overrides.volMult = parseFloat(slVol.value);
      document.getElementById("val-vol").textContent = `${overrides.volMult.toFixed(2)}x`;
      renderAll();
    });

    slFuel.addEventListener("input", () => {
      overrides.fuelOverride = parseFloat(slFuel.value);
      document.getElementById("val-fuel").textContent = `${overrides.fuelOverride.toFixed(1)}%`;
      renderAll();
    });

    document.getElementById("reset-stress").addEventListener("click", () => {
      overrides.hhShock = 0.0;
      overrides.tariffOverride = null;
      overrides.volMult = 1.0;
      overrides.fuelOverride = null;
      slHh.value = "0";
      slVol.value = "1.00";
      document.getElementById("val-hh").textContent = "+$0.00/MMBtu";
      document.getElementById("val-vol").textContent = "1.00x";
      renderAll();
    });

    document.getElementById("brief-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const code = document.getElementById("brief-code").value.trim();
      const msg = document.getElementById("brief-status-msg");
      const out = document.getElementById("brief-output");
      if (!code) return;

      msg.textContent = "Generating market brief...";
      out.classList.add("hidden");
      try {
        const res = await fetch("/api/brief", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            hub_id: activeHubId,
            regime: activeRegime,
            access_code: code,
            hh_shock_usd: overrides.hhShock,
          }),
        });
        const data = await res.json();
        if (!res.ok) {
          msg.textContent = data.detail || "Unable to generate brief.";
          return;
        }
        out.textContent = data.brief;
        out.classList.remove("hidden");
        const rem = data.quota ? data.quota.user_remaining : 0;
        msg.textContent = `Brief generated (${rem} remaining for this visitor).`;
      } catch (_err) {
        msg.textContent =
          "Live brief generation requires the local API service. Static snapshot mode displays all quantitative curves and tables.";
      }
    });
  }

  async function init() {
    wireControls();
    try {
      const resp = await fetch("data/universe.json");
      if (!resp.ok) throw new Error("Static snapshot missing");
      universe = await resp.json();
    } catch (_e) {
      const resp = await fetch("/api/universe");
      universe = await resp.json();
    }
    renderAll();
  }

  init();
})();
