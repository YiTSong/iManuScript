"""Render manufacturing experiments from a JSON recipe and tidy CSV/XLSX data."""
import argparse
import json
import math
import re
from pathlib import Path
import tempfile
from typing import NamedTuple
import warnings

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import font_manager, pyplot as plt
from matplotlib.artist import Artist
from matplotlib.legend_handler import HandlerTuple
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

# Shared manuscript style. Limits and tick positions are set per panel in JSON.
FONT_PT = 9
ENGLISH_FONT = "Times New Roman"
CHINESE_FONTS = ("SimSun", "Songti SC", "STSong")
BORDER_PT = 0.75
PAD_INCHES = 0.001

LINE_PT = 1.25
MARKER_PT = 4.5
INK = "#273B4A"
REFERENCE = "#657583"
ERROR_STYLE = dict(elinewidth=0.8, capthick=0.8, capsize=2.5, ecolor=INK)


class SeriesStyle(NamedTuple):
    color: str
    line: str | tuple
    marker: str
    hatch: str


# One row per method, reused by every panel and its legend.
SERIES = (
    SeriesStyle("#1B527D", "-", "o", ""),
    SeriesStyle("#C25326", "--", "s", "///"),
    SeriesStyle("#008273", "-.", "^", "..."),
    SeriesStyle("#895494", ":", "D", "xx"),
    SeriesStyle("#AC7611", (0, (7, 2)), "v", "\\\\"),
    SeriesStyle("#526475", (0, (5, 1.6, 2, 1.6)), "P", "++"),
)
KINDS = {"line", "bar", "scatter", "box", "heatmap"}
ROOT_KEYS = {"data", "sheet", "width_mm", "height_mm", "dpi", "formats", "panels",
             "font", "font_zh", "columns", "legend_cols", "series_order"}
BASE_KEYS = {"kind", "data", "sheet", "where", "x", "y", "xlabel", "ylabel", "title",
             "xlim", "ylim", "xticks", "yticks", "xticklabels", "yticklabels"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_keys(obj, allowed):
    extra = set(obj) - allowed
    check(not extra, f"无法识别的配置项 {sorted(extra)}")


def read_data(base, cfg, panel):
    name = panel.get("data", cfg.get("data"))
    check(name, "缺少 data 文件路径")
    path = (base / name).resolve()
    options = dict(header=None, dtype=str, keep_default_na=False)
    if path.suffix.lower() == ".csv":
        table = pd.read_csv(path, encoding="utf-8-sig", **options)
    elif path.suffix.lower() == ".xlsx":
        sheet = panel.get("sheet", cfg.get("sheet", 0))
        table = pd.read_excel(path, sheet_name=sheet, engine="openpyxl", **options)
    else:
        raise ValueError("data 仅支持本地 .csv 与 .xlsx")
    check(len(table) >= 2, "需要表头及数据行")
    headers = table.iloc[0].str.strip()
    check(headers.ne("").all() and headers.is_unique, "列名为空或重复")
    df = table.iloc[1:].copy()
    df.columns = headers.tolist()
    for key, val in panel.get("where", {}).items():
        df = df.loc[df[key] == str(val)]
    check(len(df), "筛选后没有数据")
    return df


def prepare(df, p):
    kind, x, y = p["kind"], p["x"], p["y"]
    check(kind in KINDS, f"未知图型 {kind}")
    fields = {"x", "y"}
    numeric = {y}
    if kind == "heatmap":
        check_keys(p, BASE_KEYS | {"value", "value_label", "vmin", "vmax", "decimals"})
        fields.add("value")
        numeric = {p["value"]}
    else:
        allowed = BASE_KEYS | {"series"}
        fields.add("series")
        if kind in ("line", "scatter"):
            numeric.add(x)
        if kind == "scatter":
            allowed.add("diagonal")
        if kind in ("line", "bar"):
            allowed |= {"summary", "replicate", "yerr", "error_label"}
            fields |= {"replicate", "yerr"}
            if "yerr" in p:
                numeric.add(p["yerr"])
        check_keys(p, allowed)
    cols = [p[key] for key in fields if key in p]
    check("_err_" not in cols, "请勿使用内部保留的列名 _err_")
    check(len(set(cols)) == len(cols), "数据列角色重复，请检查 x、y、分组和误差列")
    df = df[cols].copy()
    for col in cols:
        check(df[col].str.strip().ne("").all(), f"{col} 存在空值")
        if col in numeric:
            df[col] = pd.to_numeric(df[col], errors="raise").astype(float)
            check(np.isfinite(df[col]).all(), f"{col} 包含非有限值")
    if kind not in ("line", "bar"):
        return df

    mode = p.get("summary", "raw")
    check(mode in ("raw", "mean", "mean_sd"), "summary 仅支持 raw、mean、mean_sd")
    keys = ([p["series"]] if "series" in p else []) + [x]
    if mode == "raw":
        check("replicate" not in p, "raw 模式不汇总重复实验")
        check(not df.duplicated(keys).any(), "同组 x 重复，请指定汇总方式或检查输入")
        check(("error_label" in p) == ("yerr" in p), "请同时指定 yerr 和 error_label")
        if "yerr" in p:
            check(p["error_label"].strip() and (df[p["yerr"]] >= 0).all(),
                  "误差半宽须非负且需给出定义")
            df["_err_"] = df[p["yerr"]]
        return df

    check("replicate" in p and "yerr" not in p and "error_label" not in p,
          "汇总模式需提供 replicate 列，不能再指定误差列")
    check(not df.duplicated(keys + [p["replicate"]]).any(), "同一实验条件下重复 ID 不唯一")
    stats = df.groupby(keys, sort=False)[y].agg(["mean", "std", "size"])
    n_min, n_max = stats["size"].min(), stats["size"].max()
    counts = str(n_min) if n_min == n_max else f"{n_min}–{n_max}"
    print(f"{y}  每组重复数 n={counts}，汇总方式 {mode}")
    if mode == "mean_sd":
        check(n_min >= 2, "样本标准差要求每组至少有两次独立重复")
    result = stats["mean"].rename(y).reset_index()
    if mode == "mean_sd":
        result["_err_"] = stats["std"].to_numpy()
    check(np.isfinite(result.select_dtypes("number")).all().all(), "汇总值不是有限数值")
    return result


def draw_heatmap(ax, df, p):
    x, y = p["x"], p["y"]
    check(not df.duplicated([x, y]).any(), "热图坐标重复")
    grid = df.pivot(index=y, columns=x, values=p["value"]).reindex(
        index=df[y].unique(), columns=df[x].unique())
    a = grid.to_numpy()
    check(np.isfinite(a).all(), "热图有缺失单元格，不能当作零处理")
    low, high = p.get("vmin", a.min()), p.get("vmax", a.max())
    check(low <= a.min() <= a.max() <= high and low < high, "请检查热图色阶范围")
    im = ax.pcolormesh(np.arange(a.shape[1]+1)-0.5, np.arange(a.shape[0]+1)-0.5, a,
                       cmap="Blues", vmin=low, vmax=high)
    ax.invert_yaxis()
    if max(a.shape) <= 12:
        decimals = p.get("decimals", 2)
        for (i, j), val in np.ndenumerate(a):
            ink = "white" if im.norm(val) > 0.62 else "#132638"
            ax.text(j, i, f"{val:.{decimals}f}", ha="center", va="center", color=ink, fontsize=FONT_PT)
    bar = ax.figure.colorbar(im, ax=ax, pad=0.025, label=p["value_label"])
    bar.solids.set_rasterized(False)
    bar.outline.set_linewidth(BORDER_PT)


class FrameExtent(Artist):
    """Include the outer half of each frame stroke when cropping to a tight box."""

    def get_window_extent(self, renderer):
        return self.axes.bbox.padded(renderer.points_to_pixels(BORDER_PT / 2))


def configure_axes(ax, p, df):
    """Set ticks before limits. Matplotlib may otherwise expand a user-specified range."""
    kind = p["kind"]
    x, y = df[p["x"]], df[p["y"]]
    categories = {}
    if kind in ("bar", "box", "heatmap"):
        categories["x"] = x.unique()
    if kind == "heatmap":
        categories["y"] = y.unique()
    for axis in ("x", "y"):
        lim, ticks = p[axis + "lim"], p[axis + "ticks"]
        check(len(lim) == 2 and len(ticks) > 0 and np.isfinite([*lim, *ticks]).all(),
              f"{axis} 轴需要两个有限边界和明确的刻度列表")
        lo, hi = sorted(lim)
        descending = kind == "heatmap" and axis == "y"
        check(lo < hi and (lim[0] > lim[1]) == descending, f"{axis} 轴边界方向错误")
        check(np.all(np.diff(ticks) > 0) and lo <= ticks[0] <= ticks[-1] <= hi,
              f"{axis} 轴刻度须递增且位于边界内")
        labels = p.get(axis + "ticklabels")
        if axis in categories:
            names = categories[axis]
            check(all(int(t) == t and 0 <= t < len(names) for t in ticks),
                  f"{axis} 轴类别刻度须为从 0 开始的有效索引")
            if labels is None:
                labels = [names[int(t)] for t in ticks]
            low, high = -0.5, len(names) - 0.5
        elif axis == "x":
            low, high = x.min(), x.max()
        else:
            err = df.get("_err_", 0)
            low, high = (y - err).min(), (y + err).max()
            if kind == "bar":
                low, high = min(0, low), max(0, high)
        check(lo <= low and hi >= high, f"{axis}lim 会遮蔽数据、误差、类别或柱形零基线")
        if axis == "x":
            ax.set_xticks(ticks, labels=labels)
            ax.set_xlim(lim)
        else:
            ax.set_yticks(ticks, labels=labels)
            ax.set_ylim(lim)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(BORDER_PT)
    frame = FrameExtent()
    frame.set_clip_on(False)
    ax.add_artist(frame)


def series_styles(cfg, frames):
    observed = dict.fromkeys(
        label for panel, df in zip(cfg["panels"], frames) if "series" in panel
        for label in df[panel["series"]].unique())
    order = cfg.get("series_order", list(observed))
    if "series_order" in cfg:
        check(isinstance(order, list) and order and
              all(isinstance(name, str) and name.strip() for name in order),
              "series_order 需要非空的系列名称列表")
        check(len(set(order)) == len(order), "series_order 中的系列名不能重复")
        missing = observed.keys() - set(order)
        check(not missing, f"series_order 未包含以下系列 {sorted(missing)}")
    check(len(order) <= len(SERIES), "系列多于六个，请分图或分面后单独配置")
    return {name: SERIES[i] for i, name in enumerate(order) if name in observed}


def draw_panel(ax, df, p, styles, handles):
    kind, x, y = p["kind"], p["x"], p["y"]
    ax.set(xlabel=p["xlabel"], ylabel=p["ylabel"])
    if kind == "heatmap":
        draw_heatmap(ax, df, p)
        configure_axes(ax, p, df)
        return
    ax.grid(axis="y", color="#DCE2E6", lw=0.5)
    ax.set_axisbelow(True)
    if kind in ("bar", "box"):
        categories = df[x].unique()
        ticks = np.arange(len(categories))
    if "series" in p:
        grouped = df.groupby(p["series"], sort=False)
        groups = [(name, grouped.get_group(name)) for name in styles if name in grouped.groups]
    else:
        groups = [(None, df)]
    width = 0.76 / len(groups)
    for j, (name, group) in enumerate(groups):
        color, line, marker, hatch = styles[name] if name is not None else SERIES[0]
        if kind == "line":
            group = group.sort_values(x)
            check(len(group) >= 2, "折线每组至少需要两个 x 值")
            handle = ax.errorbar(group[x], group[y], yerr=group.get("_err_"), color=color,
                                 marker=marker, ms=MARKER_PT, mec="white", mew=BORDER_PT,
                                 lw=LINE_PT, linestyle=line, **ERROR_STYLE)[0]
        elif kind == "scatter":
            handle = ax.scatter(group[x], group[y], s=MARKER_PT**2, facecolor=color,
                                linewidth=BORDER_PT, edgecolor="white", marker=marker)
        else:
            check(set(group[x]) == set(categories), "各系列类别不完整，请检查缺失值或改用分面")
            pos = ticks + width * (j - (len(groups)-1)/2)
            fill = dict(facecolor=color, edgecolor="white", hatch=hatch, linewidth=BORDER_PT)
            handle = Patch(**fill)
            if kind == "bar":
                g = group.set_index(x).loc[categories]
                ax.bar(pos, g[y], width=width * 0.92, yerr=g.get("_err_"), **fill,
                       error_kw=ERROR_STYLE.copy())
            else:
                values = [group.loc[group[x] == cat, y] for cat in categories]
                check(min(map(len, values)) >= 2, "箱线图需提供原始观测值")
                ax.boxplot(values, positions=pos, widths=width * 0.82, manage_ticks=False,
                           patch_artist=True, boxprops=fill, medianprops=dict(color="white", lw=1.3),
                           whiskerprops=dict(color=INK, lw=BORDER_PT), capprops=dict(color=INK, lw=BORDER_PT),
                           flierprops=dict(marker=marker, markersize=3, markeredgecolor=color))
        if name is not None:
            handles[name].setdefault(type(handle), handle)

    if kind == "bar" and p["ylim"][0] < 0 < p["ylim"][1]:
        ax.axhline(0, color=INK, lw=BORDER_PT)
    if p.get("diagonal", False):
        check(p["xlim"] == p["ylim"] and p["xticks"] == p["yticks"],
              "等值线模式的 X、Y 范围和刻度应相同")
        ax.plot(p["xlim"], p["ylim"], "--", lw=0.85, color=REFERENCE, zorder=0)
        ax.set_aspect("equal")
    configure_axes(ax, p, df)


def shared_legend(fig, handles, cfg, width_mm):
    """Keep 9 pt type and the actual plotted symbols, including mixed panels."""
    if not handles:
        return
    columns = cfg.get("legend_cols", 3)
    check(type(columns) is int and columns > 0, "legend_cols 应为正整数")
    symbols = [tuple(items.values()) for items in handles.values()]
    compact = width_mm < 110
    length = max(map(len, symbols)) * (1.9 if compact else 2.3)
    for count in range(min(columns, len(handles)), 0, -1):
        legend = fig.legend(symbols, handles.keys(), loc="outside lower center", ncols=count,
                            handler_map={tuple: HandlerTuple(ndivide=None, pad=0.35)},
                            frameon=False, fontsize=FONT_PT, borderpad=0, borderaxespad=0,
                            columnspacing=0.85 if compact else 1.45,
                            handletextpad=0.45 if compact else 0.65, handlelength=length)
        if legend.get_window_extent(fig.canvas.get_renderer()).width <= fig.bbox.width * 0.98:
            return
        legend.remove()
    raise ValueError("单列图例仍超出画布，请缩短标签或增大画布宽度")


def register_regular_songti(folder):
    # Some macOS versions enumerate only face 0 (Black) of the Songti collection.
    manager = font_manager.fontManager
    faces = [f for f in manager.ttflist if f.name == "Songti SC" and Path(f.fname).is_file()]
    if not faces or any(f.weight == 400 for f in faces):
        return
    from fontTools.ttLib import TTCollection
    filename = Path(folder) / "Songti-Regular.ttf"
    with TTCollection(faces[0].fname, lazy=True) as collection:
        for face in collection.fonts:
            if face["name"].getDebugName(6) == "STSongti-SC-Regular":
                face.save(filename)
                manager.addfont(str(filename))
                return
    raise ValueError("未识别到宋体简常规字重，请指定可用的 font_zh")


def style(cfg, has_chinese, temp):
    available = {f.name for f in font_manager.fontManager.ttflist if Path(f.fname).is_file()}
    primary = cfg.get("font", ENGLISH_FONT)
    check(primary in available, f"未找到字体 {primary}，请检查安装的字体")
    families = [primary]
    if has_chinese:
        zh = cfg.get("font_zh") or next((f for f in CHINESE_FONTS if f in available), None)
        check(zh in available, "未找到中文宋体，请检查 SimSun 或 Songti SC")
        if zh == "Songti SC":
            register_regular_songti(temp)
        families.append(zh)
    return {
        "font.family": families, "font.size": FONT_PT, "axes.labelsize": FONT_PT,
        "axes.titlesize": FONT_PT, "axes.titleweight": "normal", "legend.fontsize": FONT_PT,
        "xtick.labelsize": FONT_PT, "ytick.labelsize": FONT_PT, "axes.linewidth": BORDER_PT,
        "axes.spines.top": True, "axes.spines.right": True, "axes.edgecolor": INK,
        "axes.labelcolor": "#152838", "text.color": "#152838",
        "xtick.color": INK, "ytick.color": INK, "xtick.major.width": BORDER_PT,
        "ytick.major.width": BORDER_PT, "hatch.linewidth": 0.5,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "savefig.bbox": None, "savefig.facecolor": "white",
    }


def render(cfg_path, prefix, force):
    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    check_keys(cfg, ROOT_KEYS)
    panels = cfg["panels"]
    n = len(panels)
    cols = cfg.get("columns", min(2, n))
    check(1 <= cols <= n, "请配置面板和有效列数")
    rows = math.ceil(n / cols)
    width = cfg.get("width_mm", 89 if cols == 1 else 180)
    height = cfg.get("height_mm", rows * 72 + 6)
    dpi = cfg.get("dpi", 600)
    check(width > 0 and height > 0 and dpi > 0, "图幅和分辨率须为正值")
    formats = cfg.get("formats", ["pdf", "png"])
    check(isinstance(formats, list) and formats and set(formats) <= {"pdf", "png", "svg", "tiff"}
          and len(set(formats)) == len(formats), "请指定无重复的 pdf、png、svg 或 tiff 格式列表")
    paths = [Path(f"{prefix}.{fmt}") for fmt in formats]
    for path in paths:
        check(force or not path.exists(), f"目标已存在 {path}，请更换前缀或明确使用 --force")
        check(not path.is_dir(), f"目标是目录 {path}")

    frames = []
    for i, panel in enumerate(panels):
        try:
            check(all(k in panel for k in ("xlim", "ylim", "xticks", "yticks")),
                  "请显式设置 xlim、ylim、xticks、yticks")
            frames.append(prepare(read_data(cfg_path.parent, cfg, panel), panel))
        except (KeyError, ValueError) as err:
            raise ValueError(f"面板 {i + 1}，{err}") from err
    cjk = re.compile(r"[一-鿿㐀-䶿　-〿！-｠]")
    has_chinese = bool(cjk.search(str(panels))) or any(
        df[col].str.contains(cjk).any() for df in frames for col in df.select_dtypes(["object", "string"]))
    with tempfile.TemporaryDirectory() as fonts, mpl.rc_context(style(cfg, has_chinese, fonts)), warnings.catch_warnings():
        warnings.filterwarnings("error", message="Glyph .* missing from font")
        warnings.filterwarnings("error", message="constrained_layout not applied.*")
        fig = plt.figure(figsize=(width / 25.4, height / 25.4), layout="constrained")
        try:
            styles = series_styles(cfg, frames)
            handles = {name: {} for name in styles}
            for i, panel in enumerate(panels):
                ax = fig.add_subplot(rows, cols, i + 1)
                title = panel.get("title", "")
                if n > 1:
                    title = f"({chr(97+i)})  {title}".rstrip()
                if title:
                    ax.set_title(title, loc="left", pad=8)
                try:
                    draw_panel(ax, frames[i], panel, styles, handles)
                except (KeyError, ValueError) as err:
                    raise ValueError(f"面板 {i + 1}，{err}") from err
            shared_legend(fig, handles, cfg, width)
            fig.canvas.draw()
            prefix.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=prefix.parent) as temp:
                for path in paths:
                    fig.savefig(Path(temp) / path.name, dpi=dpi,
                                bbox_inches="tight", pad_inches=PAD_INCHES)
                for path in paths:
                    (Path(temp) / path.name).replace(path)
                    print(path)
        finally:
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="JSON recipe; data paths are relative to this file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="output prefix without extension")
    parser.add_argument("--force", action="store_true", help="replace existing outputs")
    args = parser.parse_args()
    try:
        render(args.config, args.output, args.force)
    except (ValueError, KeyError, TypeError, OSError, ImportError, Warning) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
