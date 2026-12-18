\# HR-Lite 智能招聘与数据核对平台



\## 项目简介

面向 HR 招聘场景的轻量级 Web 原型，支持岗位管理、候选人 CSV 导入校验、AI 规则匹配打分、数据对账、台账查询与审计日志，并配套 pytest 接口自动化测试。



\## 技术栈

\- FastAPI + SQLite + 原生 HTML/JS

\- pytest + requests + pytest-html



\## 项目结构

```text

hr-lite/

├── app/

│   ├── \_\_init\_\_.py

│   ├── database.py

│   └── main.py

├── static/

│   └── index.html

├── tests/

│   ├── conftest.py

│   ├── test\_auth\_permission.py

│   └── test\_jobs\_import\_match.py

├── docs/

│   ├── requirements.md

│   ├── test-cases.md

│   ├── bug-report.md

│   └── data-check-report.md

├── data/

│   └── mock\_candidates.csv

├── pytest.ini

├── requirements.txt

└── README.md

