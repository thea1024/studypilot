# 本地 API

入口 [Swagger](http://127.0.0.1:8000/docs) · [OpenAPI](http://127.0.0.1:8000/openapi.json)。以下路径相对 `http://127.0.0.1:8000/api`，前端 5173 也代理 /api。示例使用原创演示课程 sample。禁用演示时以 GET /home 返回的课程 id 替代。

```bash
curl --noproxy '*' http://127.0.0.1:8000/api/home
curl --noproxy '*' -H 'Content-Type: application/json' -d '{"course_id":"sample","question":"精确率如何计算？","config":{"strategy":"hybrid","size":512,"overlap":64,"candidates":20,"top_k":5}}' http://127.0.0.1:8000/api/v1/retrieve
curl --noproxy '*' -H 'Content-Type: application/json' -d '{"course_id":"sample","question":"召回率的分母是什么？","mode":"strict"}' http://127.0.0.1:8000/api/v1/ask
```

## 知识库与学习

| 方法及路径 | 请求与结果 |
|---|---|
| GET /home | courses 含 documents、turns、stars 汇总和 recent，另有模型及外部供应商标志 |
| POST /courses · PUT /courses/{cid} | name 必填，description、cover_color、exam_date 可选。PUT 完整更新 |
| DELETE /courses/{cid} | 级联删除课程内的数据库资源，调用前在 UI 确认 |
| GET /courses/{cid}/documents | 资料状态、更新时间、警告、版本、位置和切片数 |
| POST /courses/{cid}/documents | multipart/form-data 的 file 和 source_type。每次一份，最大 32 MiB。返回 pending 后轮询列表 |
| GET /documents/{id} · GET /documents/{id}/original | 解析位置及原文、二进制原件。PDF 可追加 #page=页序 |
| POST /documents/{id}/retry | 作废旧索引、文档版本加一并排队处理。失败时重新提交 |
| DELETE /documents/{id} | 文件、全部索引版本、相关轮次、相应收藏与课程实验一并移除 |
| GET /courses/{cid}/threads | 返回本课历史会话 |
| GET 或 DELETE /threads/{tid} | 查看所有轮次或删除整段对话，包括收藏及 Trace |
| PUT /turns/{id}/feedback?value=1 | 1、-1、0 分别表示赞、踩、清空 |
| GET /stars · POST /stars/{turn_id} | 读取收藏或新建整轮收藏，传 query 参数 chunk_id 收藏原文 |
| PUT /stars/{id}?mastered=true · DELETE /stars/{id} | 更新自评或移除收藏 |

## V2 可复用的两个入口

`POST /v1/retrieve` 接受 course_id、question 和可选 config。strategy 为 dense、bm25 或 hybrid，size 在 64 至 1024 之间，overlap 不超过切片一半，top_k 在 1 至 20 之间且不能大于 candidates，后者最大 80。threshold 取 0.05 至 1。rerank 为布尔型，默认关闭。结果中 hits 含 chunk_id、document_id、document_version、定位、文本、名次和分数，另含阶段、上下文长度、索引版本和 assessment。单次检索不写对话，新切片参数可构建实验索引。

`POST /v1/ask` 接受 course_id、question、mode 和可选 thread_id。不传 thread_id 会新建对话，mode 默认为 strict，可选 expand。返回持久化轮次，读取 result 中的 answer、mode、evidence_status、claims、citations、grounded_sections、derived_sections、external_knowledge_sections、unanswered_parts、refusal_reason、verification_status、error、trace_id、query 与耗时。引用可重复指向同一切片的不同原句。未验证时先看 error，避免把拒答当知识传递。

## 追踪和评测

| 方法及路径 | 说明 |
|---|---|
| GET /courses/{cid}/traces · GET /traces/{id} | 最近 100 条和单条阶段明细，含耗时、状态、模型和供应商给出的用量 |
| POST /eval/estimate | 只读题库和参数。使用与提交相同的请求体，查看 count、upper、external、max_budget |
| POST /eval | 后台任务。kind 取 ablation、compare、enhanced，split 取 dev、test，另有 course_id、limit、budget、top_k、threshold、consent。外部评测需显式 consent 及服务器授权 |
| GET /courses/{cid}/runs · GET /runs/{id} | 历史或明细。轮询 done、total、status、results、metrics、config、error |
| PUT /runs/{id}/grade/{index}?correct=true | 完成后按 results 从零开始的下标记录人工复核，与自动分分开 |
| GET /runs/{id}/export?fmt=csv | fmt 可为 csv 或 json。JSON 含逐题原文等私有数据，请按课程授权管理 |
| DELETE /runs/{id} | 移除记录，进行中的评测在下一次任务检查时停止 |

错误响应通常使用 detail。404 表示资源已删除，409 包括重复文件、课程不符、索引版本变化及任务忙，413 为超限，415 为不支持的扩展名，422 为参数或题库格式不符合要求。模型生成失败会返回可追踪的 incomplete，向量接口异常可返回 502。服务只接受指定回环来源，上传需要明确长度，不支持分块传输。
