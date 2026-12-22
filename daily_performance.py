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


def path_returns(prices, start, sessions):
    return [price_return(prices, start, day) for day in sessions]


def daily_results(data, panel, archive, *, evaluation=False):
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
        if evaluation:
            start = day
        item = {"asof": day, "published": snapshot["published_at"][:10],
                "start": start, "end": end, "models": {}}
        if snapshot.get("scoring_version"):
            item["scoring_version"] = snapshot["scoring_version"]
        results.append(item)
        if not start:
            continue
        benchmark = price_return(panel["benchmark"], start, end)
        item["benchmark"] = benchmark
        sessions = [day for day in panel["sessions"] if start <= day <= end]
        item["dates"] = sessions
        item["benchmark_path"] = path_returns(panel["benchmark"], start, sessions)
        for model in MODELS:
            tickers = {row["ticker"] for row in snapshot["strategies"][model]}
            assert len(tickers) == 15
            returns = [price_return(panel["prices"].get(ticker, {}), start, end)
                       for ticker in sorted(tickers)]
            value = mean(returns) if None not in returns else None
            excess = value - benchmark if value is not None and benchmark is not None else None
            paths = [path_returns(panel["prices"].get(ticker, {}), start, sessions)
                     for ticker in sorted(tickers)]
            path = [mean(day) if None not in day else None for day in zip(*paths)]
            item["models"][model] = {"return_pct": value, "excess_pp": excess, "path": path}
    return results


VIEW = """
function drawPerformancePath(item) {
  const box = $("perfChartStatus");
  if (!item?.start || !(item.dates?.length > 1)) {
    box.textContent = "선택한 추천일은 비교할 거래일이 아직 부족합니다. 거래일이 쌓이면 그래프로 표시합니다.";
    return;
  }
  const sets = [["기본평가",item.models.base_top15.path,"var(--blue)"],["상승 선행",item.models.leading_top15.path,"var(--warn)"],["종합평가",item.models.combined_top15.path,"var(--accent)"],["KOSPI",item.benchmark_path,"var(--muted)"]];
  const all = [0,...sets.flatMap(x => x[1])].filter(valid), pad = (Math.max(...all)-Math.min(...all))*.12 || 1;
  const min = Math.min(...all)-pad, max = Math.max(...all)+pad, mobile = window.innerWidth <= 600, x0 = 62, x1 = mobile ? 350 : 700, y0 = 14, y1 = 190;
  const x = i => x0+i/(item.dates.length-1)*(x1-x0), y = v => y0+(max-v)/(max-min)*(y1-y0);
  const svg = svgNode("svg",{viewBox:mobile ? "0 0 360 222" : "0 0 720 222",role:"img","aria-label":item.start+" 이후 TOP15와 KOSPI 누적수익률 비교"});
  const text = (value,attrs) => {const n = svgNode("text",{fill:"var(--muted)","font-size":11,...attrs}); n.textContent = value; svg.append(n);};
  for (let i=0;i<=4;i++) {
    const v = max-i*(max-min)/4;
    svg.append(svgNode("line",{x1:x0,x2:x1,y1:y(v),y2:y(v),stroke:"var(--line)"}));
    text(performancePct(v),{x:x0-8,y:y(v)+4,"text-anchor":"end"});
  }
  svg.append(svgNode("line",{x1:x0,x2:x1,y1:y(0),y2:y(0),stroke:"var(--muted)","stroke-dasharray":"4 4"}));
  for (const [label,path,color] of sets) {
    let d = "", pen = false;
    path.forEach((v,i) => {if (!valid(v)) {pen=false;return;} d += (pen?"L":"M")+x(i).toFixed(1)+" "+y(v).toFixed(1); pen=true;});
    svg.append(svgNode("path",{d,fill:"none",stroke:color,"stroke-width":label==="KOSPI"?2:2.8,"stroke-linejoin":"round",...(label==="KOSPI"?{"stroke-dasharray":"6 4"}:{})}));
    path.forEach((v,i) => {if (!valid(v)) return; const dot = svgNode("circle",{cx:x(i),cy:y(v),r:3,fill:color}), tip = svgNode("title"); tip.textContent = item.dates[i]+" · "+label+" "+performancePct(v); dot.append(tip); svg.append(dot);});
  }
  const last = item.dates.length-1;
  [...new Set([0,Math.floor(last/2),last])].forEach(i => text(item.dates[i].slice(5).replace("-","."),{x:x(i),y:210,"text-anchor":i===0?"start":i===last?"end":"middle"}));
  box.replaceChildren(svg);
}
function renderDaily(results, evaluation) {
  const box = $(evaluation ? "evaluationPerformance" : "dailyPerformance");
  box.replaceChildren();
  if (!results?.length) return;
  const select = document.createElement("select");
  select.setAttribute("aria-label", evaluation ? "평가 기준일 선택" : "추천일 선택");
  results.forEach((item, index) => {
    select.add(new Option(item.published+" 추천 · "+item.asof+" 종가 기준"+(results.some(x => x.scoring_version) && !item.scoring_version ? " · 이전 평가 방식" : ""), index));
  });
  const current = results.findIndex(item => item.start && item.start < item.end);
  select.selectedIndex = current < 0 ? 0 : current;
  const message = el("p", "", "muted");
  const wrap = el("div", "", "tablewrap");
  const table = el("table", "", "performance-table");
  wrap.append(table);
  box.append(el("h3", evaluation ? "평가 기준일 대비 누적 성과" : "추천 공개 이후 누적 성과"), select, message, wrap);
  function show() {
    const item = results[select.selectedIndex];
    if (!evaluation) drawPerformancePath(item);
    table.replaceChildren();
    wrap.hidden = !item.start;
    if (item.start && item.start === item.end) {
      wrap.hidden = true;
      message.textContent = item.start+" 종가가 기준가격입니다. 다음 거래일 종가부터 성과를 표시합니다.";
      return;
    }
    if (!item.start) {
      message.textContent = "추천 발표 후 첫 거래일 종가를 기다리고 있습니다. 기준 종가가 반영되면 추적을 시작합니다.";
      return;
    }
    const basis = evaluation ? "추천 공개 전 변동 포함 · " : "공개 후 첫 종가 기준 · ";
    message.textContent = basis + item.start+" 종가 → "+item.end+" 종가 · TOP15 동일 비중 · 수정주가 기준";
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
    dashboard["performance"]["evaluation_daily"] = daily_results(
        dashboard, panel, site / "data/v33_official_recommendations", evaluation=True)
    page = site / "index.html"
    html = page.read_text()
    anchor = '<div class="perf-empty">'
    function = 'function renderPerformance(payload){'
    call = 'renderPerformance(d.performance);'
    assert html.count(anchor) == html.count(function) == html.count(call) == 1
    html = html.replace(anchor, '<div id="evaluationPerformance"></div><div id="dailyPerformance"></div><h3>추천 공개 이후 수익률 추이</h3>' + anchor)
    html = html.replace(function, VIEW + function)
    html = html.replace(call, call + 'renderDaily(d.performance?.evaluation_daily, true);renderDaily(d.performance?.daily, false);')
    html = html.replace("아직 성과 측정 기간이 충분히 경과하지 않았습니다.", "기간별 수익률은 기준 종가 이후 5거래일부터 표시됩니다.")
    page.write_text(html)
    manifest["files"]["index.html"] = hashlib.sha256(page.read_bytes()).hexdigest()
