\# 测试用例



\## 测试范围

覆盖登录鉴权、角色权限、岗位管理、CSV 导入校验、数据对账、智能匹配、审计日志。



| 编号 | 模块 | 标题 | 前置条件 | 操作步骤/测试数据 | 预期结果 | 优先级 | 自动化覆盖 |

|---|---|---|---|---|---|---|---|

| TC-001 | 健康检查 | health 接口正常 | 服务已启动 | GET /health | 200，status=ok | P0 | test\_health |

| TC-002 | 登录 | HR 正常登录 | 服务已启动 | POST /api/auth/login，hr/hr123 | 200，返回 token 和 role=hr | P0 | test\_login\_success |

| TC-003 | 登录 | 密码错误登录 | 服务已启动 | POST /api/auth/login，hr/wrong | 401，提示用户名或密码错误 | P1 | test\_login\_wrong\_password |

| TC-004 | 鉴权 | 未带 token 访问岗位列表 | 服务已启动 | GET /api/jobs 无 Authorization | 401 | P0 | test\_jobs\_without\_token\_401 |

| TC-005 | 鉴权 | 伪造 token 访问岗位列表 | 服务已启动 | Authorization: Bearer fake-token | 401 | P1 | test\_jobs\_with\_invalid\_token\_401 |

| TC-006 | 权限 | 面试官创建岗位越权 | interviewer 已登录 | POST /api/jobs，合法岗位数据 | 403，提示无权限 | P0 | test\_interviewer\_create\_job\_403 |

| TC-007 | 权限 | 面试官查看审计日志越权 | interviewer 已登录 | GET /api/audit-logs | 403 | P1 | test\_interviewer\_audit\_logs\_403 |

| TC-008 | 权限 | HR 查看审计日志 | hr 已登录 | GET /api/audit-logs | 200，返回列表 | P1 | test\_hr\_audit\_logs\_200 |

| TC-009 | 岗位 | 创建岗位标题为空 | hr 已登录 | POST /api/jobs，title 为空格，skills=Python | 400，提示岗位名称不能为空 | P1 | test\_create\_job\_empty\_title\_400 |

| TC-010 | 导入 | CSV 正常与异常混合导入对账 | hr 已登录 | 上传 5 行 CSV：2 行合法、空姓名、重复手机号、错误手机号各 1 行 | 200，total=5，success=2，failed=3，reconciled=true，错误原因对应正确 | P0 | test\_import\_csv\_and\_reconcile |

| TC-011 | 导入 | CSV 表头缺失 | hr 已登录 | 上传仅含 name,phone 表头的 CSV | 400，提示表头必须包含指定字段 | P1 | test\_import\_bad\_header\_400 |

| TC-012 | 导入 | 面试官导入候选人越权 | interviewer 已登录 | POST /api/candidates/import | 403 | P1 | test\_interviewer\_import\_403 |

| TC-013 | 对账 | 统计接口导入批次对账 | 已执行过导入 | GET /api/stats/summary | 200，total\_rows = success\_rows + failed\_rows，reconciled=true | P0 | test\_stats\_reconciled |

| TC-014 | 匹配 | 匹配不存在岗位/候选人 | hr 已登录 | POST /api/matches/999999/999999 | 404，提示岗位或候选人不存在 | P1 | test\_match\_404 |

| TC-015 | 匹配 | 正常匹配与重复匹配幂等 | hr 已登录，存在岗位和候选人 | 岗位要求 Python,SQL,测试，min\_years=0；候选人 Python,SQL，2 年；调用匹配两次 | 第一次 200，score=76，level=中匹配，reason 含 python；第二次仍 200，匹配表同一岗位候选人仅 1 条 | P0 | test\_match\_flow\_and\_score |

| TC-016 | 权限 | 面试官执行匹配越权 | interviewer 已登录 | POST /api/matches/1/1 | 403 | P1 | test\_interviewer\_match\_403 |



\## 执行结果

\- 自动化执行：`pytest`

\- 结果：16 passed，0 failed

\- 报告：`report.html`

