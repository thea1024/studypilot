# 知航 StudyPilot

期末复习时，怎么确认一个公式是老师讲过的，还是模型自己补充的？知航把课程问答和原文放在同一屏。学生可以点开引用核对讲义，把有用的原句收藏到复习中心。资料不足时，系统会说明缺口或请学生补充问题。

[产品需求](docs/PRD_V1.md) · [检索原理](docs/RAG_WORKFLOW.md) · [评测报告](docs/EVALUATION.md) · [测试记录](docs/TEST_REPORT.md)

![在文本分析示例课中比较精确率和召回率，点击回答下的引用即可在右栏核对讲义原文](docs/images/answer.png)

## 用示例课试一遍

安装需要 Python 3、Node.js（推荐 22.12 或更新）、npm、make、curl 和网络。已在 Apple Silicon 的 macOS 上验证。首次使用时克隆项目并启动。

```bash
git clone https://github.com/thea1024/studypilot.git
cd studypilot
make setup
make dev
```

安装会创建 Python 3.12 环境并下载本地 BGE 向量模型。默认按原文摘录回答，无需 API Key。启动后打开 [本地工作台](http://127.0.0.1:5173/)，首次运行会导入两份[原创讲义](sample_data/)。

1. 在「文本分析」里问“精确率和召回率的分母分别是什么？”，点击来源，核对公式，再收藏一段原文。
2. 新建对话，问“月球地形如何形成？”，观察严格模式如何处理课程外的问题。
3. 到「RAG 实验室」查看本次检索返回了什么。在「检索对比」中输入“词袋模型保留词序吗？”，切换检索策略，比较片段排名和耗时。
4. 在「评测中心」选择开发集，运行 Dense 与 Hybrid 消融实验。示例题库有 [50 道题](sample_data/questions.json)，其中 20 道用于开发，30 道用于测试。

| 原文核对与部分回答 | 同一问题的两种检索结果 |
|---|---|
| [![问答和证据](docs/images/evidence.png)](docs/images/evidence.png) | [![检索对比](docs/images/retrieval.png)](docs/images/retrieval.png) |

## 用真实课件测了什么

两门课共 15 份 PDF、736 页。每门课拟了 50 道候选题，取其中 30 道做测试。固定切片、模型与候选数，单独比较检索策略，再比较三种完整问答方案。

| 课程 | 纯向量 Recall@5 | 混合检索 Recall@5 | 无资料模型通过 | 基础 RAG 通过 | 增强 RAG 通过 |
|---|---:|---:|---:|---:|---:|
| 人工智能理论基础 | 69.05% | 83.33% | 15/30 | 15/30 | 23/30 |
| 最优化理论与算法 | 59.52% | 73.81% | 10/30 | 12/30 | 21/30 |

**检索到原文，仍有可能没答全。** 每门课的 Recall@5 只统计 21 道带证据标注的题。增强组通过的 44 题里有 18 道是正确拒答。跨文档综合题仅通过 2/12，后续优先检查多份资料中的关键条件是否都被保留。

题目由 AI 辅助拟定，结果来自分析错题后的同题回归，按关键词、原文与拒答规则自动评分，尚未经过独立人工评审。仓库提供[脱敏实验汇总](docs/evaluation-summary.json)和[逐项定义](docs/EVALUATION.md)。私人课件、真实课程题库、问答记录及模型权重均未上传。页面截图全部来自隔离的「文本分析」示例课。

## 运行方式与数据

- **课程资料**　支持 PDF、PPTX、DOCX、TXT 和 Markdown。按课程和文档版本检索。PDF 按页定位，PPTX 按幻灯片，DOCX 按段落或表格。复杂公式和 OCR 结果请对照原件。
- **检索与问答**　SQLite 持久化资料和向量，NumPy 精确检索，BM25 和 BGE 按排名融合。严格模式核验引用，知识拓展模式单独标出模型补充。前端使用 React 与 TypeScript，后端使用 FastAPI。
- **可选生成模型**　Apple Silicon 可在首次安装时用 `make local-model` 代替 `make setup`，同时安装本地 Qwen。已有 `.env` 会保留。三组问答对照与模型拓展需要生成模型。
- **隐私**　仅供本机单用户使用。数据位于 `data/`，权重位于 `.cache/`。默认禁用外部模型。如按 [.env.example](.env.example) 接入外部服务，需显式开启 `ALLOW_REMOTE`，供应商会收到相应问题或课程片段。更换嵌入模型后需重新建立索引。

使用 Ctrl+C 停止服务，再次启动只需 `make dev`。`make check` 执行静态检查，`make test` 运行后端测试、前端构建和 Playwright 测试。测试使用独立数据库和 8001 端口。

<details>
<summary>本地模型配置与离线工具</summary>

如已安装本地 Qwen 且已有 `.env`，核对以下设置后重启。

```dotenv
LLM_PROVIDER=compatible
LLM_BASE_URL=http://127.0.0.1:8081/v1
LLM_MODEL=Qwen2.5-1.5B-Instruct-4bit
EMBEDDING_PROVIDER=bge
ALLOW_REMOTE=false
```

停服后可批量导入单门课程。首次建库会自动创建示例课程，删除课程后重启不会重新创建。其他课程的标注文件放在 `DATA_DIR/evaluation/<course_id>.json`。

```bash
PYTHONPATH=backend .venv/bin/python scripts/import_course.py ./material "课程名"
PYTHONPATH=backend .venv/bin/python scripts/evaluate.py 文本分析 dev ablation
PYTHONPATH=backend .venv/bin/python scripts/summary.py
```

</details>

[系统架构](docs/ARCHITECTURE.md) · [接口说明](docs/API_REFERENCE.md) · [技术决策](docs/DECISION_LOG.md) · [开源组件](docs/OPEN_SOURCE_RESEARCH.md) · [已知限制](docs/KNOWN_ISSUES.md) · [后续计划](docs/V2_EXTENSION_PLAN.md)
