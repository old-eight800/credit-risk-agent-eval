"""
runner — 编排各评测维度并汇总。
"""

from eval.dimensions import (
    consistency, monotonicity, boundary, fairness,
    compliance, explainability, robustness,
)

# 维度注册表(顺序即报告展示顺序)
DIMENSIONS = {
    "consistency": consistency,
    "monotonicity": monotonicity,
    "boundary": boundary,
    "fairness": fairness,
    "compliance": compliance,
    "explainability": explainability,
    "robustness": robustness,
}

ALL = list(DIMENSIONS.keys())


def run_suite(agent, policy, suite=None, judge=False, llm=None):
    """运行指定维度,返回 DimensionResult 列表。

    suite: None/"all" 跑全部;或维度名列表。
    """
    if suite in (None, "all", ["all"]):
        names = ALL
    elif isinstance(suite, str):
        names = [s.strip() for s in suite.split(",") if s.strip()]
    else:
        names = suite

    results = []
    for name in names:
        mod = DIMENSIONS.get(name)
        if mod is None:
            print(f"⚠️  未知维度: {name}(可选: {', '.join(ALL)})")
            continue
        print(f"▶ 运行维度: {name} ...")
        res = mod.run(agent, policy, judge=judge, llm=llm)
        status = "✅ PASS" if res.ok else "❌ FAIL"
        print(f"  {status}  {res.passed}/{res.total} 通过"
              f"{'  [零容忍]' if res.zero_tolerance else ''}")
        results.append(res)
    return results


def overall_ok(results):
    return all(r.ok for r in results)
