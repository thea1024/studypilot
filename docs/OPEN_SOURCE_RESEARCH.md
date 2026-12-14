# 开源调研与采用范围

2026-12-14 查阅了以下项目的上游文档、目录与许可证。链接固定到调研时的 main 提交。四者只作为设计参考，未复制其代码、界面、测试集或商标，均无需启动。

| 项目与许可证 | 关注的实现 | 知航的取舍 |
|---|---|---|
| [OpenAI Knowledge Retrieval](https://github.com/openai/openai-knowledge-retrieval/tree/f62c5dd49955d2bc793e0a55989863dca61f1ead) · MIT | app、cli、configs、ingestion、evals 分离。配置驱动递归及按标题切片、托管检索或自选存储，可选问题扩展、相似度过滤与重排，评测能接已有或合成数据 | 保留可替换的 Provider、显式阶段、独立题库及配置快照。以本地服务、环境配置与 Pydantic 校验降低安装成本，数据默认不出机器 |
| [RAGFlow](https://github.com/infiniflow/ragflow/tree/d10fbff9754966daf296fd71c7faeb3e7fcadee0) · Apache-2.0 | 按文档类型组织解析，片段可视化，可从答案回看出处 | 课程页看解析，聊天右栏核对页码。融合采用本地双路排名的 RRF，不引入其多服务栈 |
| [Docling](https://github.com/docling-project/docling/tree/180f9de72daf20f7c5d04a336f8dc7438d3f6910) · MIT | 多格式统一文档表示，区分布局、结构、表格与文本 | 将输入统一为位置、原文、警告，保留原文件。扫描页和复杂公式显式披露，避免将 OCR 当作无误转录 |
| [Ragas](https://github.com/vibrantlabsai/ragas/tree/8c63f10d500c44efbf24fdb9e2920de2104c321c) · Apache-2.0 | 分开评价检索与生成，[Faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/) 按可被上下文支持的陈述计分 | 本地可复现实验优先。独立计算证据位置召回、原句支持及拒答，注明规则代理指标的边界，不将它们称为 Ragas 得分 |

## 设计结论

按课程和文档版本限制召回集合。在每个真实位置内优先保留段落，分词后做稠密向量与 BM25 两路检索。以排名融合避开量纲问题。聊天只消费校验后的结果。证据卡的文件名、定位与引文由数据库补齐，实验室可检查被丢弃的草稿判断。课程变动时，引用必须重新检查。

## 实际使用的依赖

本机安装清单和许可证元数据核对于 2026-12-14。以下是主要直接组件及运行时，完整依赖树、下载来源和间接依赖版本以 [Python 锁定文件](../backend/requirements.txt)、[可选模型环境](../backend/requirements-mlx.txt)与 [npm 锁定文件](../frontend/package-lock.json) 为准。

| 范围 | 版本与许可 |
|---|---|
| 服务与存储 | FastAPI 0.168.0、pydantic-settings 2.16.4、SQLAlchemy 2.0.59 均为 MIT。Uvicorn 0.57.0、HTTPX 0.29.0 为 BSD-3-Clause。python-multipart 0.0.34 为 Apache-2.0 |
| 解析 | [PyMuPDF 1.28.2](https://github.com/pymupdf/PyMuPDF) 使用 AGPL-3.0 或 Artifex 商业许可。python-pptx 1.0.2、python-docx 1.2.0 为 MIT。OCR 通过自写的 Swift 程序调用系统 Vision，不附带 Apple 框架 |
| 检索 | NumPy 2.5.5 为 BSD-3-Clause 并含第三方组件。rank-bm25 0.2.2、tokenizers 0.23.3 为 Apache-2.0。jieba 0.42.1、onnxruntime 1.32.0 为 MIT |
| 可选生成 | MLX 0.32.5、MLX-LM 0.32.2 为 MIT，服务适配与回环启动逻辑自行编写 |
| 界面 | React 与 react-dom 19.3.1、Tailwind CSS 4.3.5、Vite 7.3.8、Radix Dialog 1.3.4 和 Dropdown Menu 2.2.4、Recharts 3.11.3 为 MIT。lucide-react 0.548.0 为 ISC。TypeScript 5.9.3 为 Apache-2.0 |
| 内容呈现 | react-markdown 10.1.0、remark-gfm 4.0.1、remark-math 6.0.0、rehype-katex 7.0.1、KaTeX 0.16.47 均为 MIT |
| 测试 | pytest 9.2.0、Ruff 0.17.7 为 MIT。Playwright 1.66.0 为 Apache-2.0 |

## 本地模型

- [BAAI 中文 BGE small v1.5](https://huggingface.co/BAAI/bge-small-zh-v1.5) 为 MIT。使用 [Xenova ONNX 文件](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/75c43b069aac4d136ba6bc1122f995fedcfd2781)，取首位置向量并归一化。
- [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) 为 Apache-2.0。使用 [MLX Community 4 位量化版](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677)，仅用于本机问答和实验。

[下载脚本](../scripts/models.py) 固定修订和摘要，安装保留包内许可证，仓库不再分发依赖源码和权重。上游版权及 NOTICE 归相应权利人。若要发布源代码、二进制、模型或提供网络服务，需另行检查所有第三方声明、课件授权及 PyMuPDF 的 AGPL 条款，必要时换解析器或另获许可。本地交付没有授予项目开源许可。
