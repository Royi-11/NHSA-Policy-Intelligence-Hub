# NHSA Policy Intelligence Hub V1.0

## 本地启动

```bash
pip install -r requirements.txt
streamlit run app.py
```

打开终端显示的本地地址（通常为 http://localhost:8501）。

## 功能
- 手动检查国家医保局政策法规列表
- SQLite 去重存储
- 标题关键词规则分类、搜索筛选、CSV 导入导出
- 原文链接追溯

## 限制
- 官方网站可能使用 JavaScript 动态加载，简单 HTML 抓取可能无法提取实际政策；请核对结果，并使用 CSV 兜底导入。
- 目前不含后台定时任务、AI 摘要、政策全文/PDF 解析或 Copilot 集成。
- 不应在未经 IT/合规审查的情况下部署到企业生产环境。

## 下一步
1. 核验官网政策列表数据接口或合规订阅方式。
2. 接入经过批准的采集任务和失败告警。
3. 增加全文、发布日期和附件解析，以及人工复核状态。
4. 将数据同步至 SharePoint/Dataverse，供 Copilot Agent 使用。
