# 用本地脚本绘制论文插图

所有命令以本子技能目录为基准。实际使用时为脚本和输出指定可解析的路径。先在现有 Python 3.10+ 环境中检查 `import matplotlib, pandas, numpy`。Excel 另需 openpyxl。默认解释器缺包时检查已有的 Python 或 Conda 环境。需要新环境时，在项目虚拟环境中使用[依赖清单](../scripts/requirements.txt)。

## 运行

```sh
python3 scripts/plot_results.py /path/to/figure.json -o /path/to/figures/fig03
```

`-o` 是无扩展名的输出前缀。任一目标已经存在时会停止。仅在更新自己生成的图或用户同意覆盖时加 `--force`。如需独立复现，将脚本、依赖清单、配置和必要的预处理代码随图一起留在项目中。数据路径相对 JSON 解析，使用相对路径便于移动文件。不要把敏感数据打包进拟投稿材料。

可用[英文双面板配置](../assets/demo.json)、[中英混排单栏配置](../assets/demo-zh.json)和[合成调度数据](../assets/synthetic-scheduling.csv)做自检。示例含三种策略、五档负载，每种组合五次模拟重复。仅供演示，不得作为论文实验结论。

```sh
python3 scripts/plot_results.py assets/demo.json -o /tmp/imanuscript-demo/figure
```

## 配置

输入为 UTF-8 CSV 或 XLSX 长表，首行是唯一列名。每行对应一条观测或一条已汇总结果。只选指标有关的列，数值和单位分开。宽表先写可重跑的转换代码并保留分组和重复编号。不要把独立工作表或合并单元格直接当作重复实验。

例如，数据列为 `measured_um,predicted_um,condition`，以下配置生成实测与预测等比例散点图。

```json
{
  "data": "measurements.xlsx",
  "sheet": "Test",
  "width_mm": 89,
  "height_mm": 80,
  "formats": ["pdf", "png"],
  "dpi": 600,
  "panels": [
    {
      "kind": "scatter",
      "x": "measured_um",
      "y": "predicted_um",
      "series": "condition",
      "xlabel": "Measured wear (µm)",
      "ylabel": "Predicted wear (µm)",
      "xlim": [0, 100],
      "xticks": [0, 20, 40, 60, 80, 100],
      "ylim": [0, 100],
      "yticks": [0, 20, 40, 60, 80, 100],
      "diagonal": true
    }
  ]
}
```

| 全图字段 | 用法 |
| --- | --- |
| `data`、`sheet` | 本地路径，XLSX 工作表名称或从 0 开始的序号，默认首表。面板内可以分别覆盖 |
| `panels`、`columns` | 按行排布的面板列表，默认最多两列。多面板自动标 (a)、(b) 等 |
| `width_mm`、`height_mm` | 裁切前画布尺寸。单列默认宽 89 mm，多列 180 mm。高度随行数调整 |
| `dpi`、`formats` | 默认 600，默认输出 pdf 和 png。可选 svg 和 tiff。SVG 保留文字，查看端需有相应字体 |
| `font`、`font_zh` | 仅需覆盖默认字体时使用。默认 Times New Roman 与宋体（SimSun 或 Songti SC 常规体）。请在本机检查实际字体 |
| `legend_cols` | 共享图例的列数。长图例减小列数或换行，保留 9 pt 字号 |

每个面板需给 `kind`、`x`、`y`、`xlabel`、`ylabel` 和下述四个轴参数。`x` 和 `y` 对应数据列名，轴名写清物理量和单位。可选 `title` 为面板短标题，`where` 为列名与精确取值组成的筛选对象，如 `{"split":"test"}`。多个条件取交集。数值不会自动换算。

## 修改坐标轴与导出规范

按数据为每个面板填写 `xlim`、`xticks`、`ylim`、`yticks`，四项集中放置，用户可以直接编辑。刻度位置为递增数列，全部落在边界内。上下限要包住图中数据和误差，并留出点形空间。示例中的值仅演示格式。

- 折线或散点用真实数值。例如 `"xlim": [45, 95], "xticks": [50, 60, 70, 80, 90]`。实测与预测等值图将两轴的范围和刻度设为完全相同。
- 柱形图和箱线图以 0 为首个类别的位置。三个类别时用 `"xlim": [-0.5, 2.5], "xticks": [0, 1, 2]`。纵轴仍按真实值，柱形图须覆盖零。
- 热图两轴均为类别索引。三行两列时用 `"xlim": [-0.5, 1.5], "xticks": [0, 1], "ylim": [2.5, -0.5], "yticks": [0, 1, 2]`。首行在上方。
- 类别文字默认取自原表，可用 `xticklabels` 或 `yticklabels` 逐项提供替代文字，须与刻度一一对应。更换标签不改变数据顺序。

统一样式常量位于脚本开头。文字 9 pt，四边框 0.75 pt。各格式均用 `bbox_inches="tight", pad_inches=0.001` 导出。0.001 的单位是英寸。PDF 成图宽度按页面宽度（pt）乘以 25.4 再除以 72 核算。PNG 按像素宽度乘以 25.4 再除以 dpi 核算。

## 图型和字段

| kind | 数据与可选字段 |
| --- | --- |
| `line` | 数值横轴按真实间距排序连接。缺测处需要断线时改用专门代码 |
| `bar` | 横轴为类别，按首次出现顺序。每个系列的类别需完整，纵轴包含零 |
| `scatter` | 每行一个点。实测与预测单位一致时可设 `diagonal: true`，使用等比例坐标，画 y = x |
| `box` | 每类原始样本。中线为中位数，箱体为第 25 至 75 百分位，须延至四分位距 1.5 倍界限内的最远观测，保留离群点 |
| `heatmap` | x 为列类别，y 为行类别。另需 `value` 数值列、`value_label` 色标名。可设 `vmin`、`vmax`、`decimals`。每格恰好一个值，行列分别按出现顺序，最多 12 × 12 时标数字。计数用 0 位小数。脚本不做归一化 |

除热图外均可用 `series` 指定分组列，图例按首次出现的标签分配颜色。全图最多六个标签，更多时宜分图。

## 折线和柱形的误差定义

- `summary: "raw"` 为默认值，每系列每个 x 只有一行。已有对称误差半宽时，同时提供 `"yerr": "sd_column", "error_label": "sample SD"`。这里的 `error_label` 是给图注作者的记录，脚本不把它绘入图内。不要将区间端点填作半宽。
- `summary: "mean"` 或 `"mean_sd"` 均需指定 `"replicate": "run_id"`。前者只画算术均值，后者画均值 ± 一个样本标准差（分母 n−1）。同一系列同一 x 的重复 ID 必须唯一，计算标准差至少两次独立重复。编号唯一并不能证明独立性。
- 先确认工况和分层符合研究问题。若同一张表还有多机台、多拆分、多种实验预算，先筛选、分面或按研究设计另行汇总。面板样本数不一致时按实际各组说明，避免把范围当成统一样本量。
