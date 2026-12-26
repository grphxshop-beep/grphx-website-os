#!/usr/bin/env python3
"""
GRPHX Inventory & Size-Curve Reorder Command Center (Frontend + Live API Server)
- Serves interactive brutalist monochrome dashboard at http://127.0.0.1:8790
- POST /api/sync pulls live real-time stock & sales velocity from Shopify
- Also writes standalone double-clickable HTML snapshot to scratch/inventory_reports/GRPHX_INVENTORY_DASHBOARD.html
"""

import argparse
import http.server
import json
import os
import subprocess
import sys

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
DATA_DIR = os.path.join(ROOT, "scratch", "inventory_reports")
LATEST_JSON = os.path.join(DATA_DIR, "inventory_latest.json")
STATIC_HTML = os.path.join(DATA_DIR, "GRPHX_INVENTORY_DASHBOARD.html")
AGENT_SCRIPT = os.path.join(ROOT, ".agents", "skills", "grphx-inventory-agent", "scripts", "inventory_agent.py")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GRPHX — Inventory &amp; Reorder Command</title>
<style>
  :root {
    --bg: #0a0a0a;
    --panel: #121212;
    --panel-2: #181818;
    --border: #262626;
    --border-strong: #3a3a3a;
    --ink: #f5f5f3;
    --muted: #8e8e8a;
    --red: #ff453a;
    --red-bg: rgba(255, 69, 58, 0.14);
    --amber: #ffd60a;
    --amber-bg: rgba(255, 214, 10, 0.13);
    --green: #32d74b;
    --green-bg: rgba(50, 215, 75, 0.12);
    --purple: #bf5af2;
    --purple-bg: rgba(191, 90, 242, 0.13);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Inter, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .wrap { max-width: 1380px; margin: 0 auto; padding: 24px 20px 64px; }
  .topbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--border);
  }
  .brand h1 {
    margin: 0;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: 0.18em;
    text-transform: uppercase;
  }
  .brand p {
    margin: 5px 0 0;
    font-size: 11px;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .btn {
    height: 38px;
    padding: 0 14px;
    border: 1px solid var(--border-strong);
    background: var(--panel);
    color: var(--ink);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    cursor: pointer;
    transition: all .15s;
  }
  .btn:hover { border-color: var(--ink); background: #1e1e1e; }
  .btn.primary { background: var(--ink); color: #0a0a0a; border-color: var(--ink); }
  .btn.primary:hover { opacity: .88; }
  .btn:disabled { opacity: .45; cursor: wait; }

  /* KPI Grid */
  .kpis {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 12px;
    margin: 20px 0;
  }
  @media (max-width: 980px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
  .kpi {
    background: var(--panel);
    border: 1px solid var(--border);
    padding: 16px;
  }
  .kpi.alert { border-color: rgba(255, 69, 58, .55); }
  .kpi.warn { border-color: rgba(255, 214, 10, .45); }
  .kpi-label {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 8px;
  }
  .kpi-val {
    font-size: 30px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .kpi-sub { font-size: 11px; color: var(--muted); margin-top: 6px; }
  .c-red { color: var(--red); }
  .c-amber { color: var(--amber); }
  .c-green { color: var(--green); }

  /* Controls Bar */
  .controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 16px;
    background: var(--panel);
    border: 1px solid var(--border);
    margin-bottom: 20px;
  }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; }
  .tab {
    padding: 7px 12px;
    border: 1px solid var(--border-strong);
    background: transparent;
    color: var(--muted);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    cursor: pointer;
  }
  .tab.active { background: var(--ink); color: #0a0a0a; border-color: var(--ink); }
  .ctrl-right { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
  .ctrl-group { display: inline-flex; align-items: center; gap: 6px; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .07em; }
  .ctrl-group select, .search-input {
    height: 32px;
    background: var(--bg);
    border: 1px solid var(--border-strong);
    color: var(--ink);
    padding: 0 10px;
    font-size: 12px;
    outline: none;
  }
  .search-input { width: 210px; }
  .search-input:focus, .ctrl-group select:focus { border-color: var(--ink); }

  /* Urgent Alert Banner */
  .section-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin: 26px 0 10px;
  }
  .section-head h2 {
    margin: 0;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.14em;
    text-transform: uppercase;
  }
  .section-head span { font-size: 11px; color: var(--muted); }

  /* Tables */
  .table-wrap {
    overflow-x: auto;
    border: 1px solid var(--border);
    background: var(--panel);
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th {
    text-align: left;
    padding: 11px 14px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    background: var(--panel-2);
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }
  td {
    padding: 12px 14px;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }
  tr:last-child td { border-bottom: 0; }
  tr:hover td { background: rgba(255,255,255,0.02); }
  .prod-name { font-weight: 700; letter-spacing: 0.03em; }
  .prod-meta { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-variant-numeric: tabular-nums; }

  /* Size Chips */
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 8px;
    border: 1px solid var(--border-strong);
    background: var(--bg);
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 700;
  }
  .chip .sz { color: var(--muted); font-weight: 600; }
  .chip.zero { border-color: var(--red); background: var(--red-bg); color: var(--red); }
  .chip.zero .sz { color: var(--red); }
  .chip.low { border-color: var(--amber); background: var(--amber-bg); color: var(--amber); }
  .chip.low .sz { color: var(--amber); }
  .chip.watch { border-color: #666; color: #ddd; }
  .chip.order { border-color: var(--ink); background: var(--ink); color: #0a0a0a; }
  .chip.order .sz { color: #444; }

  .badge {
    display: inline-block;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    border: 1px solid;
    white-space: nowrap;
  }
  .badge.red { color: var(--red); border-color: var(--red); background: var(--red-bg); }
  .badge.amber { color: var(--amber); border-color: var(--amber); background: var(--amber-bg); }
  .badge.green { color: var(--green); border-color: var(--green); background: var(--green-bg); }
  .badge.purple { color: var(--purple); border-color: var(--purple); background: var(--purple-bg); }

  .toast {
    position: fixed;
    bottom: 20px;
    right: 20px;
    background: var(--ink);
    color: #0a0a0a;
    padding: 11px 16px;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    display: none;
    z-index: 999;
  }
  .toast.show { display: block; }
  .empty { padding: 28px; text-align: center; color: var(--muted); font-size: 13px; }
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div class="brand">
      <h1>GRPHX / INVENTORY COMMAND</h1>
      <p id="metaLine">SYNCING...</p>
    </div>
    <div class="actions">
      <button class="btn" id="copyPoBtn" type="button">Copy Factory PO</button>
      <button class="btn" id="csvBtn" type="button">Export PO CSV</button>
      <button class="btn primary" id="syncBtn" type="button">Sync Live Shopify &#8635;</button>
    </div>
  </header>

  <section class="kpis" id="kpiGrid"></section>

  <section class="controls">
    <div class="tabs" id="filterTabs">
      <button class="tab active" data-tab="all">All Catalog</button>
      <button class="tab" data-tab="low">Low Stock Alert</button>
      <button class="tab" data-tab="ready">Ready-to-Ship</button>
      <button class="tab" data-tab="preorder">1st Jan Pre-Order</button>
    </div>
    <div class="ctrl-right">
      <label class="ctrl-group">Alert &lt;
        <select id="threshSel">
          <option value="2" selected>2 units</option>
          <option value="3">3 units</option>
          <option value="5">5 units</option>
        </select>
      </label>
      <label class="ctrl-group">Batch Target
        <select id="batchSel">
          <option value="15">15 pcs</option>
          <option value="20" selected>20 pcs</option>
          <option value="30">30 pcs</option>
          <option value="50">50 pcs</option>
        </select>
      </label>
      <input class="search-input" id="searchInput" type="search" placeholder="Filter product / color...">
    </div>
  </section>

  <div id="urgentWrap">
    <div class="section-head">
      <h2>01 / IMMEDIATE REORDER ALERTS (READY-TO-SHIP)</h2>
      <span id="urgentSub"></span>
    </div>
    <div class="table-wrap" id="urgentTable"></div>
  </div>

  <div class="section-head">
    <h2>02 / LIVE STOCK MATRIX &amp; EXACT S / M / L / XL REORDER PLAN</h2>
    <span id="matrixSub">Streetwear Curve: S 15% · M 30% · L 35% · XL 20% (auto-blends with real sales)</span>
  </div>
  <div class="table-wrap" id="matrixTable"></div>
</div>

<div class="toast" id="toast"></div>

<script>
window.__GRPHX_INITIAL_DATA__ = __INITIAL_DATA_JSON__;

(function () {
  var SIZE_WEIGHTS = { XS: 0.08, S: 0.15, M: 0.30, L: 0.35, XL: 0.20, '2XL': 0.08, XXL: 0.08, '3XL': 0.04, 'ONE SIZE': 1, 'ONE SIZE (F)': 1, F: 1 };
  var SIZE_ORDER = ['XS', 'S', 'M', 'L', 'XL', '2XL', 'XXL', '3XL', 'ONE SIZE', 'ONE SIZE (F)', 'F'];

  var data = window.__GRPHX_INITIAL_DATA__ || null;
  var activeTab = 'all';
  var threshold = 2;
  var batchTarget = 20;
  var query = '';

  function showToast(msg) {
    var el = document.getElementById('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(window.__toastTimer);
    window.__toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2600);
  }

  function sortSizes(keys) {
    return keys.slice().sort(function (a, b) {
      var ia = SIZE_ORDER.indexOf(a.toUpperCase());
      var ib = SIZE_ORDER.indexOf(b.toUpperCase());
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });
  }

  function computeReorder(row, thresh, batch) {
    var sizes = sortSizes(Object.keys(row.sizes || {}));
    if (!sizes.length) return { map: {}, total: 0 };

    var baseSum = 0;
    var baseW = {};
    sizes.forEach(function (s) {
      var w = SIZE_WEIGHTS[s.toUpperCase()] || 0.20;
      baseW[s] = w;
      baseSum += w;
    });

    var sales90Map = (data.sales_90_sizes && data.sales_90_sizes[row.handle]) || {};
    var abMap = (data.abandoned_sizes && data.abandoned_sizes[row.handle]) || {};
    var histTotal = 0;
    var hist = {};
    sizes.forEach(function (s) {
      hist[s] = (sales90Map[s] || 0) + 0.5 * (abMap[s] || 0);
      histTotal += hist[s];
    });

    var share = {};
    var alpha = histTotal >= 8 ? Math.min(0.75, histTotal / 24) : (histTotal > 0 ? 0.25 : 0);
    sizes.forEach(function (s) {
      var bShare = baseW[s] / (baseSum || 1);
      var hShare = histTotal > 0 ? hist[s] / histTotal : bShare;
      share[s] = alpha * hShare + (1 - alpha) * bShare;
    });

    var anyLow = sizes.some(function (s) { return (row.sizes[s] || 0) < thresh; });
    var effBatch = sizes.length === 1 ? Math.max(5, Math.round(batch / 2)) : batch;
    var velTarget = Math.ceil(Math.max((row.sold_30 || 0) / 30, ((row.sold_90 || 0) / 90) * 0.9) * 45);
    var totalTarget = Math.max(velTarget, anyLow ? effBatch : 0);

    var map = {};
    var total = 0;
    sizes.forEach(function (s) {
      var cur = Math.max(0, row.sizes[s] || 0);
      var tS = Math.max(cur < thresh ? Math.max(2, thresh) : 0, Math.round(totalTarget * share[s]));
      var need = Math.max(0, tS - cur);
      map[s] = need;
      total += need;
    });
    return { map: map, total: total };
  }

  function render() {
    if (!data) return;
    document.getElementById('metaLine').textContent =
      'STORE: ' + (data.store || 'grphx-3.myshopify.com') + '  ·  LAST SYNCED: ' + (data.generated_at || '—');

    var readyRows = data.ready_rows || [];
    var preorderRows = data.preorder_rows || [];
    var allRows = readyRows.concat(preorderRows);

    // Recompute urgent ready-to-ship alerts dynamically against current threshold
    var urgentAlerts = [];
    var soldOutCount = 0;
    var lastPieceCount = 0;
    var readyUnits = 0;
    var readyReorderTotal = 0;

    readyRows.forEach(function (r) {
      readyUnits += r.total_stock || 0;
      var rec = computeReorder(r, threshold, batchTarget);
      readyReorderTotal += rec.total;
      sortSizes(Object.keys(r.sizes || {})).forEach(function (s) {
        var q = r.sizes[s] || 0;
        if (q < threshold) {
          if (q <= 0) soldOutCount++;
          else if (q === 1) lastPieceCount++;
          urgentAlerts.push({
            title: r.title,
            size: s,
            qty: q,
            price: r.avg_price || 0,
            orderQty: rec.map[s] || 0
          });
        }
      });
    });

    // KPI Cards
    document.getElementById('kpiGrid').innerHTML = [
      '<div class="kpi"><div class="kpi-label">Ready-to-Ship Stock</div><div class="kpi-val">' + readyUnits + '</div><div class="kpi-sub">' + readyRows.length + ' active colorways</div></div>',
      '<div class="kpi ' + (soldOutCount ? 'alert' : '') + '"><div class="kpi-label">Sold Out (0 Units)</div><div class="kpi-val ' + (soldOutCount ? 'c-red' : 'c-green') + '">' + soldOutCount + '</div><div class="kpi-sub">Ready-to-ship variants</div></div>',
      '<div class="kpi ' + (lastPieceCount ? 'warn' : '') + '"><div class="kpi-label">Low Stock (&lt; ' + threshold + ')</div><div class="kpi-val ' + (urgentAlerts.length ? 'c-amber' : 'c-green') + '">' + urgentAlerts.length + '</div><div class="kpi-sub">' + lastPieceCount + ' at last piece (1)</div></div>',
      '<div class="kpi"><div class="kpi-label">Recommended Restock</div><div class="kpi-val">' + readyReorderTotal + '</div><div class="kpi-sub">Units across low ready SKUs</div></div>',
      '<div class="kpi"><div class="kpi-label">1st Jan Pre-Orders</div><div class="kpi-val">' + preorderRows.length + '</div><div class="kpi-sub">Colorways staged for launch</div></div>'
    ].join('');

    // Urgent Alerts Table
    var urgentWrap = document.getElementById('urgentWrap');
    urgentWrap.style.display = (activeTab === 'preorder') ? 'none' : 'block';
    document.getElementById('urgentSub').textContent = urgentAlerts.length + ' variant(s) below ' + threshold + ' units';

    if (!urgentAlerts.length) {
      document.getElementById('urgentTable').innerHTML = '<div class="empty">All Ready-to-Ship variants have ' + threshold + '+ units in stock.</div>';
    } else {
      urgentAlerts.sort(function (a, b) { return a.qty - b.qty || a.title.localeCompare(b.title); });
      var uRows = urgentAlerts.map(function (a) {
        var badge = a.qty <= 0 ? '<span class="badge red">SOLD OUT (0)</span>' : '<span class="badge amber">LOW (' + a.qty + ' LEFT)</span>';
        return '<tr>' +
          '<td>' + badge + '</td>' +
          '<td class="prod-name">' + a.title + '</td>' +
          '<td class="mono"><strong>' + a.size + '</strong></td>' +
          '<td class="mono ' + (a.qty <= 0 ? 'c-red' : 'c-amber') + '"><strong>' + a.qty + '</strong></td>' +
          '<td class="mono">₹' + Math.round(a.price).toLocaleString('en-IN') + '</td>' +
          '<td class="mono"><strong>Order ' + a.orderQty + ' pcs</strong></td>' +
          '</tr>';
      }).join('');
      document.getElementById('urgentTable').innerHTML =
        '<table><thead><tr><th>Status</th><th>Product (Colorway)</th><th>Size</th><th>Stock Left</th><th>MRP</th><th>Suggested Order</th></tr></thead><tbody>' + uRows + '</tbody></table>';
    }

    // Filter rows for Matrix
    var filtered = allRows.filter(function (r) {
      if (activeTab === 'ready' && r.is_preorder) return false;
      if (activeTab === 'preorder' && !r.is_preorder) return false;
      if (activeTab === 'low') {
        if (r.is_preorder) return false;
        var hasLow = Object.keys(r.sizes || {}).some(function (s) { return (r.sizes[s] || 0) < threshold; });
        if (!hasLow) return false;
      }
      if (query && (r.title || '').toLowerCase().indexOf(query) === -1) return false;
      return true;
    });

    if (!filtered.length) {
      document.getElementById('matrixTable').innerHTML = '<div class="empty">No products match this filter.</div>';
      return;
    }

    var mRows = filtered.map(function (r) {
      var sizes = sortSizes(Object.keys(r.sizes || {}));
      var rec = computeReorder(r, threshold, batchTarget);
      var stockChips = sizes.map(function (s) {
        var q = r.sizes[s] || 0;
        var cls = r.is_preorder ? '' : (q <= 0 ? 'zero' : (q < threshold ? 'low' : (q === threshold ? 'watch' : '')));
        return '<span class="chip ' + cls + '"><span class="sz">' + s + '</span>' + q + '</span>';
      }).join('');

      var recSizes = sizes.filter(function (s) { return (rec.map[s] || 0) > 0; });
      var recChips = recSizes.length
        ? recSizes.map(function (s) { return '<span class="chip order"><span class="sz">' + s + '</span>+' + rec.map[s] + '</span>'; }).join('')
        : '<span style="color:var(--muted);font-size:12px;">Stocked</span>';

      var anyZero = !r.is_preorder && sizes.some(function (s) { return (r.sizes[s] || 0) <= 0; });
      var anyLow = !r.is_preorder && sizes.some(function (s) { return (r.sizes[s] || 0) < threshold; });
      var healthBadge = r.is_preorder
        ? '<span class="badge purple">1ST JAN PRE-ORDER</span>'
        : (anyZero ? '<span class="badge red">REORDER NOW</span>'
          : (anyLow ? '<span class="badge amber">LOW (&lt;' + threshold + ')</span>'
            : '<span class="badge green">HEALTHY</span>'));

      return '<tr>' +
        '<td><div class="prod-name">' + r.title + '</div><div class="prod-meta">₹' + Math.round(r.avg_price || 0).toLocaleString('en-IN') + ' · 90d Sold: ' + (r.sold_90 || 0) + '</div></td>' +
        '<td>' + healthBadge + '</td>' +
        '<td><div class="chips">' + stockChips + '</div></td>' +
        '<td class="mono"><strong>' + (r.total_stock || 0) + '</strong></td>' +
        '<td><div class="chips">' + recChips + '</div></td>' +
        '<td class="mono"><strong>' + (rec.total ? rec.total + ' pcs' : '—') + '</strong></td>' +
        '</tr>';
    }).join('');

    document.getElementById('matrixTable').innerHTML =
      '<table><thead><tr><th>Product (Colorway)</th><th>Status</th><th>Live Stock by Size</th><th>Total</th><th>Recommended Order (Per Size)</th><th>Order Total</th></tr></thead><tbody>' + mRows + '</tbody></table>';
  }

  function buildPoRows() {
    var source = activeTab === 'preorder' ? (data.preorder_rows || []) : (data.ready_rows || []);
    var out = [];
    source.forEach(function (r) {
      var rec = computeReorder(r, threshold, batchTarget);
      if (rec.total > 0) {
        out.push({ title: r.title, type: r.is_preorder ? 'Pre-Order' : 'Ready-to-Ship', rec: rec });
      }
    });
    return out;
  }

  document.getElementById('copyPoBtn').addEventListener('click', function () {
    var rows = buildPoRows();
    if (!rows.length) { showToast('No reorder items for this view'); return; }
    var lines = ['GRPHX REORDER PO (' + (data.generated_at || '') + ' · Batch ' + batchTarget + ')', ''];
    var grand = 0;
    rows.forEach(function (item) {
      var parts = sortSizes(Object.keys(item.rec.map)).filter(function (s) { return item.rec.map[s] > 0; })
        .map(function (s) { return s + ':' + item.rec.map[s]; }).join(' · ');
      lines.push('- ' + item.title + ' -> ' + parts + ' (Total: ' + item.rec.total + ' pcs)');
      grand += item.rec.total;
    });
    lines.push('', 'GRAND TOTAL: ' + grand + ' pcs');
    navigator.clipboard.writeText(lines.join('\n')).then(function () {
      showToast('Copied Factory PO (' + grand + ' pcs)');
    });
  });

  document.getElementById('csvBtn').addEventListener('click', function () {
    var rows = buildPoRows();
    if (!rows.length) { showToast('No reorder items to export'); return; }
    var cols = ['Product', 'Type', 'S', 'M', 'L', 'XL', '2XL', '3XL', 'ONE SIZE', 'Total_Order'];
    var csv = [cols.join(',')];
    rows.forEach(function (item) {
      var m = item.rec.map;
      var os = (m['ONE SIZE'] || 0) + (m['ONE SIZE (F)'] || 0);
      csv.push([
        '"' + item.title.replace(/"/g, '""') + '"',
        item.type,
        m.S || 0, m.M || 0, m.L || 0, m.XL || 0, m['2XL'] || 0, m['3XL'] || 0, os,
        item.rec.total
      ].join(','));
    });
    var blob = new Blob([csv.join('\n')], { type: 'text/csv' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'GRPHX_Reorder_PO.csv';
    a.click();
    showToast('Exported GRPHX_Reorder_PO.csv');
  });

  document.getElementById('syncBtn').addEventListener('click', function () {
    var btn = this;
    if (location.protocol === 'file:') {
      showToast('Open http://127.0.0.1:8790 for live 1-click Shopify sync');
      return;
    }
    btn.disabled = true;
    btn.textContent = 'SYNCING SHOPIFY...';
    fetch('/api/sync', { method: 'POST' })
      .then(function (r) { return r.json(); })
      .then(function (fresh) {
        if (fresh.error) { showToast('Sync error: ' + fresh.error); }
        else { data = fresh; render(); showToast('Synced live from Shopify'); }
      })
      .catch(function () { showToast('Sync failed — check local server'); })
      .finally(function () { btn.disabled = false; btn.innerHTML = 'Sync Live Shopify &#8635;'; });
  });

  document.getElementById('filterTabs').addEventListener('click', function (e) {
    var b = e.target.closest('.tab');
    if (!b) return;
    activeTab = b.dataset.tab;
    document.querySelectorAll('#filterTabs .tab').forEach(function (x) { x.classList.toggle('active', x === b); });
    render();
  });
  document.getElementById('threshSel').addEventListener('change', function () { threshold = Number(this.value); render(); });
  document.getElementById('batchSel').addEventListener('change', function () { batchTarget = Number(this.value); render(); });
  document.getElementById('searchInput').addEventListener('input', function () { query = this.value.trim().toLowerCase(); render(); });

  render();
})();
</script>
</body>
</html>
"""


def load_latest_json():
    if not os.path.exists(LATEST_JSON):
        return {}
    with open(LATEST_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def write_static_html(payload=None):
    data = payload if payload is not None else load_latest_json()
    html = HTML_TEMPLATE.replace("__INITIAL_DATA_JSON__", json.dumps(data))
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(STATIC_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    return html


def run_live_sync():
    res = subprocess.run([sys.executable, AGENT_SCRIPT], capture_output=True, text=True, timeout=45)
    if res.returncode != 0:
        return None, (res.stderr or res.stdout or "Sync failed")[:300]
    data = load_latest_json()
    write_static_html(data)
    return data, None


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/inventory"):
            self._send_json(200, load_latest_json())
            return
        html = write_static_html().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        if self.path.startswith("/api/sync"):
            data, err = run_live_sync()
            if err:
                self._send_json(500, {"error": err})
            else:
                self._send_json(200, data)
            return
        self._send_json(404, {"error": "Not found"})


def main():
    ap = argparse.ArgumentParser(description="GRPHX Inventory Command Center Server")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--render-only", action="store_true", help="Only render static HTML snapshot and exit")
    args = ap.parse_args()

    write_static_html()
    if args.render_only:
        print(f"Rendered static dashboard: {STATIC_HTML}")
        return

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    print(f"GRPHX Inventory Command Center LIVE at http://127.0.0.1:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
