\# Bug 报告



\## Bug-001：创建岗位时技能要求为空未校验，导致匹配结果异常



\- \*\*严重程度\*\*：一般

\- \*\*优先级\*\*：P2

\- \*\*所属模块\*\*：岗位管理 / 智能匹配

\- \*\*发现环境\*\*：Windows 11，Python 3.12，FastAPI 本地测试环境

\- \*\*复现步骤\*\*：

&#x20; 1. 使用 `hr / hr123` 登录，获取 token

&#x20; 2. 调用 `POST /api/jobs`

&#x20;    ```json

&#x20;    {"title": "测试岗位", "required\_skills": "", "min\_years": 0}

观察返回结果



对任意候选人调用 POST /api/matches/{job\_id}/{candidate\_id}



预期结果：



创建岗位时 required\_skills 为必填项，空字符串应返回 400，提示技能要求不能为空



实际结果：



岗位创建成功（200）



匹配时因岗位技能为空，技能分记 0 分，年限分默认 30 分，总分 30，返回“低匹配”，理由可解释性较差



影响：



可能产生无技能要求的无效岗位，导致匹配分数失真



备注：



建议在 create\_job 中增加 required\_skills.strip() 校验，并在匹配逻辑中对空岗位技能做兜底提示



Bug-002：匹配理由技能大小写归一化导致大小写敏感断言误报

严重程度：轻微



优先级：P3



所属模块：智能匹配 / 自动化测试



发现环境：pytest 自动化测试阶段



复现步骤：



岗位技能为 Python,SQL,测试，候选人技能为 Python,SQL

调用匹配接口，查看 reason

测试脚本断言 "Python" in reason

预期结果：



断言应通过，或接口返回统一大小写格式



实际结果：



后端 parse\_skills() 统一转小写，reason 返回 匹配技能：python, sql...



原测试断言大写 Python 导致失败，后将断言改为 "python" in result\["reason"].lower() 通过



处理结论：



后端大小写归一化逻辑合理，属于测试断言未对齐大小写；已修正测试用例



经验总结：



技能类字段测试需统一大小写后再断言，避免误报



text



\---



\### 6. `docs/data-check-report.md`



```markdown

\# 数据核对报告



\## 1. 核对目标

验证候选人 CSV 导入过程中：

\- 接口返回的总行数、成功行数、失败行数是否一致

\- 数据库 `import\_batches` 批次台账与接口结果是否一致

\- 数据库 `candidates` 实际入库明细是否与成功行数一致

\- 异常数据是否全部输出错误明细，未被静默丢弃



\## 2. 核对公式

\- 批次对账：`total\_rows = success\_rows + failed\_rows`

\- 全局对账：`SUM(total\_rows) = SUM(success\_rows) + SUM(failed\_rows)`

\- 入库一致性：成功导入数量与候选人表中新增有效记录数量一致



\## 3. 测试数据与结果



\### 3.1 手工样例 `data/mock\_candidates.csv`

\- 总行数：8

\- 成功行数：2

\- 失败行数：6

\- 对账结果：`8 = 2 + 6`，`reconciled = true`

\- 失败原因覆盖：

&#x20; - 姓名为空

&#x20; - 手机号格式不正确

&#x20; - 手机号已存在（重复）

&#x20; - 邮箱格式不正确

&#x20; - 工作年限为负数

&#x20; - 技能为空

&#x20; - 工作年限非整数



\### 3.2 自动化用例 `auto\_test.csv`

\- 总行数：5

\- 成功行数：2

\- 失败行数：3

\- 对账结果：`5 = 2 + 3`，`reconciled = true`

\- 失败原因：姓名不能为空、手机号已存在、手机号格式不正确



\## 4. SQL 核对方式

```sql

\-- 批次汇总

SELECT

&#x20; SUM(total\_rows) AS total,

&#x20; SUM(success\_rows) AS success,

&#x20; SUM(failed\_rows) AS failed

FROM import\_batches;



\-- 候选人明细数量

SELECT COUNT(\*) FROM candidates;

