"""Daily equal-weight performance of each published TOP15, using the engine's start session."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

MODELS = ("base_top15", "leading_top15", "combined_top15")


def price_return(prices, start, end):
    first, last = prices.get(start), prices.get(end)
    if not all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in (first, last)):
        return None
    return (last / first - 1) * 100


def daily_results(data, panel, archive):
    end = data["market_asof"]
    assert panel["verified"] and panel["basis"] == "corporate_action_adjusted_close"
    assert panel["asof"] == end == panel["sessions"][-1]
    starts = {(row["asof"], row["strategy"]): row["performance_start"]
              for row in data["performance"]["cohorts"] if row["horizon"] == "1w"}
    results = []
    for path in sorted(archive.glob("*.json"), reverse=True):
        snapshot = json.loads(path.read_text())["snapshot"]
        if not snapshot["official_ranking"]:
            continue
        day = snapshot["asof"]
        start = starts.get((day, MODELS[0]))
        assert all(starts.get((day, model)) == start for model in MODELS)
        item = {"asof": day, "published": snapshot["published_at"][:10],
                "start": start, "end": end, "models": {}}
        results.append(item)
        if not start:
            continue
        benchmark = price_return(panel["benchmark"], start, end)
        item["benchmark"] = benchmark
        for model in MODELS:
            tickers = {row["ticker"] for row in snapshot["strategies"][model]}
            assert len(tickers) == 15
            returns = [price_return(panel["prices"].get(ticker, {}), start, end)
                       for ticker in sorted(tickers)]
            value = mean(returns) if None not in returns else None
            excess = value - benchmark if value is not None and benchmark is not None else None
            item["models"][model] = {"return_pct": value, "excess_pp": excess}
    return results


VIEW = """
function renderDaily(results) {
  const box = $("dailyPerformance");
  box.replaceChildren();
  if (!results?.length) return;
  const select = document.createElement("select");
  select.setAttribute("aria-label", "공식 추천일 선택");
  results.forEach((item, index) => {
    select.add(new Option(item.published+" 추천 · "+item.asof+" 종가 기준", index));
  });
  const current = results.findIndex(item => item.start && item.start < item.end);
  select.selectedIndex = current < 0 ? 0 : current;
  const message = el("p", "", "muted");
  const wrap = el("div", "", "tablewrap");
  const table = el("table", "", "performance-table");
  wrap.append(table);
  box.append(el("h3", "추천 이후 누적 성과"), select, message, wrap);
  function show() {
    const item = results[select.selectedIndex];
    table.replaceChildren();
    wrap.hidden = !item.start;
    if (!item.start) {
      message.textContent = "추천 발표 후 첫 거래일 종가를 기다리고 있습니다. 기준 종가가 반영되면 추적을 시작합니다.";
      return;
    }
    message.textContent = item.start+" 종가 → "+item.end+" 종가 · TOP15 동일 비중 · 수정주가 기준";
    const header = table.createTHead().insertRow();
    for (const title of ["평가모델","누적수익률","KOSPI 수익률","KOSPI 대비 초과수익률"]) {
      header.append(el("th", title));
    }
    const body = table.createTBody();
    for (const [key, name] of [["base_top15","기본평가"],["leading_top15","상승 선행"],["combined_top15","종합평가"]]) {
      const model = item.models[key];
      const row = body.insertRow();
      row.insertCell().textContent = name+" TOP15";
      for (const value of [model.return_pct, item.benchmark, model.excess_pp]) {
        const cell = row.insertCell();
        cell.textContent = performancePct(value);
        if (valid(value)) cell.className = changeClass(value);
      }
      if (valid(model.excess_pp)) row.lastElementChild.textContent += "p";
    }
  }
  select.onchange = show;
  show();
}
"""


def enhance(site, dashboard, panel, manifest):
    dashboard["performance"]["daily"] = daily_results(
        dashboard, panel, site / "data/v33_official_recommendations")
    page = site / "index.html"
    html = page.read_text()
    anchor = '<div class="perf-empty">'
    function = 'function renderPerformance(payload){'
    assert html.count(anchor) == html.count(function) == 1
    html = html.replace(anchor, '<div id="dailyPerformance"></div><h3>기간별 성과</h3>' + anchor)
    html = html.replace(function, VIEW + function + '\n  renderDaily(payload?.daily);')
    html = html.replace("아직 성과 측정 기간이 충분히 경과하지 않았습니다.", "기간별 수익률은 기준 종가 이후 5거래일부터 표시됩니다.")
    page.write_text(html)
    manifest["files"]["index.html"] = hashlib.sha256(page.read_bytes()).hexdigest()
