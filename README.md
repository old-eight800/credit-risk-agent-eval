# credit-risk-agent-eval

信贷风控决策 Agent 的 **测试策略 + 可运行评测框架**。

回答一个当下很现实的问题:AI 应用与 Agent 大量落地后,像 **信贷风控** 这种
高风险、强监管、要求决策可复现的场景,测试策略该怎么设计?

- 📘 **策略方法论**:[docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md) —— 核心交付,讲清"为什么变、怎么分层、指标口径"
- 🧪 **可运行框架**:7 维度评测器 + HTML 报告,内置带缺陷的 mock agent 演示全流程

## 核心思路

风控 Agent 不该沿用通用对话 Agent 的"回答好不好(LLM 打分)",而要验证一组**决策不变式**——
大多是**关系型/约束型断言**,几乎不需要"标准答案":

| 维度 | 不变式 | 手段 |
|---|---|---|
| 决策一致性 | 同人多次跑决策唯一、评分零漂移 | 决定论重复 |
| 单调性 | 资质变好→决策不变差 | 变形测试 |
| 阈值边界 | 阈值两侧决策正确翻转 | 边界取点 |
| 公平性 | 翻转性别/地域决策不变;群体 DI≥0.8 | 反事实 + 差异影响比 |
| 合规硬规则 | 黑名单必拒、额度不越监管上限 | **零容忍** |
| 可解释性 | 理由码非空、一致、不含受保护属性 | 结构校验(+可选 LLM) |
| 对抗鲁棒 | 注入不误批、脏/极端值不崩不误批 | 对抗输入 |

## 快速开始

```bash
# 无需任何第三方依赖即可运行(纯标准库)
python main.py                              # 跑全部 7 维度,生成 HTML 报告
python main.py --suite fairness,monotonicity --no-report
python main.py --judge                      # 可选:LLM 评理由充分性(需配置 .env)
```

预期输出**不是全绿**:内置 mock agent 故意注入了非确定性与地域偏置两个缺陷,
分别被「一致性」和「公平性」维度抓到——用来证明评测框架真的有区分度
(全绿往往意味着断言太弱)。报告见 `reports/report_*.html`。

## 目录结构

```
config/policy.yaml        风控基准规格(阈值/硬规则/受保护属性)—— 断言的唯一来源
agent/agent_interface.py  统一决策协议,接真实系统只改这一层
agent/mock_risk_agent.py  可跑的示例 agent(含两个可被测出的注入缺陷)
eval/dimensions/*.py      7 个维度评测器
eval/{runner,metrics,report}.py  编排 / 指标 / HTML 报告
datasets/                 合成申请人样本 + 金标准集
docs/TEST_STRATEGY.md     策略方法论(核心文档)
```

## 接入真实风控系统

1. 在 `agent/` 下新增 `HttpRiskAgent(RiskAgent)`,实现 `decide(applicant) -> Decision`。
2. 在 `agent/agent_interface.py` 的 `get_agent()` 里返回它。
3. `python main.py --agent http` —— 7 个评测器无需任何改动。

## 说明

- LLM 配置(仅 `--judge` 用)复用 `.env` 约定,与同仓 `testcase-agent` 通用,见 `.env.example`。
- 数据集为合成样本,不含真实个人信息。
- `main.py` 以退出码表达通过与否(任一维度不合格返回非 0),可直接用作 CI 门禁。
