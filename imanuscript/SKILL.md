---
name: imanuscript
description: >-
  iManuScript 是智能制造 SCI 论文的模块化技能入口。用户点名 iManuScript 或希望选择论文子技能时使用。
  当前提供实验结果绘图。直接绘图请求可用 imanuscript-figures。
---

# iManuScript

按用户要交付的论文内容选择子技能。用户直接提出任务时执行相应子技能，不要求用户先选菜单。

| 已开放的子技能 | 适用请求 | 入口 |
| --- | --- | --- |
| 实验结果绘图 · `$imanuscript-figures` | 从数据作图、重绘论文结果图、组合子图、检查统计表达和导出投稿文件 | [绘图指引](skills/imanuscript-figures/SKILL.md) |

读取对应的 `SKILL.md`，以该子技能目录为基准解析它的资源路径。沿用用户已有的数据、术语、语言、目标期刊与文件格式。只读取此次任务所需的材料。未开设专门子技能的任务按普通请求处理，勿声称已调用尚不存在的模块。
