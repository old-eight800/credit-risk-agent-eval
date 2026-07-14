#!/usr/bin/env python3
"""
信贷风控 Agent 评测框架 — CLI 入口

对信贷风控决策 Agent 做 7 维度评测:一致性 / 单调性 / 边界 / 公平性 /
合规 / 可解释性 / 鲁棒性。输出控制台摘要 + 单文件 HTML 报告。

用法:
    python main.py                              # 跑全部维度(默认 mock agent)
    python main.py --suite fairness,monotonicity
    python main.py --agent mock                 # 指定 agent(默认 mock)
    python main.py --judge                      # 开启 LLM-Judge 评可解释性(需 .env)
    python main.py --no-report                  # 只看控制台,不生成 HTML

接入真实系统: 在 agent/ 下实现 HttpRiskAgent,并在 agent_interface.get_agent 里
返回它,然后 --agent http 即可,评测代码无需改动。
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.policy_loader import Policy
from agent.agent_interface import get_agent
from eval import runner, report


def main():
    ap = argparse.ArgumentParser(
        description="信贷风控 Agent 评测框架",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", default="all",
                    help="维度: all 或逗号分隔(consistency,monotonicity,boundary,"
                         "fairness,compliance,explainability,robustness)")
    ap.add_argument("--agent", default="mock", help="agent 类型: mock | http")
    ap.add_argument("--judge", action="store_true",
                    help="开启 LLM-Judge 评可解释性(需配置 .env)")
    ap.add_argument("--no-report", action="store_true", help="不生成 HTML 报告")
    ap.add_argument("--policy", default=None, help="policy.yaml 路径(默认 config/policy.yaml)")
    args = ap.parse_args()

    policy = Policy.load(args.policy)
    agent = get_agent(args.agent, policy=policy)

    # 可选 LLM(仅 --judge 用)
    llm = None
    if args.judge:
        try:
            from eval.llm_client import LLMClient
            llm = LLMClient()
            print(f"🤖 LLM-Judge 已启用: {llm.model}")
        except Exception as e:
            print(f"⚠️  LLM 初始化失败,可解释性维度将退化为纯规则校验: {e}")

    print(f"\n{'='*60}\n信贷风控 Agent 评测 · agent={agent.name} · suite={args.suite}\n{'='*60}")
    results = runner.run_suite(agent, policy, suite=args.suite, judge=args.judge, llm=llm)

    # 控制台汇总
    print(f"\n{'-'*60}\n汇总:")
    for r in results:
        flag = "✅" if r.ok else "❌"
        zt = " [零容忍]" if r.zero_tolerance else ""
        print(f"  {flag} {r.title:<28} {r.passed:>3}/{r.total:<3} "
              f"({r.pass_rate*100:.0f}%){zt}")
    ok = runner.overall_ok(results)
    print(f"\n总体判定: {'✅ PASS' if ok else '❌ FAIL'}")

    if not args.no_report and results:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = report.generate(results, agent.name, ts)
        print(f"📄 HTML 报告: {path}")

    # 退出码: 有维度不合格返回 1(便于 CI 门禁)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
