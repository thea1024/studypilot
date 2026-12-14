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
