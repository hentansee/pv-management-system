"""
UI控件模块
包含可复用的自定义控件组件
"""

import os
import shutil

from PySide6.QtCore import Qt, Signal, QSize, QRectF, QRect, QPoint
from PySide6.QtWidgets import (
    QWidget, QListWidget, QAbstractItemView, QTableWidget, QTableWidgetItem,
    QHeaderView,
)
from PySide6.QtGui import (
    QPainter, QColor, QBrush, QPen, QFont, QPainterPath,
)
from config import ComponentConfig


# ====================== 标准表格组件 ======================


def create_standard_table(headers, rows=0, cols=None):
    """创建预设样式的标准表格

    Args:
        headers: 表头标签列表
        rows: 初始行数（默认 0，由 populate_table 自动扩展）
        cols: 列数（默认取 len(headers)）

    Returns:
        QTableWidget 实例（已配置好样式和行为）
    """
    cols = cols or len(headers)
    table = QTableWidget(rows, cols)
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setSelectionMode(QTableWidget.SingleSelection)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    return table


def set_col_widths(table, widths):
    """批量设置列宽

    Args:
        table: QTableWidget
        widths: list of (col_index, resize_mode_or_width)
        每个元素可以是 int（固定宽度）或 QHeaderView.ResizeMode 枚举
    """
    for i, w in enumerate(widths):
        if isinstance(w, int):
            table.setColumnWidth(i, w)
        else:
            table.horizontalHeader().setSectionResizeMode(i, w)


def populate_table(table, data, column_map, format_map=None):
    """从字典列表填充表格

    Args:
        table: QTableWidget（已设置好列数）
        data: list[dict]，每行数据
        column_map: list of (col_index, key, alignment) 或 (col_index, key)
            col_index: 列号
            key: dict 中的键名
            alignment: 可选，Qt.AlignLeft / Qt.AlignRight 等
        format_map: dict[key → callable]，可选的格式化函数

    Returns:
        填充后的 QTableWidget（行数自动调整）
    """
    table.setRowCount(len(data))
    fmt = format_map or {}

    for row_idx, record in enumerate(data):
        for col_idx, key, *rest in column_map:
            value = record.get(key, "")
            # 格式化
            if key in fmt:
                value = fmt[key](value, record)
            # 对齐
            alignment = rest[0] if rest else None

            item = QTableWidgetItem(str(value) if value is not None else "")
            if alignment:
                item.setTextAlignment(alignment)
            table.setItem(row_idx, col_idx, item)

    return table


def add_total_row(table, total_col, total_value, label="合计"):
    """添加合计行（加粗）

    Args:
        table: QTableWidget
        total_col: 合计值所在的列索引
        total_value: 合计值（字符串）
        label: 合计行标签
    """
    row = table.rowCount()
    table.setRowCount(row + 1)

    font = QFont()
    font.setBold(True)

    label_item = QTableWidgetItem(label)
    label_item.setFont(font)
    table.setItem(row, 0, label_item)

    total_item = QTableWidgetItem(str(total_value))
    total_item.setFont(font)
    total_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    table.setItem(row, total_col, total_item)


class LayoutCanvasWidget(QWidget):
    """组件排布图画布 - 根据场地尺寸和组件参数绘制排布图"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = 0
        self._cols = 0
        self._actual_count = 0
        self._target_count = 0
        self._total_power = 0.0
        self._site_length = 0.0
        self._site_width = 0.0
        self._panel_length = ComponentConfig.DEFAULT_PANEL_LENGTH
        self._panel_width = ComponentConfig.DEFAULT_PANEL_WIDTH

    def set_layout_data(self, rows, cols, actual_count, target_count, total_power,
                        site_length, site_width,
                        panel_length=ComponentConfig.DEFAULT_PANEL_LENGTH,
                        panel_width=ComponentConfig.DEFAULT_PANEL_WIDTH,
                        extra_area_note=""):
        """设置排布数据并重绘"""
        self._rows = rows
        self._cols = cols
        self._actual_count = actual_count
        self._target_count = target_count
        self._total_power = total_power
        self._site_length = site_length
        self._site_width = site_width
        self._panel_length = panel_length
        self._panel_width = panel_width
        self._extra_area_note = extra_area_note
        self.update()

    def clear(self):
        """清空排布数据"""
        self._rows = 0
        self._cols = 0
        self._actual_count = 0
        self._target_count = 0
        self._total_power = 0.0
        self._extra_area_note = ""
        self.update()

    def paintEvent(self, event):
        """绘制排布图"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()

        if self._rows <= 0 or self._cols <= 0:
            painter.setPen(QColor(180, 180, 180))
            font = painter.font()
            font.setPointSize(14)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignCenter,
                           "请填写场地参数并点击「开始测算」生成排布图")
            return

        margin_x, margin_y = 60, 50
        margin_right = 20
        draw_w = w - margin_x - margin_right
        draw_h = h - margin_y - 40

        if draw_w <= 10 or draw_h <= 10:
            return

        site_ratio = (self._site_width / max(self._site_length, 0.01)) if self._site_length > 0 else 0.5
        canvas_ratio = draw_h / max(draw_w, 1)

        if site_ratio > canvas_ratio:
            cell_h = draw_h / self._rows
            cell_w = cell_h * (self._site_length / max(self._site_width, 0.01)) / (self._cols / max(self._rows, 1)) if self._rows > 0 else cell_h
            total_w = cell_w * self._cols
            if total_w > draw_w:
                scale = draw_w / max(total_w, 1)
                cell_w *= scale
                cell_h *= scale
        else:
            cell_w = draw_w / self._cols
            cell_h = cell_w * (self._site_width / max(self._site_length, 0.01)) / (self._rows / max(self._cols, 1)) if self._cols > 0 else cell_w
            total_h = cell_h * self._rows
            if total_h > draw_h:
                scale = draw_h / max(total_h, 1)
                cell_w *= scale
                cell_h *= scale

        offset_x = margin_x + (draw_w - cell_w * self._cols) / 2
        offset_y = margin_y + (draw_h - cell_h * self._rows) / 2

        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(11)
        painter.setFont(title_font)
        painter.setPen(QColor(30, 64, 175))
        title_text = f"组件排布图 ({self._actual_count}块 × {self._total_power:.2f}kW)"
        if self._extra_area_note:
            title_text += f"  |  {self._extra_area_note}"
        painter.drawText(margin_x, 28, title_text)

        info_font = QFont()
        info_font.setPointSize(9)
        painter.setFont(info_font)
        painter.setPen(QColor(100, 100, 100))
        info_text = f"场地: {self._site_length}m × {self._site_width}m  |  组件: {self._panel_length}m × {self._panel_width}m  |  排列: {self._cols}列 × {self._rows}行"
        painter.drawText(margin_x, 45, info_text)

        for r in range(self._rows):
            for c in range(self._cols):
                x = offset_x + c * cell_w
                y = offset_y + r * cell_h
                idx = r * self._cols + c + 1

                is_actual = idx <= self._actual_count

                if is_actual:
                    color = QColor(37, 99, 235)
                    painter.setBrush(QBrush(color))
                    painter.setPen(QPen(QColor(29, 78, 216), 1))
                    rect_path = QPainterPath()
                    rr = min(cell_w, cell_h) * 0.08
                    rect_path.addRoundedRect(
                        QRectF(x + 1, y + 1, cell_w - 2, cell_h - 2), rr, rr
                    )
                    painter.drawPath(rect_path)
                else:
                    painter.setBrush(QBrush())
                    painter.setPen(QPen(QColor(220, 100, 100), 1, Qt.DashLine))
                    painter.drawRect(int(x), int(y), int(cell_w), int(cell_h))

                if is_actual and cell_w > 20 and cell_h > 16:
                    text_font = QFont()
                    text_size = max(7, min(int(min(cell_w, cell_h) * 0.32), 12))
                    text_font.setPointSize(text_size)
                    painter.setFont(text_font)
                    painter.setPen(QColor(255, 255, 255))
                    painter.drawText(
                        int(x), int(y), int(cell_w), int(cell_h),
                        Qt.AlignCenter, str(idx)
                    )

        all_rect = QRectF(offset_x, offset_y, cell_w * self._cols, cell_h * self._rows)
        painter.setBrush(QBrush())
        painter.setPen(QPen(QColor(80, 80, 80), 2))
        painter.drawRect(all_rect)

        legend_x = offset_x
        legend_y = offset_y + cell_h * self._rows + 15
        painter.setFont(QFont("", 9))
        painter.fillRect(legend_x, legend_y, 16, 12, QColor(37, 99, 235))
        painter.setPen(QColor(60, 60, 60))
        painter.drawText(legend_x + 22, legend_y + 11, "已安装组件")
        painter.setPen(QPen(QColor(220, 100, 100), 1, Qt.DashLine))
        painter.setBrush(QBrush())
        painter.drawRect(legend_x + 110, legend_y, 16, 12)
        painter.setPen(QColor(60, 60, 60))
        painter.drawText(legend_x + 132, legend_y + 11, "缺口位置")

        painter.end()


class DashboardWidget(QWidget):
    """数据看板 - 使用 QPainter 绘制图表"""

    COLORS_CATEGORY = ["#4285f4", "#ea4335", "#fbbc05", "#34a853", "#ff6d01", "#46bdc6"]
    COLORS_PROGRESS = ["#dc3545", "#ffc107", "#28a745"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project_data = []
        self.inv_stats = (0, 0)
        self.kw_by_project = {}

    def refresh(self, projects, inv_stats=None, kw_by_project=None):
        """刷新数据后重绘"""
        self.project_data = []
        for p in projects:
            if hasattr(p, 'progress') and p.progress:
                self.project_data.append((p.name, p.type, p.progress))
            else:
                self.project_data.append((p.name, p.type, []))
        if inv_stats:
            self.inv_stats = inv_stats
        if kw_by_project:
            self.kw_by_project = kw_by_project
        self.update()

    def paintEvent(self, event):
        """绘制所有图表"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        margin = 30
        gap = 20

        half_w = (w - margin * 2 - gap) // 2
        pie_h = (h - margin * 2 - gap * 2) // 3

        self._draw_pie_chart(p, margin, margin, half_w, pie_h, "📊 项目进度分布")
        self._draw_bar_chart(p, margin + half_w + gap, margin, half_w, pie_h, "📋 项目类型分布")

        inv_top = margin + pie_h + gap
        self._draw_inv_summary(p, margin, inv_top, half_w, pie_h - 30)
        self._draw_profit_cards(p, margin + half_w + gap, inv_top, half_w, pie_h - 30)

        foot_top = margin + pie_h + gap + pie_h - 30 + gap
        self._draw_footer(p, margin, foot_top, w - margin * 2, h - foot_top - margin)

        p.end()

    def _draw_pie_chart(self, p, x, y, w, h, title):
        """绘制饼图 - 项目进度分布"""
        p.setPen(QColor("#333"))
        font = QFont("Microsoft YaHei", 12, QFont.Bold)
        p.setFont(font)
        p.drawText(QRect(x, y, w, 30), Qt.AlignCenter, title)

        chart_center = QPoint(x + w // 2, y + h // 2 + 10)
        radius = min(w, h) // 2 - 40

        if not self.project_data:
            p.setPen(QColor("#999"))
            p.drawText(QRect(x, y + 40, w, h - 40), Qt.AlignCenter, "暂无项目数据")
            return

        completed = sum(1 for _, _, prog in self.project_data if prog.count("已完成") >= 4)
        in_progress = sum(1 for _, _, prog in self.project_data if prog.count("进行中") > 0)
        not_started = len(self.project_data) - completed - in_progress

        segments = [(not_started, "未开始"), (in_progress, "进行中"), (completed, "已完成")]
        total = sum(s[0] for s in segments) or 1

        start_angle = 90 * 16
        for i, (count, label) in enumerate(segments):
            if count == 0:
                continue
            span = int(count / total * 360 * 16)
            p.setBrush(QColor(self.COLORS_PROGRESS[i]))
            p.setPen(QPen(Qt.white, 2))
            p.drawPie(QRect(chart_center.x() - radius, chart_center.y() - radius,
                            radius * 2, radius * 2), start_angle, span)
            start_angle += span

        lx = x + 10
        ly = y + h - 70
        for i, (count, label) in enumerate(segments):
            p.fillRect(QRect(lx + i * 120, ly, 12, 12), QColor(self.COLORS_PROGRESS[i]))
            p.setPen(QColor("#555"))
            p.setFont(QFont("Microsoft YaHei", 9))
            p.drawText(QRect(lx + i * 120 + 16, ly - 2, 100, 16), Qt.AlignLeft,
                       f"{label} ({count})")

    def _draw_bar_chart(self, p, x, y, w, h, title):
        """绘制柱状图 - 项目类型分布"""
        p.setPen(QColor("#333"))
        p.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        p.drawText(QRect(x, y, w, 30), Qt.AlignCenter, title)

        huyong = sum(1 for _, t, _ in self.project_data if t == "户用光伏")
        gongshang = sum(1 for _, t, _ in self.project_data if t == "工商业光伏")
        items = [("户用光伏", huyong), ("工商业", gongshang)]
        max_val = max(huyong, gongshang, 1)

        chart_top = y + 45
        chart_bot = y + h - 30
        chart_h = chart_bot - chart_top
        bar_w = 60
        bar_gap = 80
        start_x = x + (w - len(items) * bar_gap + bar_gap - bar_w) // 2

        p.setPen(QPen(QColor("#ddd"), 1))
        p.drawLine(start_x - 10, chart_bot, start_x + len(items) * bar_gap, chart_bot)

        for i, (label, val) in enumerate(items):
            bar_h = int(val / max_val * chart_h) if val > 0 else 2
            bar_x = start_x + i * bar_gap
            bar_y = chart_bot - bar_h
            color = QColor(self.COLORS_CATEGORY[i])
            p.setBrush(color)
            p.setPen(QPen(color.darker(120), 1))
            p.drawRoundedRect(QRect(bar_x, bar_y, bar_w, max(bar_h, 2)), 4, 4)

            p.setPen(QColor("#333"))
            p.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
            p.drawText(QRect(bar_x, bar_y - 20, bar_w, 20), Qt.AlignCenter, str(val))

            p.setFont(QFont("Microsoft YaHei", 9))
            p.setPen(QColor("#666"))
            p.drawText(QRect(bar_x - 10, chart_bot + 5, bar_w + 20, 20), Qt.AlignCenter, label)

    def _draw_inv_summary(self, p, x, y, w, h):
        """绘制库存概览卡片"""
        p.setPen(QColor("#333"))
        p.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        p.drawText(QRect(x, y, w, 30), Qt.AlignCenter, "📦 库存概览")

        total, warn = self.inv_stats
        normal = total - warn

        card_w = (w - 40) // 2
        self._draw_card(p, x + 10, y + 40, card_w, h - 50, "#4285f4",
                        f"库存总量", f"{total:.1f}")
        self._draw_card(p, x + card_w + 20, y + 40, card_w, h - 50,
                        "#dc3545" if warn > 0 else "#34a853",
                        f"预警物料", str(warn))

    def _draw_card(self, p, x, y, w, h, color, title, value):
        """绘制信息卡片"""
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRect(x, y, w, h), 8, 8)
        p.setPen(Qt.white)
        p.setFont(QFont("Microsoft YaHei", 10))
        p.drawText(QRect(x, y + 8, w, 25), Qt.AlignCenter, title)
        p.setFont(QFont("Microsoft YaHei", 20, QFont.Bold))
        p.drawText(QRect(x, y + 30, w, h - 35), Qt.AlignCenter, value)

    def _draw_profit_cards(self, p, x, y, w, h):
        """绘制收益概览"""
        p.setPen(QColor("#333"))
        p.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        p.drawText(QRect(x, y, w, 30), Qt.AlignCenter, "💰 收益概览")

        card_w = (w - 40) // 2
        self._draw_card(p, x + 10, y + 40, card_w, h - 50, "#6f42c1",
                        "项目总数", str(len(self.project_data)))
        if self.kw_by_project:
            self._draw_card(p, x + card_w + 20, y + 40, card_w, h - 50, "#e67e22",
                            "预计总收益", f"{sum(self.kw_by_project.values()):.1f}万")
        else:
            self._draw_card(p, x + card_w + 20, y + 40, card_w, h - 50, "#95a5a6",
                            "收益数据", "计算中...")

    def _draw_footer(self, p, x, y, w, h):
        """绘制底部统计信息"""
        p.setPen(QColor("#555"))
        p.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))

        total_projects = len(self.project_data)
        completed = sum(1 for _, _, prog in self.project_data if prog.count("已完成") >= 6)
        avg_progress = sum(
            sum({"未完成": 0, "进行中": 50, "已完成": 100}.get(s, 0) for s in prog[:6]) // 6
            for _, _, prog in self.project_data
        ) // max(total_projects, 1)

        stats = f"📋 项目总数: {total_projects}  |  ✅ 已完成: {completed}  |  📊 平均进度: {avg_progress}%"

        p.setPen(QColor("#666"))
        p.setFont(QFont("Microsoft YaHei", 10))
        p.drawText(QRect(x + 10, y + 10, w - 20, h - 20), Qt.AlignLeft | Qt.AlignBottom, stats)


class DragDropListWidget(QListWidget):
    """拖拽+双击文件列表"""
    file_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setViewMode(QListWidget.IconMode)
        self.setIconSize(QSize(128, 128))
        self.setGridSize(QSize(150, 150))
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setSpacing(10)
        self.setWordWrap(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls()]
        self.file_dropped.emit(paths)
