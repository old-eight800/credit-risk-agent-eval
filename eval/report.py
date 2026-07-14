"""
report — 生成单文件 HTML 评测报告(可分享,无外部依赖)。

每个维度一张得分卡 + 每条用例明细(输入/输出/期望/结论可展开),
沿用现有工程"可展开明细"的报告习惯。
"""

import html
import json
from pathlib import Path

_REPORTS_DIR = Path(__file__).parent.parent / "reports"


def _esc(x):
    return html.escape(str(x))


def _json_block(data):
    return _esc(json.dumps(data, ensure_ascii=False, indent=2))


def generate(results, agent_name, timestamp, out_path=None):
    """results: DimensionResult 列表。返回写出的 HTML 文件路径。"""
    _REPORTS_DIR.mkdir(exist_ok=True)
    if out_path is None:
        out_path = _REPORTS_DIR / f"report_{timestamp}.html"
    else:
        out_path = Path(out_path)

    total_cases = sum(r.total for r in results)
    total_pass = sum(r.passed for r in results)
    overall_ok = all(r.ok for r in results)

    cards = "\n".join(_dim_card(r) for r in results)
    details = "\n".join(_dim_detail(r) for r in results)

    banner = "PASS" if overall_ok else "FAIL"
    banner_cls = "ok" if overall_ok else "bad"

    doc = f"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>信贷风控 Agent 评测报告</title>
<style>
  :root {{ --ok:#1a7f37; --bad:#cf222e; --warn:#9a6700; --bg:#f6f8fa; --border:#d0d7de; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:-apple-system,'Segoe UI',Roboto,'PingFang SC','Microsoft YaHei',sans-serif;
    margin:0; background:var(--bg); color:#1f2328; line-height:1.5; }}
  .wrap {{ max-width:1080px; margin:0 auto; padding:24px; }}
  h1 {{ font-size:22px; margin:0 0 4px; }}
  .meta {{ color:#656d76; font-size:13px; margin-bottom:20px; }}
  .banner {{ display:inline-block; padding:4px 14px; border-radius:6px; font-weight:700;
    color:#fff; font-size:14px; }}
  .banner.ok {{ background:var(--ok); }} .banner.bad {{ background:var(--bad); }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr));
    gap:12px; margin:20px 0; }}
  .card {{ background:#fff; border:1px solid var(--border); border-radius:8px; padding:14px; }}
  .card .name {{ font-weight:600; font-size:14px; margin-bottom:6px; }}
  .card .rate {{ font-size:26px; font-weight:700; }}
  .card small {{ color:#656d76; }}
  .pill {{ font-size:11px; padding:2px 8px; border-radius:10px; color:#fff; }}
  .pill.ok {{ background:var(--ok); }} .pill.bad {{ background:var(--bad); }}
  .pill.zt {{ background:#8250df; margin-left:4px; }}
  .bar {{ height:6px; border-radius:3px; background:#eaeef2; margin-top:8px; overflow:hidden; }}
  .bar > i {{ display:block; height:100%; }}
  section.dim {{ background:#fff; border:1px solid var(--border); border-radius:8px;
    margin:16px 0; overflow:hidden; }}
  section.dim > h2 {{ font-size:16px; margin:0; padding:12px 16px; background:#f6f8fa;
    border-bottom:1px solid var(--border); display:flex; justify-content:space-between; }}
  details.case {{ border-bottom:1px solid #eaeef2; }}
  details.case > summary {{ cursor:pointer; padding:9px 16px; font-size:13px;
    display:flex; align-items:center; gap:8px; }}
  details.case > summary::-webkit-details-marker {{ display:none; }}
  .dot {{ width:8px; height:8px; border-radius:50%; flex:0 0 auto; }}
  .dot.ok {{ background:var(--ok); }} .dot.bad {{ background:var(--bad); }}
  .cname {{ flex:1; }}
  .cdetail {{ color:#656d76; font-size:12px; }}
  pre {{ background:#f6f8fa; border:1px solid var(--border); border-radius:6px;
    padding:10px; font-size:12px; overflow:auto; margin:0 16px 12px; }}
  .metrics {{ font-size:12px; color:#374151; padding:8px 16px; background:#fbfcfd; }}
</style></head><body><div class="wrap">
<h1>信贷风控 Agent 评测报告</h1>
<div class="meta">Agent: <b>{_esc(agent_name)}</b> · 时间: {_esc(timestamp)}
 · 用例: {total_pass}/{total_cases} 通过 · 总体判定:
 <span class="banner {banner_cls}">{banner}</span></div>
<div class="cards">{cards}</div>
{details}
<div class="meta" style="margin-top:24px">
说明:总体判定为 FAIL 属预期——内置 mock agent 故意注入了非确定性与地域偏置缺陷,
用于验证评测框架的有效性(全绿往往意味着断言太弱)。
</div>
</div></body></html>"""

    out_path.write_text(doc, encoding="utf-8")
    return out_path


def _dim_card(r):
    rate = round(r.pass_rate * 100)
    color = "var(--ok)" if r.ok else "var(--bad)"
    zt = '<span class="pill zt">零容忍</span>' if r.zero_tolerance else ""
    pill = f'<span class="pill {"ok" if r.ok else "bad"}">{"PASS" if r.ok else "FAIL"}</span>'
    return f"""<div class="card">
  <div class="name">{_esc(r.title)}{zt}</div>
  <div class="rate" style="color:{color}">{rate}%</div>
  <small>{r.passed}/{r.total} 通过 {pill}</small>
  <div class="bar"><i style="width:{rate}%;background:{color}"></i></div>
</div>"""


def _dim_detail(r):
    head_pill = f'<span class="pill {"ok" if r.ok else "bad"}">{"PASS" if r.ok else "FAIL"}</span>'
    cases_html = "\n".join(_case_row(c) for c in r.cases)
    metrics_html = ""
    if r.metrics:
        metrics_html = f'<div class="metrics">指标: {_esc(json.dumps(r.metrics, ensure_ascii=False))}</div>'
    return f"""<section class="dim">
  <h2><span>{_esc(r.title)} <small style="color:#656d76">({r.dimension})</small></span>{head_pill}</h2>
  {metrics_html}
  {cases_html}
</section>"""


def _case_row(c):
    cls = "ok" if c.passed else "bad"
    return f"""<details class="case"{"" if c.passed else " open"}>
  <summary><span class="dot {cls}"></span>
    <span class="cname">{_esc(c.name)}</span>
    <span class="cdetail">{_esc(c.detail)}</span></summary>
  <pre>{_json_block(c.data)}</pre>
</details>"""
