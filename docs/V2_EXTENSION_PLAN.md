# V2 个性化学习建议

本文仅记录接口与验证计划。当前产品止于问答、证据、收藏、自评与实验，不会自行制定日程、出题或推断学生水平。

## 当前接口能做什么

- `POST /api/v1/retrieve` 用课程 ID、查询和检索配置返回有位置信息的片段和判断。先检索可用于判断讲义能否支持某个学习目标。首次使用新切片参数会构建实验索引，批处理应固定允许的索引版本。
- `POST /api/v1/ask` 复用同课会话，默认 strict。从 result 读取证据状态、校验状态、引用、未覆盖部分和 Trace ID。这一调用会写学生历史，不应直接拿来做后台预生成。
- `GET /api/stars` 能读到用户主动收藏的内容与掌握自评。自评表示复习意愿和自我判断，不能单独作为能力分数。

## 建议新增的契约

为自动任务增加独立的服务入口，接收主体身份、被授权课程、目的、幂等键、允许的操作、请求上限、截止时间和目标文档版本。与 V1 共用内部 pipeline 和证据检查，不写学生问答计数。只返回明确的结构化结果与来源。拒答、冲突、来源失效、校验未完成时停止自动生成，展示缺口并允许人工修订。工具调用由预先授权的调度器验证，上传文档不能授予权限。

| 拟议实体 | 关键字段 | 约束 |
|---|---|---|
| learning_goal | owner_id、course_id、target、exam_at、timezone、revision | 学生明确确认，支持暂停和删除 |
| concept_source | concept_id、document_id、document_version、location、start、end、quote_hash | 重切片后重新映射，文档变化先复核 |
| practice_item | item_id、concept_id、input、rubric、trace_id、status | 先验证可答性及评分依据，待审核内容不能用于真实评分 |
| attempt | item_id、owner_id、response、rubric_revision、outcome、reviewer、created_at | 保留原始记录与修订，允许申诉和纠错 |
| mastery_estimate | owner_id、concept_id、sample_count、method_version、estimate、as_of | 与 stars.mastered 分开，样本不足显示未知 |
| plan_entry | goal_id、concept_id、due_at、status、reason、confirmed_at | 默认草案，排期和外部通知需要另行授权 |
| agent_run | purpose、owner_id、idempotency_key、budget、state、trace_id | 幂等、限额、取消、超时、按课程级联清理 |

## 验证顺序

1. 先请课程专家复核题库，单列公式、英文、跨页和多文档问题。建立未用于研发的新留出集，比较程序分与人工分的一致性。
2. 从学生主动选择的一条收藏出发，生成一条可核验练习草案。先测试错题、歧义、无解与过期证据的拦截率，达不到预定要求时仅返回原文。
3. 获得明确同意后才记录作答。以延迟复测和相同难度条件下的学习效果评估收益，记录误判、时间负担和退出率。不要用打开次数代替学习成效。
4. 最后验证排期建议及修改成本。上线前补全身份隔离、数据导出、删除传播、预算控制、日志脱敏和版本回滚。保留回到 V1 手动复习的入口。
