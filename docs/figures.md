[← iManuScript](../README.md) &nbsp; / &nbsp; 子技能指南

# 实验结果绘图

[`$imanuscript-figures`](../imanuscript/skills/imanuscript-figures/SKILL.md) &nbsp; · &nbsp; [选图指南](../imanuscript/skills/imanuscript-figures/references/figure-design.md) &nbsp; · &nbsp; [参数手册](../imanuscript/skills/imanuscript-figures/references/plotting.md)

## 示例图件

给出 CSV 或 Excel 实验记录，`$imanuscript-figures` 可以绘制折线图、分组柱状图、散点图、箱线图、热图和多面板图。每张图都保留可编辑的坐标范围、刻度与系列顺序，便于补充实验后重新出图。

<p align="center">
  <img src="scheduling.png" width="820" alt="三种调度策略的平均拖期和求解耗时随设备利用率的变化，左右面板共享图例">
</p>

**调度质量与计算成本。** 左图比较工件的平均拖期，右图比较生成排程所需的时间。示例使用合成数据，每组包含五次模拟运行，误差线表示均值上下各一个样本标准差。

<p align="center">
  <a href="../imanuscript/skills/imanuscript-figures/assets/synthetic-scheduling.csv">查看数据</a> &nbsp;·&nbsp;
  <a href="../imanuscript/skills/imanuscript-figures/assets/demo.json">双栏配置</a> &nbsp;·&nbsp;
  <a href="scheduling-zh.png">中英混排</a> &nbsp;·&nbsp;
  <a href="../imanuscript/skills/imanuscript-figures/assets/demo-zh.json">单栏配置</a>
</p>

## 快速开始

在项目根目录打开 Codex，使用 `$imanuscript` 选择子技能，或直接输入下面的请求。

> 用 `$imanuscript-figures` 读取 `results.xlsx`，按设备利用率比较三种调度策略。左图画平均拖期，右图画求解耗时。按独立运行计算均值和样本标准差，导出 PDF、PNG 和英文图注。

本地绘图需要 Python 3.10+、Times New Roman 和[绘图依赖](../imanuscript/skills/imanuscript-figures/scripts/requirements.txt)。含中文的图还需安装宋体。macOS 可用宋体简常规体。

<details>
<summary><strong>在终端复现示例</strong> · macOS / Linux</summary>

在仓库根目录执行以下命令。输出保存在 `figures/` 目录。

```sh
python3 -m venv .venv
source .venv/bin/activate
skill=imanuscript/skills/imanuscript-figures
python -m pip install -r "$skill/scripts/requirements.txt"
python "$skill/scripts/plot_results.py" "$skill/assets/demo.json" -o figures/scheduling
python "$skill/scripts/plot_results.py" "$skill/assets/demo-zh.json" -o figures/scheduling-zh
```

要改画自己的数据，复制示例 JSON，将 `data` 改成相对于该配置文件的数据路径，再修改列名和轴参数。重绘时可更换输出前缀，确认覆盖已有文件后再使用 `--force`。

</details>

## 统一全篇的配色与图例

每个系列绑定一种颜色、线型、点形和填充纹理。彩色图可以按颜色辨认，黑白打印时仍能按线型、标记和纹理区分。

<p align="center">
  <img src="series.png" width="820" alt="六组样式依次为深蓝实线圆点、赭橙虚线方块、青绿点划线上三角、紫色点线菱形、金棕长虚线下三角、蓝灰长短线十字">
</p>

把下面两项放在每张图的 JSON 顶层，与 `panels` 并列。

```json
{
  "series_order": [
    "Dispatch rule",
    "Local search",
    "Rolling horizon"
  ],
  "legend_cols": 3
}
```

即使第二张图只展示后两种方法，`Local search` 仍用橙色虚线和方块，`Rolling horizon` 仍用青绿色点划线和三角。图例自动省略未出现的方法。

| 项目 | 默认规范 |
| --- | --- |
| 文字 | 全图 9 pt，中文用宋体，英文和数字用 Times New Roman |
| 数据线与标记 | 线宽 1.25 pt，标记大小 4.5 pt，误差线宽 0.8 pt |
| 图例 | 全图共享，底部居中，无边框。默认最多三列，超宽时自动换行 |
| 坐标轴 | 四边框 0.75 pt，每个面板单独设置 `xlim`、`xticks`、`ylim`、`yticks` |
| 导出 | 矢量 PDF 和 600 dpi PNG，可选 SVG、TIFF。紧密裁切，外边距 0.001 英寸 |

[绘图脚本](../imanuscript/skills/imanuscript-figures/scripts/plot_results.py) · [全部配置与误差定义](../imanuscript/skills/imanuscript-figures/references/plotting.md)
