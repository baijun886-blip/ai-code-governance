# AI Code Governance System 🤖

一套基于 AI Agent 的智能代码治理系统，用于解决大型项目中代码质量不可控、历史遗留逻辑难维护以及新人接手成本高的问题。

## ✨ 核心特性

- **自动代码分析** — 分析 Git 提交记录、模块依赖关系和历史 Bug 数据
- **风险优先级评估** — 对高风险代码区域进行智能排序
- **多 Agent 协同** — 5 个专职 Agent 各司其职，流水线式处理
- **项目记忆层** — 学习团队编码风格、命名习惯和 review 规则
- **CI/CD 集成** — 无缝接入现有开发流程

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                    Orchestrator (调度器)                  │
├─────────┬──────────┬──────────┬──────────┬──────────────┤
│  Task   │ Analysis │  Refactor│   Test   │  Evaluation  │
│Scheduler│  Agent   │   Agent  │   Agent  │    Agent     │
│  Agent  │          │          │          │              │
├─────────┴──────────┴──────────┴──────────┴──────────────┤
│                   Project Memory Layer                   │
│              (编码风格 / 命名习惯 / Review 规则)           │
└─────────────────────────────────────────────────────────┘
```

### Agent 职责

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| **TaskScheduler** | 拆解代码治理任务 | 项目仓库 / 配置 | 任务队列 |
| **AnalysisAgent** | 静态扫描 + 语义分析 | 代码文件 / Git 历史 | 风险报告 |
| **RefactorAgent** | 生成优化代码 | 风险报告 / 架构规范 | 重构补丁 |
| **TestAgent** | 自动生成回归测试 | 代码变更 | 测试结果 |
| **EvaluationAgent** | 风险评分 | 修改结果 | 评分报告 |

## 📁 项目结构

```
ai-code-governance/
├── agents/                    # Agent 实现
│   ├── base.py               # Agent 基类
│   ├── scheduler.py          # 任务调度 Agent
│   ├── analyzer.py           # 分析 Agent
│   ├── refactorer.py         # 重构 Agent
│   ├── tester.py             # 测试 Agent
│   └── evaluator.py          # 评估 Agent
├── memory/                    # 项目记忆层
│   ├── style_memory.py       # 编码风格记忆
│   └── rule_memory.py        # Review 规则记忆
├── analyzers/                 # 分析引擎
│   ├── git_analyzer.py       # Git 提交分析
│   ├── dependency.py         # 依赖关系分析
│   └── risk_scorer.py        # 风险评分器
├── integrations/              # 外部集成
│   ├── ci_runner.py          # CI/CD 集成
│   └── llm_client.py         # LLM 调用封装
├── config/                    # 配置
│   └── default.yaml          # 默认配置
├── orchestrator.py            # 主调度器
├── cli.py                     # 命令行入口
├── requirements.txt
└── README.md
```

## 🚀 快速开始

### 安装

```bash
git clone https://github.com/Cirrogent/ai-code-governance.git
cd ai-code-governance
pip install -r requirements.txt
```

### 配置

```bash
# 设置 LLM API Key
export LLM_API_KEY="your-api-key"

# 或复制配置文件修改
cp config/default.yaml config/local.yaml
```

### 使用

```bash
# 分析整个项目
python cli.py analyze --repo /path/to/project

# 只分析最近 N 次提交
python cli.py analyze --repo /path/to/project --commits 50

# 生成优化建议
python cli.py optimize --repo /path/to/project --apply

# 查看风险报告
python cli.py report --repo /path/to/project --format html
```

### 接入 CI/CD

```yaml
# .github/workflows/code-governance.yml
name: Code Governance
on: [push, pull_request]
jobs:
  govern:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: python cli.py analyze --repo . --ci
        env:
          LLM_API_KEY: ${{ secrets.LLM_API_KEY }}
```

## 📊 实际效果

| 指标 | 改进 |
|------|------|
| 每周自动处理优化任务 | 200+ |
| 重复性 review 工作减少 | ~80% |
| 线上低级错误率下降 | ~50% |
| 问题定位时间 | 从小时级 → 分钟级 |

## 🛠️ 技术栈

- **Python 3.11+** — 核心语言
- **GitPython** — Git 操作
- **AST / Tree-sitter** — 代码解析
- **OpenAI / Claude API** — LLM 调用
- **PyYAML** — 配置管理
- **Rich** — CLI 美化输出

## 📄 License

MIT License
