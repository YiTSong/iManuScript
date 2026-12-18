# iManuScript V0.1

面向智能制造 SCI 论文的模块化 Codex 技能集。首个子技能支持将 CSV 或 Excel 实验数据绘制成折线图、分组柱状图、散点图、箱线图、热图和多面板图。

## 使用

克隆仓库后，在项目根目录打开 Codex。通过 [`$imanuscript`](imanuscript/SKILL.md) 选择技能，或直接调用 [`$imanuscript-figures`](imanuscript/skills/imanuscript-figures/SKILL.md)。

> 用 $imanuscript-figures 读取调度实验表，按设备利用率比较不同算法的平均拖期与求解耗时。用两个子图展示，导出 PDF、PNG 和英文图注。

## 绘图规范

- 图内文字均为 9 pt。中文用宋体，英文和数字用 Times New Roman。
- 四周边框均为 0.75 pt。每个面板显式设置 X、Y 轴范围和刻度。
- 导出使用 `bbox_inches="tight"` 和 `pad_inches=0.001`，默认生成矢量 PDF 和 600 dpi PNG。

本地绘图使用 Python 3.10+，需安装对应字体和[绘图依赖](imanuscript/skills/imanuscript-figures/scripts/requirements.txt)。详见[绘图配置](imanuscript/skills/imanuscript-figures/references/plotting.md)与[选图指南](imanuscript/skills/imanuscript-figures/references/figure-design.md)。内置 CSV 为演示用的合成数据。
