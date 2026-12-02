# 图表说明

此目录中的三张 PNG 和 `monthly_summary.csv` 均由 `examples/demo_scores.csv` 生成。分数、日期和推荐标签都是人工编造的教学数据，**不是 Steam 用户评测的统计结果**。

复现命令：

```powershell
python plot_results.py --input examples/demo_scores.csv --output examples/figures
```

真实数据生成的图表默认写入 `outputs/private/`，不会随 Git 提交。检查样本范围、有效记录数和图注后，才选择是否将汇总图复制到公开文档。
