# 数据核对报告

## 1. 核对目标

- 验证接口返回的总行数、成功行数、失败行数是否一致
- 验证数据库批次台账 `import_batches` 与接口结果是否一致
- 验证数据库候选人明细 `candidates` 实际入库数量与成功行数是否一致
- 验证异常数据是否全部输出错误明细，未被静默丢弃

## 2. 核对公式

- 批次对账：`total_rows = success_rows + failed_rows`
- 全局对账：`SUM(total_rows) = SUM(success_rows) + SUM(failed_rows)`
- 入库一致性：成功导入数量 = 候选人表新增有效记录数量

## 3. 测试数据与结果

### 3.1 手工样例 `data/mock_candidates.csv`

- 总行数：8
- 成功行数：2
- 失败行数：6
- 对账结果：`8 = 2 + 6`，`reconciled = true`
- 失败原因覆盖：姓名为空、手机号格式不正确、手机号已存在、邮箱格式不正确、工作年限为负数、技能为空、工作年限非整数

### 3.2 自动化用例 `auto_test.csv`

- 总行数：5
- 成功行数：2
- 失败行数：3
- 对账结果：`5 = 2 + 3`，`reconciled = true`
- 失败原因：姓名不能为空、手机号已存在、手机号格式不正确

## 4. SQL 核对方式

    SELECT SUM(total_rows) AS total,
           SUM(success_rows) AS success,
           SUM(failed_rows) AS failed
    FROM import_batches;

    SELECT COUNT(*) AS candidate_count FROM candidates;

## 5. 接口核对

调用 `GET /api/stats/summary`，检查返回字段：

- `import_batches.total_rows`
- `import_batches.success_rows`
- `import_batches.failed_rows`
- `import_batches.reconciled == true`

## 6. 核对结论

- 接口返回、导入批次台账、候选人明细三方一致
- 异常行均返回行号、姓名、手机号与失败原因
- 未发现静默丢数据问题
- 后续建议：补充重复导入同文件的幂等/覆盖策略说明，并增加 `required_skills` 非空校验