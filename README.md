# Stardew Valley Steam 评论：从 API 采集到情感图表

这是一个可复现的学习项目：从 Steam 官方评论 API 分页取得《星露谷物语》简体中文评测，清洗并去重，用 SnowNLP 计算文本情感分，再制作描述性图表。仓库只保存代码、方法说明和**人工编造的演示分数**。真实评论、逐条分数和本机运行结果由 `.gitignore` 排除。

> **项目状态：基础流程和离线测试已完成；在线采集与真实评论上的人工验证尚未完成。** 仓库内的示例图使用虚构分数，不能当作实际研究结论。

## 这个项目展示什么

- **采集过程**：使用 Steam 当前的 `GetAppReviews` 接口，按创建时间和游标分页；保存原始响应、低频请求、处理中断与限流。
- **分析过程**：说明样本筛选、去重和清洗规则；以 SnowNLP 为基线，明确长评论分段是项目自定规则。
- **验证过程**：抽取本机评论供人工标注；比较整条评分与分段评分，分别保留开发样本和检验样本。
- **结果展示**：生成情感分布、推荐标签对比和月度均分图，并说明图表能回答什么、不能回答什么。

![虚构数据生成的情感分布示例](examples/figures/01_sentiment_distribution.png)

上图只展示输出格式，数据完全虚构。其余[示例图](examples/figures/)也使用同一份虚构数据。

## 流程

`Steam API → data/raw/page_*.json → data/processed/review_scores.csv → outputs/private/*.png`

1. 安装 Python 3.9+，在项目根目录运行 `python -m pip install -r requirements.txt`。
2. 小规模试抓：`python collect_reviews.py --max-pages 2 --since 2026-01-01`。每页原始响应只写入本机 `data/raw/`。核对两页的 ID 和游标，再逐步提高 `--max-pages`。同一目录会复用已保存页；改变采集条件时换一个 `--output` 目录。
3. 清洗与评分：`python analyze_reviews.py --since 2026-01-01`。
4. 从本机结果作图：`python plot_results.py`。图表和月度汇总默认放在 `outputs/private/`。发布前自行检查样本量、时间范围和标注；需要公开的**汇总图**可挑选复制到 `docs/figures/`，原始数据继续留在本机。

只想看图表格式，可运行：

```powershell
python plot_results.py --input examples/demo_scores.csv --output examples/figures
```

`examples/demo_scores.csv` 的数字完全虚构，生成的图不能用于说明真实玩家情感。

不联网检查从 JSON 到评分的流程，可运行：

```powershell
python analyze_reviews.py --input examples/api_fixture --output data/processed/demo_check.csv
```

`examples/api_fixture/` 是手写的模拟 API 响应，并非实际 Steam 评论。

离线检查：`python -m unittest discover -s tests -v`。测试覆盖游标传递、模拟响应评分及短评论的标准 SnowNLP 调用。

想进一步验证并改进情感方法，可按 [人工核查与对照计划](docs/improvement-plan.md) 生成本机标注表，比较整条评分和分段评分。标注表含评论原文，不能上传。

## 输出解释

- `sentiment_score` 是 SnowNLP 对文本的评分，范围为 0–1；越高通常表示模型判断越积极。它**不是模型准确率**，也不是 Steam 玩家给出的分数。
- `recommended` 是评测作者在 Steam 选择的“推荐／不推荐”。按它分组可以检查文本评分与平台标签是否一致；两者不一致需要读原文，不能自动判为错误。
- 三张图分别是情感分布、推荐组间分数、按发评月份的平均分。月度均分受样本组成和评论数量影响，不表示产品质量随时间变化。
- `quality_summary.json` 记录去重、非简中、空正文、时间窗口过滤等数量。分析前先看它。

## 数据与复现边界

官方接口使用 `input_json`、`languages=["schinese"]`、Recent 排序和返回的 `cursor` 翻页。默认每次最多抓两页，低频串行请求；遇到 429 会参考 `Retry-After`，达到重试上限就停止。API 规则和响应字段可能变化，运行时以 [Steamworks 官方文档](https://partner.steamgames.com/doc/webapi/IUserReviewsService) 为准。

线上评论会新增、修改或删除，所以重新采集不保证得到完全相同的结果。本仓库不保存真实评论，外部读者可自行采集当前公开样本。不要把 `data/`、`outputs/private/` 或含真实评论的文件强制加入 Git。运行前可用 `git status --short` 核对待上传文件。

若需打包公开文件，运行 `python package_public.py`。打包脚本使用明确的文件白名单，只包含代码、文档、测试与虚构示例；`data/` 和 `outputs/private/` 不会进入压缩包。

方法选择与人工核查见 [docs/method.md](docs/method.md)；[SnowNLP 的逐步计算说明](docs/how-snownlp-works.md)解释模型内部做了什么；当前项目自定规则见 [docs/project-rules.md](docs/project-rules.md)；各参数的研究含义见 [docs/parameters.md](docs/parameters.md)。
