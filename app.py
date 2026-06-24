#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOOM课程表 - 毛玻璃质感桌面插件
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any

# ── 主题色 ──
COLORS = {
    "accent": "#5b9bd5",
    "accent_dark": "#4a89c4",
    "text": "#ffffff",
    "text_soft": "#d0d0d0",
    "text_dim": "#999999",
    "glass_bg": "#1e1e2e",
    "glass_cell": "#2a2a3e",
    "glass_header": "#252538",
    "glass_line": "#3a3a52",
    "white": "#ffffff",
    "red": "#e57373",
    "course_color": "#ebf4eb",  # 统一课程色块颜色
}

# ── 默认10节课时间表 ──
DEFAULT_SLOTS = [
    {"num": 1,  "start": "08:00", "end": "08:45"},
    {"num": 2,  "start": "08:55", "end": "09:40"},
    {"num": 3,  "start": "10:20", "end": "11:05"},
    {"num": 4,  "start": "11:15", "end": "12:00"},
    {"num": 5,  "start": "14:30", "end": "15:15"},
    {"num": 6,  "start": "15:25", "end": "16:10"},
    {"num": 7,  "start": "16:20", "end": "17:05"},
    {"num": 8,  "start": "17:15", "end": "18:00"},
    {"num": 9,  "start": "19:40", "end": "20:25"},
    {"num": 10, "start": "20:35", "end": "21:20"},
]

PERIOD_ORDER = ["上午", "下午", "晚上"]

DAY_NAMES = ["一", "二", "三", "四", "五", "六", "日"]


def _time_to_min(t):
    """'HH:MM' → 分钟数"""
    h, m = map(int, t.split(":"))
    return h * 60 + m


class CourseScheduleApp:

    def __init__(self, root: tk.Tk):
        self.root = root
        self.data_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "course_data.json")
        self.data = self.load_data()
        self.current_semester = None
        self.current_week = 1
        self._drag_data = {"x": 0, "y": 0}
        self.menu_visible = False
        self._topmost = False
        self.slots = self._load_slots()
        self.current_period = self._get_current_period()

        self.LEFT_COL_W = 46
        self.HEADER_H = 30
        self.CELL_H = 34
        self.CELL_W = 76
        self.RADIUS = 8

        self.setup_window()
        self.setup_ui()

        if self.data["semesters"]:
            self.current_semester = self.data["semesters"][0]
            self.calculate_current_week()
            self.update_display()

        self._auto_sync_period()

    # ══════════════════════════════════════════
    #  课表时间槽管理
    # ══════════════════════════════════════════

    def _load_slots(self):
        """从设置加载时间槽，无则用默认值"""
        saved = self.data.get("settings", {}).get("slots", [])
        if saved:
            return saved
        return [dict(s) for s in DEFAULT_SLOTS]

    def _save_slots(self):
        """保存时间槽到设置"""
        self.data.setdefault("settings", {})["slots"] = self.slots
        self.save_data()

    def _derive_periods(self):
        """根据时间槽的开始时间自动划分上午/下午/晚上"""
        periods = {"上午": [], "下午": [], "晚上": []}
        for i, s in enumerate(self.slots):
            start_min = _time_to_min(s["start"])
            if start_min < 720:        # < 12:00
                periods["上午"].append(i)
            elif start_min < 1140:      # < 19:00
                periods["下午"].append(i)
            else:                        # >= 19:00
                periods["晚上"].append(i)
        return periods

    def _get_current_period(self):
        """根据当前时间判断所属时段"""
        now = datetime.now()
        t = _time_to_min(f"{now.hour}:{now.minute:02d}")
        if t < 720:
            return "上午"
        elif t < 1140:
            return "下午"
        else:
            return "晚上"

    # ══════════════════════════════════════════
    #  窗口
    # ══════════════════════════════════════════

    def setup_window(self):
        self.root.title("课程表")
        self.root.overrideredirect(True)
        self.root.attributes("-alpha", 0.88)
        self.root.configure(bg=COLORS["glass_bg"])
        self.root.wm_attributes("-transparentcolor", COLORS["glass_bg"])

        w, h = 620, 340
        # 尝试读取上次保存的位置
        pos = self.data.get("settings", {}).get("window_pos")
        if pos and "x" in pos and "y" in pos:
            x, y = pos["x"], pos["y"]
        else:
            x = (self.root.winfo_screenwidth() - w) // 2
            y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _save_window_pos(self):
        """保存窗口当前位置"""
        geo = self.root.geometry()
        parts = geo.split("+")
        if len(parts) >= 3:
            self.data.setdefault("settings", {})["window_pos"] = {
                "x": int(parts[1]), "y": int(parts[2])
            }
            self.save_data()

    def _on_close(self):
        """关闭时保存位置"""
        self._save_window_pos()
        self.root.destroy()

    # ══════════════════════════════════════════
    #  UI 骨架
    # ══════════════════════════════════════════

    def setup_ui(self):
        self.main = tk.Frame(self.root, bg=COLORS["glass_bg"])
        self.main.pack(fill=tk.BOTH, expand=True)
        self.setup_titlebar()
        self.setup_period_tabs()
        self.schedule_frame = tk.Frame(self.main, bg=COLORS["glass_bg"])
        self.schedule_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=2)
        self.menu_panel = None

    def setup_titlebar(self):
        bar = tk.Frame(self.main, bg=COLORS["glass_header"], height=30)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)
        bar.bind("<Button-1>", self.start_drag)
        bar.bind("<B1-Motion>", self.on_drag)

        left = tk.Frame(bar, bg=COLORS["glass_header"])
        left.pack(side=tk.LEFT, fill=tk.Y)

        # 周数标签 — 可点击跳转
        self.week_label = tk.Label(left, text="第1周", bg=COLORS["glass_header"],
                                   fg=COLORS["text"], font=("微软雅黑", 11, "bold"),
                                   cursor="hand2")
        self.week_label.pack(side=tk.LEFT, padx=8, pady=4)
        self.week_label.bind("<Button-1>", lambda e: self.show_week_picker())
        self.week_label.bind("<Enter>", lambda e: self.week_label.config(fg=COLORS["accent"]))
        self.week_label.bind("<Leave>", lambda e: self.week_label.config(fg=COLORS["text"]))

        self.prev_btn = tk.Label(left, text="◀", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                 font=("微软雅黑", 9), cursor="hand2")
        self.prev_btn.pack(side=tk.LEFT, padx=2)
        self.prev_btn.bind("<Button-1>", lambda e: self.prev_week())

        self.next_btn = tk.Label(left, text="▶", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                 font=("微软雅黑", 9), cursor="hand2")
        self.next_btn.pack(side=tk.LEFT, padx=2)
        self.next_btn.bind("<Button-1>", lambda e: self.next_week())

        right = tk.Frame(bar, bg=COLORS["glass_header"])
        right.pack(side=tk.RIGHT, fill=tk.Y)

        self.now_btn = tk.Label(right, text="🕐", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                font=("微软雅黑", 11), cursor="hand2", padx=4)
        self.now_btn.pack(side=tk.RIGHT, pady=4)
        self.now_btn.bind("<Button-1>", lambda e: self.jump_to_now())
        self.now_btn.bind("<Enter>", lambda e: self.now_btn.config(fg=COLORS["accent"]))
        self.now_btn.bind("<Leave>", lambda e: self.now_btn.config(fg=COLORS["text_soft"]))

        self.pin_btn = tk.Label(right, text="📌", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                font=("微软雅黑", 10), cursor="hand2", padx=4)
        self.pin_btn.pack(side=tk.RIGHT, pady=4)
        self.pin_btn.bind("<Button-1>", lambda e: self.toggle_pin())

        self.menu_btn = tk.Label(right, text="☰", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                 font=("微软雅黑", 13), cursor="hand2", padx=6)
        self.menu_btn.pack(side=tk.RIGHT, pady=4)
        self.menu_btn.bind("<Button-1>", lambda e: self.toggle_menu())

        self.close_btn = tk.Label(right, text="×", bg=COLORS["glass_header"], fg=COLORS["text_soft"],
                                  font=("微软雅黑", 13), cursor="hand2", padx=5)
        self.close_btn.pack(side=tk.RIGHT, pady=4)
        self.close_btn.bind("<Button-1>", lambda e: self._on_close())
        self.close_btn.bind("<Enter>", lambda e: self.close_btn.config(fg="#ff8a80"))
        self.close_btn.bind("<Leave>", lambda e: self.close_btn.config(fg=COLORS["text_soft"]))

    def setup_period_tabs(self):
        tab_bar = tk.Frame(self.main, bg=COLORS["glass_bg"])
        tab_bar.pack(fill=tk.X, padx=6, pady=(2, 0))
        self.period_btns = {}
        for name in PERIOD_ORDER:
            btn = tk.Label(tab_bar, text=name, bg=COLORS["glass_cell"], fg=COLORS["text_dim"],
                           font=("微软雅黑", 9), padx=12, pady=2, cursor="hand2")
            btn.pack(side=tk.LEFT, padx=3)
            btn.bind("<Button-1>", lambda e, n=name: self.switch_period(n))
            self.period_btns[name] = btn
        self._highlight_period_tab()

    def _highlight_period_tab(self):
        for name, btn in self.period_btns.items():
            if name == self.current_period:
                btn.config(bg=COLORS["accent"], fg=COLORS["white"])
            else:
                btn.config(bg=COLORS["glass_cell"], fg=COLORS["text_dim"])

    def switch_period(self, name):
        self.current_period = name
        self._highlight_period_tab()
        self._build_grid()

    # ══════════════════════════════════════════
    #  周数快速跳转
    # ══════════════════════════════════════════

    def show_week_picker(self):
        """点击周数弹出快速跳转界面"""
        if not self.current_semester:
            return
        total = self.current_semester.get("totalWeeks", 20)

        dlg, c = self.make_dialog("跳转周数", "280x360")

        tk.Label(c, text=f"共{total}周，当前第{self.current_week}周",
                 bg=COLORS["glass_bg"], fg=COLORS["text_dim"],
                 font=("微软雅黑", 9)).pack(pady=(0, 8))

        # 周数网格按钮
        grid = tk.Frame(c, bg=COLORS["glass_bg"])
        grid.pack()

        for i in range(1, total + 1):
            row = (i - 1) // 5
            col = (i - 1) % 5
            is_current = (i == self.current_week)
            bg = COLORS["accent"] if is_current else COLORS["glass_cell"]
            fg = COLORS["white"] if is_current else COLORS["text"]
            b = tk.Label(grid, text=str(i), bg=bg, fg=fg,
                         font=("微软雅黑", 10, "bold" if is_current else "normal"),
                         width=4, pady=4, cursor="hand2")
            b.grid(row=row, column=col, padx=3, pady=3)
            b.bind("<Button-1>", lambda e, w=i: self._jump_to_week(w, dlg))
            b.bind("<Enter>", lambda e, b=b: b.config(bg=COLORS["accent_dark"]))
            b.bind("<Leave>", lambda e, b=b, ib=is_current:
                   b.config(bg=COLORS["accent"] if ib else COLORS["glass_cell"]))

        bf = tk.Frame(c, bg=COLORS["glass_bg"])
        bf.pack(pady=(10, 0))
        self.make_btn(bf, "关闭", dlg.destroy, COLORS["glass_line"]).pack()

    def _jump_to_week(self, week, dlg):
        self.current_week = week
        self.update_display()
        dlg.destroy()

    # ══════════════════════════════════════════
    #  一键跳转 & 自动同步
    # ══════════════════════════════════════════

    def jump_to_now(self):
        self.calculate_current_week()
        self.current_period = self._get_current_period()
        self._highlight_period_tab()
        self.update_display()

    def _auto_sync_period(self):
        new_period = self._get_current_period()
        if new_period != self.current_period:
            self.current_period = new_period
            self._highlight_period_tab()
            self._build_grid()
        self.root.after(30000, self._auto_sync_period)

    # ══════════════════════════════════════════
    #  Canvas 圆角绘制
    # ══════════════════════════════════════════

    def _round_rect(self, canvas, x0, y0, x1, y1, r, **kwargs):
        points = [
            x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
            x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    # ══════════════════════════════════════════
    #  网格
    # ══════════════════════════════════════════

    def _get_period_slots(self):
        return self._derive_periods().get(self.current_period, [])

    def _build_grid(self):
        for w in self.schedule_frame.winfo_children():
            w.destroy()

        slot_indices = self._get_period_slots()
        slot_count = len(slot_indices)

        canvas_w = self.LEFT_COL_W + 7 * self.CELL_W + 4
        canvas_h = self.HEADER_H + slot_count * self.CELL_H + 4

        canvas = tk.Canvas(self.schedule_frame, bg=COLORS["glass_bg"],
                           width=canvas_w, height=canvas_h,
                           highlightthickness=0, bd=0)
        canvas.pack(anchor=tk.N, padx=4)
        self.canvas = canvas

        r = self.RADIUS
        pad = 1

        for j in range(7):
            x0 = self.LEFT_COL_W + j * self.CELL_W + pad
            x1 = x0 + self.CELL_W - pad * 2
            y0, y1 = pad, self.HEADER_H - pad
            self._round_rect(canvas, x0, y0, x1, y1, r,
                             fill=COLORS["glass_header"], outline=COLORS["glass_line"])
            canvas.create_text((x0 + x1) // 2, (y0 + y1) // 2,
                               text=f"周{DAY_NAMES[j]}", fill=COLORS["text"],
                               font=("微软雅黑", 10, "bold"))

        self._round_rect(canvas, pad, pad, self.LEFT_COL_W - pad, self.HEADER_H - pad, r,
                         fill=COLORS["glass_header"], outline=COLORS["glass_line"])

        self.cell_rects = {}
        for row_idx, si in enumerate(slot_indices):
            slot = self.slots[si]
            y0 = self.HEADER_H + row_idx * self.CELL_H + pad
            y1 = y0 + self.CELL_H - pad * 2

            self._round_rect(canvas, pad, y0, self.LEFT_COL_W - pad, y1, r,
                             fill=COLORS["glass_header"], outline=COLORS["glass_line"])
            canvas.create_text(self.LEFT_COL_W // 2, (y0 + y1) // 2,
                               text=f"{slot['num']}节", fill=COLORS["text_dim"],
                               font=("微软雅黑", 8))

            for j in range(7):
                x0 = self.LEFT_COL_W + j * self.CELL_W + pad
                x1 = x0 + self.CELL_W - pad * 2
                canvas.create_rectangle(x0, y0, x1, y1,
                                        fill="", outline=COLORS["glass_line"])
                self.cell_rects[(si, j)] = (x0, y0, x1, y1)

        self._draw_courses()

    def _draw_courses(self):
        if not self.current_semester:
            return

        for course in self.current_semester.get("courses", []):
            if self.current_week not in course.get("weeks", []):
                continue

            t = course.get("time", {})
            day = t.get("day", 1) - 1
            si = t.get("slot", 0)

            rect = self.cell_rects.get((si, day))
            if not rect:
                continue

            x0, y0, x1, y1 = rect
            color = COLORS["course_color"]  # 统一颜色
            pad = 2

            self._round_rect(self.canvas, x0, y0, x1, y1, 6,
                             fill=COLORS["glass_cell"], outline=COLORS["glass_line"])
            self._round_rect(self.canvas, x0 + pad, y0 + pad, x1 - pad, y1 - pad, 6,
                             fill=color, outline="")

            name = course.get("name", "")[:5]
            self.canvas.create_text((x0 + x1) // 2, (y0 + y1) // 2 - 4,
                                    text=name, fill=COLORS["glass_bg"],
                                    font=("微软雅黑", 9, "bold"))

            slot = self.slots[si]
            self.canvas.create_text((x0 + x1) // 2, (y0 + y1) // 2 + 8,
                                    text=f"{slot['start']}-{slot['end']}",
                                    fill=COLORS["glass_bg"], font=("微软雅黑", 7))

            def _make_edit(c):
                return lambda e: self.edit_course(c)
            def _make_delete(c):
                return lambda e: self._confirm_delete(c)

            tag = f"c_{id(course)}"
            self.canvas.addtag_withtag(tag, self.canvas.find_all()[-1])
            self.canvas.tag_bind(tag, "<Button-1>", _make_edit(course))
            self.canvas.tag_bind(tag, "<Button-3>", _make_delete(course))

    def _find_course_group(self, course):
        """查找同一课程的连堂分组：同名+同天+同周次+连续节次"""
        if not self.current_semester:
            return [course]

        t = course.get("time", {})
        name = course.get("name", "")
        day = t.get("day", 1)
        weeks = tuple(course.get("weeks", []))
        slot = t.get("slot", 0)

        # 找同名、同天、同周次的所有条目
        group = []
        for c in self.current_semester.get("courses", []):
            ct = c.get("time", {})
            if (c.get("name") == name
                    and ct.get("day") == day
                    and tuple(c.get("weeks", [])) == weeks):
                group.append(c)

        if len(group) <= 1:
            return [course]

        # 按节次排序，找包含当前节次的连续段
        group.sort(key=lambda c: c.get("time", {}).get("slot", 0))
        slots = [c.get("time", {}).get("slot", 0) for c in group]

        # 找当前 slot 所在的连续段
        for i, s in enumerate(slots):
            if s == slot:
                # 向左扩展
                start = i
                while start > 0 and slots[start - 1] == slots[start] - 1:
                    start -= 1
                # 向右扩展
                end = i
                while end < len(slots) - 1 and slots[end + 1] == slots[end] + 1:
                    end += 1
                return group[start:end + 1]

        return [course]

    def _confirm_delete(self, course):
        group = self._find_course_group(course)
        name = course.get("name", "未知")
        if len(group) > 1:
            msg = f"确定删除「{name}」的连堂课程（共{len(group)}节）？"
        else:
            msg = f"确定删除「{name}」？"
        if messagebox.askyesno("删除课程", msg):
            # 删除分组内所有条目
            group_ids = {id(c) for c in group}
            self.current_semester["courses"] = [
                c for c in self.current_semester["courses"]
                if id(c) not in group_ids
            ]
            self.save_data()
            self.update_display()

    def clear_all_courses(self):
        if not self.current_semester:
            return
        count = len(self.current_semester.get("courses", []))
        if count == 0:
            messagebox.showinfo("提示", "当前学期没有课程")
            return
        if messagebox.askyesno("清空课程", f"确定清空当前学期全部 {count} 门课程？\n此操作不可撤销！"):
            self.current_semester["courses"] = []
            self.save_data()
            self.update_display()

    def _check_conflict(self, new_course, exclude=None):
        if not self.current_semester:
            return []

        t = new_course.get("time", {})
        new_day = t.get("day", 1)
        new_slot = t.get("slot", 0)
        new_weeks = set(new_course.get("weeks", []))

        # 支持排除单个课程或课程列表
        if exclude is None:
            exclude_ids = set()
        elif isinstance(exclude, list):
            exclude_ids = {id(c) for c in exclude}
        else:
            exclude_ids = {id(exclude)}

        conflicts = []
        for c in self.current_semester.get("courses", []):
            if id(c) in exclude_ids:
                continue
            ct = c.get("time", {})
            if ct.get("day", 1) != new_day or ct.get("slot", 0) != new_slot:
                continue
            if new_weeks & set(c.get("weeks", [])):
                conflicts.append(c)
        return conflicts

    def _show_conflict_warning(self, conflicts, dlg):
        names = [c.get("name", "未知") for c in conflicts]
        msg = f"与以下课程时间冲突：\n{'、'.join(names)}\n\n仍要保存吗？"
        return messagebox.askyesno("时间冲突", msg, parent=dlg)

    # ══════════════════════════════════════════
    #  菜单
    # ══════════════════════════════════════════

    def toggle_menu(self):
        if self.menu_visible:
            self.hide_menu()
        else:
            self.show_menu()

    def show_menu(self):
        if self.menu_panel:
            self.menu_panel.destroy()

        cur_geom = self.root.geometry()
        parts = cur_geom.split("+")
        wh = parts[0].split("x")
        self._normal_w, self._normal_h = int(wh[0]), int(wh[1])
        self._normal_x, self._normal_y = int(parts[1]), int(parts[2])
        new_h = max(self._normal_h, 600)
        self.root.geometry(f"{self._normal_w}x{new_h}+{self._normal_x}+{self._normal_y}")

        self.menu_panel = tk.Frame(self.main, bg=COLORS["glass_bg"])
        self.menu_panel.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.menu_panel.bind("<Button-1>", lambda e: self.hide_menu())

        menu = tk.Frame(self.menu_panel, bg=COLORS["glass_header"], width=240)
        menu.place(relx=1.0, rely=0, anchor="ne", relheight=1)

        top = tk.Frame(menu, bg=COLORS["glass_header"])
        top.pack(fill=tk.BOTH, expand=True)

        back_btn = tk.Label(top, text="← 返回", bg=COLORS["glass_header"], fg=COLORS["accent"],
                            font=("微软雅黑", 11, "bold"), anchor=tk.W, cursor="hand2",
                            padx=10, pady=6)
        back_btn.pack(fill=tk.X, padx=8, pady=(10, 4))
        back_btn.bind("<Button-1>", lambda e: self.hide_menu())
        back_btn.bind("<Enter>", lambda e, b=back_btn: b.config(bg=COLORS["accent_dark"]))
        back_btn.bind("<Leave>", lambda e, b=back_btn: b.config(bg=COLORS["glass_header"]))

        tk.Frame(top, bg=COLORS["glass_line"], height=1).pack(fill=tk.X, padx=10, pady=3)

        tk.Label(top, text="当前学期", bg=COLORS["glass_header"], fg=COLORS["text_dim"],
                 font=("微软雅黑", 9), anchor=tk.W).pack(fill=tk.X, padx=10, pady=(4, 2))

        self.semester_var = tk.StringVar()
        self.semester_combo = ttk.Combobox(top, textvariable=self.semester_var,
                                           state="readonly", width=22)
        self.semester_combo.pack(padx=10, pady=(0, 6))
        self.semester_combo.bind("<<ComboboxSelected>>", self.on_semester_change)

        semester_names = [s["name"] for s in self.data["semesters"]]
        self.semester_combo["values"] = semester_names
        if self.current_semester and self.current_semester["name"] in semester_names:
            self.semester_combo.current(semester_names.index(self.current_semester["name"]))

        tk.Frame(top, bg=COLORS["glass_line"], height=1).pack(fill=tk.X, padx=10, pady=3)

        btn_data = [
            ("＋ 添加课程", self.add_course),
            ("🗑 清空课程", self.clear_all_courses),
            ("📅 管理学期", self.manage_semesters),
            ("⚙️ 课表设置", self.schedule_settings),
            ("📥 导入数据", self.import_data),
            ("📤 导出数据", self.export_data),
        ]
        for text, cmd in btn_data:
            btn = tk.Label(top, text=text, bg=COLORS["glass_header"], fg=COLORS["text"],
                           font=("微软雅黑", 10), anchor=tk.W, cursor="hand2",
                           padx=8, pady=5)
            btn.pack(fill=tk.X, padx=8)
            btn.bind("<Button-1>", lambda e, c=cmd: self.on_menu_click(c))
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=COLORS["accent_dark"]))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg=COLORS["glass_header"]))

        # 课程列表
        tk.Frame(top, bg=COLORS["glass_line"], height=1).pack(fill=tk.X, padx=10, pady=6)

        courses = self.current_semester.get("courses", []) if self.current_semester else []

        tk.Label(top, text=f"本学期课程（{len(courses)}门）", bg=COLORS["glass_header"],
                 fg=COLORS["text_dim"], font=("微软雅黑", 9), anchor=tk.W).pack(
                     fill=tk.X, padx=10, pady=(0, 3))

        seen = set()
        unique_names = []
        for c in courses:
            n = c.get("name", "")
            if n and n not in seen:
                seen.add(n)
                unique_names.append(n)

        lb_frame = tk.Frame(top, bg=COLORS["glass_header"])
        lb_frame.pack(fill=tk.BOTH, expand=True, padx=8)

        lb = tk.Listbox(lb_frame, bg=COLORS["glass_cell"], fg=COLORS["text_soft"],
                        selectbackground=COLORS["accent"], font=("微软雅黑", 9),
                        relief="flat", highlightthickness=0, activestyle="none")
        scrollbar = tk.Scrollbar(lb_frame, orient=tk.VERTICAL, command=lb.yview)
        lb.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        for name in unique_names:
            lb.insert(tk.END, f"  {name}")
        if not unique_names:
            lb.insert(tk.END, "  暂无课程")

        self.menu_visible = True

    def hide_menu(self):
        if self.menu_panel:
            self.menu_panel.destroy()
            self.menu_panel = None
        self.menu_visible = False
        if hasattr(self, '_normal_w'):
            self.root.geometry(f"{self._normal_w}x{self._normal_h}+{self._normal_x}+{self._normal_y}")

    def on_menu_click(self, cmd):
        self.hide_menu()
        cmd()

    # ══════════════════════════════════════════
    #  拖拽 & 置顶
    # ══════════════════════════════════════════

    def start_drag(self, event):
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y

    def on_drag(self, event):
        dx = event.x - self._drag_data["x"]
        dy = event.y - self._drag_data["y"]
        self.root.geometry(f"+{self.root.winfo_x()+dx}+{self.root.winfo_y()+dy}")

    def toggle_pin(self):
        self._topmost = not self._topmost
        self.root.attributes("-topmost", self._topmost)
        self.pin_btn.config(fg="#fff9c4" if self._topmost else COLORS["text_soft"])

    # ══════════════════════════════════════════
    #  数据
    # ══════════════════════════════════════════

    def load_data(self) -> Dict[str, Any]:
        default = {"semesters": [], "settings": {}}
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return default
        return default

    def save_data(self):
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("错误", str(e))

    def calculate_current_week(self):
        if not self.current_semester or "startDate" not in self.current_semester:
            self.current_week = 1
            return
        try:
            start = datetime.strptime(self.current_semester["startDate"], "%Y-%m-%d")
            delta = (datetime.now() - start).days // 7 + 1
            total = self.current_semester.get("totalWeeks", 20)
            self.current_week = max(1, min(delta, total))
        except Exception:
            self.current_week = 1

    def _get_week_date_range(self, week):
        if not self.current_semester or "startDate" not in self.current_semester:
            return ""
        try:
            start = datetime.strptime(self.current_semester["startDate"], "%Y-%m-%d")
            week1_monday = start - timedelta(days=start.weekday())
            target_monday = week1_monday + timedelta(weeks=week - 1)
            target_sunday = target_monday + timedelta(days=6)
            return f"({target_monday.month}月{target_monday.day}日-{target_sunday.month}月{target_sunday.day}日)"
        except Exception:
            return ""

    # ══════════════════════════════════════════
    #  显示
    # ══════════════════════════════════════════

    def update_display(self):
        date_range = self._get_week_date_range(self.current_week)
        self.week_label.config(text=f"第{self.current_week}周{date_range}")
        self._build_grid()

    # ══════════════════════════════════════════
    #  周次
    # ══════════════════════════════════════════

    def on_semester_change(self, event):
        name = self.semester_var.get()
        for s in self.data["semesters"]:
            if s["name"] == name:
                self.current_semester = s
                self.calculate_current_week()
                self.update_display()
                break

    def prev_week(self):
        if self.current_week > 1:
            self.current_week -= 1
            self.update_display()

    def next_week(self):
        if self.current_semester:
            total = self.current_semester.get("totalWeeks", 20)
            if self.current_week < total:
                self.current_week += 1
                self.update_display()

    # ══════════════════════════════════════════
    #  对话框基类
    # ══════════════════════════════════════════

    def make_dialog(self, title, size="380x420"):
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.geometry(size)
        dlg.configure(bg=COLORS["glass_bg"])
        dlg.transient(self.root)
        dlg.protocol("WM_DELETE_WINDOW", dlg.destroy)

        tb = tk.Frame(dlg, bg=COLORS["accent"], height=30)
        tb.pack(fill=tk.X)
        tb.pack_propagate(False)
        tk.Label(tb, text=title, bg=COLORS["accent"], fg=COLORS["white"],
                 font=("微软雅黑", 10, "bold")).pack(side=tk.LEFT, padx=10)
        cls = tk.Label(tb, text="×", bg=COLORS["accent"], fg=COLORS["white"],
                       font=("微软雅黑", 12), cursor="hand2", padx=6)
        cls.pack(side=tk.RIGHT, pady=5)
        cls.bind("<Button-1>", lambda e: dlg.destroy())

        content = tk.Frame(dlg, bg=COLORS["glass_bg"])
        content.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        return dlg, content

    def form_label(self, parent, text):
        return tk.Label(parent, text=text, bg=COLORS["glass_bg"], fg=COLORS["text"],
                        font=("微软雅黑", 10), anchor=tk.W)

    def form_entry(self, parent, w=18):
        return tk.Entry(parent, width=w, bg=COLORS["glass_cell"], fg=COLORS["text"],
                        insertbackground=COLORS["text"], font=("微软雅黑", 10), relief="flat")

    def form_combo(self, parent, vals, w=16):
        var = tk.StringVar()
        c = ttk.Combobox(parent, textvariable=var, state="readonly", width=w)
        c["values"] = vals
        return c, var

    def make_btn(self, parent, text, cmd, bg):
        b = tk.Label(parent, text=text, bg=bg, fg=COLORS["white"],
                     font=("微软雅黑", 10), padx=12, pady=4, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.config(bg=self.darken(bg)))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    def darken(self, hex_c):
        h = hex_c.lstrip('#')
        r, g, b = int(h[:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"#{max(0,r-30):02x}{max(0,g-30):02x}{max(0,b-30):02x}"

    # ══════════════════════════════════════════
    #  课程表单（添加/编辑共用）
    # ══════════════════════════════════════════

    def _build_course_form(self, parent, defaults=None):
        """
        构建课程表单，返回 (widgets_dict, next_row)
        defaults: 预填值 dict，keys: name, teacher, location, days(列表), slot_start, slot_end, weeks
        """
        if defaults is None:
            defaults = {}
        d = defaults
        r = 0

        # 课程名称
        self.form_label(parent, "课程名称").grid(row=r, column=0, pady=5, sticky=tk.W)
        name_e = self.form_entry(parent)
        name_e.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)
        if d.get("name"):
            name_e.insert(0, d["name"])
        r += 1

        # 教师
        self.form_label(parent, "教师").grid(row=r, column=0, pady=5, sticky=tk.W)
        tea_e = self.form_entry(parent)
        tea_e.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)
        if d.get("teacher"):
            tea_e.insert(0, d["teacher"])
        r += 1

        # 教室
        self.form_label(parent, "教室").grid(row=r, column=0, pady=5, sticky=tk.W)
        loc_e = self.form_entry(parent)
        loc_e.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)
        if d.get("location"):
            loc_e.insert(0, d["location"])
        r += 1

        # 星期多选 — 两排：周一~周四 / 周五~周日
        self.form_label(parent, "星期").grid(row=r, column=0, pady=5, sticky=tk.NW)
        day_container = tk.Frame(parent, bg=COLORS["glass_bg"])
        day_container.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)

        row1 = tk.Frame(day_container, bg=COLORS["glass_bg"])
        row1.pack(anchor=tk.W)
        row2 = tk.Frame(day_container, bg=COLORS["glass_bg"])
        row2.pack(anchor=tk.W, pady=(2, 0))

        selected_days = d.get("days", [])
        day_vars = []
        for i, dn in enumerate(DAY_NAMES):
            var = tk.BooleanVar(value=(i + 1 in selected_days))
            parent_row = row1 if i < 4 else row2
            cb = tk.Checkbutton(parent_row, text=f"周{dn}", variable=var,
                                bg=COLORS["glass_bg"], fg=COLORS["text"],
                                selectcolor=COLORS["glass_cell"],
                                activebackground=COLORS["glass_bg"],
                                font=("微软雅黑", 9))
            cb.pack(side=tk.LEFT, padx=(0, 6))
            day_vars.append(var)
        r += 1

        # 节次输入
        self.form_label(parent, "节次").grid(row=r, column=0, pady=5, sticky=tk.W)
        slot_frame = tk.Frame(parent, bg=COLORS["glass_bg"])
        slot_frame.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)
        slot_start_e = tk.Entry(slot_frame, width=4, bg=COLORS["glass_cell"], fg=COLORS["text"],
                                insertbackground=COLORS["text"], font=("微软雅黑", 10), relief="flat")
        slot_start_e.pack(side=tk.LEFT)
        slot_start_e.insert(0, str(d.get("slot_start", 1)))
        tk.Label(slot_frame, text="~", bg=COLORS["glass_bg"], fg=COLORS["text"],
                 font=("微软雅黑", 10)).pack(side=tk.LEFT, padx=4)
        slot_end_e = tk.Entry(slot_frame, width=4, bg=COLORS["glass_cell"], fg=COLORS["text"],
                              insertbackground=COLORS["text"], font=("微软雅黑", 10), relief="flat")
        slot_end_e.pack(side=tk.LEFT)
        slot_end_e.insert(0, str(d.get("slot_end", 1)))
        r += 1

        # 周次
        self.form_label(parent, "周次").grid(row=r, column=0, pady=5, sticky=tk.W)
        week_e = self.form_entry(parent)
        week_e.grid(row=r, column=1, pady=5, padx=(8, 0), sticky=tk.W)
        week_e.insert(0, d.get("weeks", "1-16"))
        r += 1

        widgets = {
            "name": name_e, "teacher": tea_e, "location": loc_e,
            "day_vars": day_vars,
            "slot_start": slot_start_e, "slot_end": slot_end_e,
            "weeks": week_e,
        }
        return widgets, r

    def _parse_course_form(self, widgets):
        """解析表单数据，返回 (ok, data_dict) 或 (False, error_msg)"""
        name = widgets["name"].get().strip()
        if not name:
            return False, "请输入课程名称"

        selected_days = [i + 1 for i, v in enumerate(widgets["day_vars"]) if v.get()]
        if not selected_days:
            return False, "请至少选择一个星期"

        try:
            slot_start = int(widgets["slot_start"].get().strip())
            slot_end = int(widgets["slot_end"].get().strip())
        except ValueError:
            return False, "节次请输入数字（1-10）"
        if slot_start < 1 or slot_end > 10 or slot_start > slot_end:
            return False, "节次范围无效（1-10）"

        slot_indices = [si for si, s in enumerate(self.slots) if slot_start <= s["num"] <= slot_end]
        if not slot_indices:
            return False, "节次选择错误"

        try:
            ws = widgets["weeks"].get().strip()
            if "-" in ws:
                a, b = map(int, ws.split("-"))
                weeks = list(range(a, b + 1))
            else:
                weeks = [int(x) for x in ws.split(",") if x.strip()]
        except Exception:
            return False, "周次格式错误，如 1-16 或 1,3,5"

        data = {
            "name": name,
            "teacher": widgets["teacher"].get(),
            "location": widgets["location"].get(),
            "days": selected_days,
            "slot_indices": slot_indices,
            "weeks": weeks,
        }
        return True, data

    # ══════════════════════════════════════════
    #  添加课程
    # ══════════════════════════════════════════

    def add_course(self):
        if not self.current_semester:
            messagebox.showwarning("提示", "请先创建学期")
            return

        dlg, c = self.make_dialog("添加课程", "380x420")
        widgets, form_r = self._build_course_form(c)

        def save():
            ok, data = self._parse_course_form(widgets)
            if not ok:
                messagebox.showwarning("提示", data)
                return

            # 同名课程复用信息
            existing = None
            for ec in self.current_semester.get("courses", []):
                if ec.get("name") == data["name"]:
                    existing = ec
                    break

            new_courses = []
            for day in data["days"]:
                for si in data["slot_indices"]:
                    slot = self.slots[si]
                    course = {
                        "id": f"c_{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                        "name": data["name"],
                        "teacher": data["teacher"] or (existing.get("teacher", "") if existing else ""),
                        "location": data["location"] or (existing.get("location", "") if existing else ""),
                        "time": {"day": day, "slot": si, "start": slot["start"], "end": slot["end"]},
                        "weeks": data["weeks"],
                        "color": COLORS["course_color"],
                    }
                    conflicts = self._check_conflict(course)
                    if conflicts:
                        if not self._show_conflict_warning(conflicts, dlg):
                            return
                    new_courses.append(course)

            self.current_semester["courses"].extend(new_courses)
            self.save_data()
            self.update_display()
            dlg.destroy()

        bf = tk.Frame(c, bg=COLORS["glass_bg"])
        bf.grid(row=form_r, column=0, columnspan=2, pady=10)
        self.make_btn(bf, "保存", save, COLORS["accent"]).pack(side=tk.LEFT, padx=4)
        self.make_btn(bf, "取消", dlg.destroy, COLORS["glass_line"]).pack(side=tk.LEFT, padx=4)

    # ══════════════════════════════════════════
    #  编辑课程
    # ══════════════════════════════════════════

    def edit_course(self, course):
        """编辑课程：自动识别连堂分组，加载整组信息，修改后整组更新"""
        # 识别连堂分组
        group = self._find_course_group(course)
        group.sort(key=lambda c: c.get("time", {}).get("slot", 0))

        # 计算分组的节次范围
        group_slots = [c.get("time", {}).get("slot", 0) for c in group]
        min_num = self.slots[min(group_slots)]["num"]
        max_num = self.slots[max(group_slots)]["num"]

        # 计算分组的周次范围
        ws = course.get("weeks", [])
        if ws and ws == list(range(ws[0], ws[-1] + 1)):
            weeks_str = f"{ws[0]}-{ws[-1]}"
        else:
            weeks_str = ",".join(str(x) for x in ws)

        defaults = {
            "name": course.get("name", ""),
            "teacher": course.get("teacher", ""),
            "location": course.get("location", ""),
            "days": [course.get("time", {}).get("day", 1)],
            "slot_start": min_num,
            "slot_end": max_num,
            "weeks": weeks_str,
        }

        dlg, c = self.make_dialog("编辑课程", "380x420")
        widgets, form_r = self._build_course_form(c, defaults)

        def save():
            ok, data = self._parse_course_form(widgets)
            if not ok:
                messagebox.showwarning("提示", data)
                return

            # 冲突检测（排除分组内所有条目）
            for day in data["days"]:
                for si in data["slot_indices"]:
                    test = {"time": {"day": day, "slot": si}, "weeks": data["weeks"]}
                    conflicts = self._check_conflict(test, exclude=group)
                    if conflicts:
                        if not self._show_conflict_warning(conflicts, dlg):
                            return

            # 删旧加新
            group_ids = {id(c) for c in group}
            self.current_semester["courses"] = [
                c for c in self.current_semester["courses"]
                if id(c) not in group_ids
            ]

            for day in data["days"]:
                for si in data["slot_indices"]:
                    slot = self.slots[si]
                    new_course = {
                        "id": f"c_{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                        "name": data["name"], "teacher": data["teacher"],
                        "location": data["location"],
                        "time": {"day": day, "slot": si, "start": slot["start"], "end": slot["end"]},
                        "weeks": data["weeks"], "color": COLORS["course_color"],
                    }
                    self.current_semester["courses"].append(new_course)

            self.save_data()
            self.update_display()
            dlg.destroy()

        def delete():
            name = course.get("name", "")
            count = len(group)
            hint = f"（共{count}节）" if count > 1 else ""
            if messagebox.askyesno("确认", f"删除「{name}」{hint}？"):
                group_ids = {id(c) for c in group}
                self.current_semester["courses"] = [
                    c for c in self.current_semester["courses"]
                    if id(c) not in group_ids
                ]
                self.save_data()
                self.update_display()
                dlg.destroy()

        bf = tk.Frame(c, bg=COLORS["glass_bg"])
        bf.grid(row=form_r, column=0, columnspan=2, pady=10)
        self.make_btn(bf, "保存", save, COLORS["accent"]).pack(side=tk.LEFT, padx=4)
        self.make_btn(bf, "删除", delete, COLORS["red"]).pack(side=tk.LEFT, padx=4)
        self.make_btn(bf, "取消", dlg.destroy, COLORS["glass_line"]).pack(side=tk.LEFT, padx=4)

    # ══════════════════════════════════════════
    #  学期管理
    # ══════════════════════════════════════════

    def manage_semesters(self):
        dlg, c = self.make_dialog("管理学期", "380x320")
        lb = tk.Listbox(c, bg=COLORS["glass_cell"], fg=COLORS["text"],
                        selectbackground=COLORS["accent"], font=("微软雅黑", 10),
                        relief="flat", selectmode=tk.SINGLE)
        lb.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        for s in self.data["semesters"]:
            lb.insert(tk.END, s["name"])

        def add_semester():
            ad, ac = self.make_dialog("添加学期", "320x220")
            self.form_label(ac, "学期名称").grid(row=0, pady=4, sticky=tk.W)
            ne = self.form_entry(ac)
            ne.grid(row=0, column=1, pady=4, padx=(8, 0))

            self.form_label(ac, "开始日期").grid(row=1, pady=4, sticky=tk.W)
            de = self.form_entry(ac)
            de.grid(row=1, column=1, pady=4, padx=(8, 0))
            de.insert(0, datetime.now().strftime("%Y-%m-%d"))

            self.form_label(ac, "总周数").grid(row=2, pady=4, sticky=tk.W)
            we = self.form_entry(ac)
            we.grid(row=2, column=1, pady=4, padx=(8, 0))
            we.insert(0, "16")

            def save_s():
                name = ne.get().strip()
                if not name:
                    messagebox.showwarning("提示", "请输入学期名称", parent=ad)
                    return
                try:
                    tw = int(we.get())
                except Exception:
                    tw = 16
                sem = {
                    "name": name, "startDate": de.get(), "totalWeeks": tw, "courses": [],
                }
                self.data["semesters"].append(sem)
                self.save_data()
                self.current_semester = sem
                self.calculate_current_week()
                self.update_display()
                ad.destroy()
                dlg.destroy()

            bf = tk.Frame(ac, bg=COLORS["glass_bg"])
            bf.grid(row=3, column=0, columnspan=2, pady=6)
            self.make_btn(bf, "保存", save_s, COLORS["accent"]).pack(side=tk.LEFT, padx=4)
            self.make_btn(bf, "取消", ad.destroy, COLORS["glass_line"]).pack(side=tk.LEFT, padx=4)

        def delete_s():
            sel = lb.curselection()
            if not sel:
                messagebox.showwarning("提示", "请先选择学期", parent=dlg)
                return
            s = self.data["semesters"][sel[0]]
            if messagebox.askyesno("确认", f"删除「{s['name']}」？", parent=dlg):
                self.data["semesters"].pop(sel[0])
                self.save_data()
                self.current_semester = self.data["semesters"][0] if self.data["semesters"] else None
                self.calculate_current_week()
                self.update_display()
                dlg.destroy()

        bf = tk.Frame(c, bg=COLORS["glass_bg"])
        bf.pack(pady=(6, 0))
        self.make_btn(bf, "添加", add_semester, COLORS["accent"]).pack(side=tk.LEFT, padx=4)
        self.make_btn(bf, "删除", delete_s, COLORS["red"]).pack(side=tk.LEFT, padx=4)
        self.make_btn(bf, "关闭", dlg.destroy, COLORS["glass_line"]).pack(side=tk.LEFT, padx=4)

    # ══════════════════════════════════════════
    #  导入 / 导出
    # ════════════════════════════════════════

    # ══════════════════════════════════════════
    #  课表设置（配置节数和时间）
    # ══════════════════════════════════════════

    def schedule_settings(self):
        dlg, c = self.make_dialog("课表设置", "380x460")

        tk.Label(c, text="配置每天的节数和每节课的起止时间",
                 bg=COLORS["glass_bg"], fg=COLORS["text_dim"],
                 font=("微软雅黑", 9)).pack(anchor=tk.W, pady=(0, 6))

        list_frame = tk.Frame(c, bg=COLORS["glass_bg"])
        list_frame.pack(fill=tk.BOTH, expand=True)

        lb = tk.Listbox(list_frame, bg=COLORS["glass_cell"], fg=COLORS["text"],
                        selectbackground=COLORS["accent"], font=("微软雅黑", 9),
                        relief="flat", highlightthickness=0)
        lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        def refresh_list():
            lb.delete(0, tk.END)
            for s in self.slots:
                start_min = _time_to_min(s["start"])
                if start_min < 720:
                    period = "上午"
                elif start_min < 1140:
                    period = "下午"
                else:
                    period = "晚上"
                lb.insert(tk.END, f"  {s['num']}节  {s['start']}-{s['end']}  [{period}]")

        refresh_list()

        edit_frame = tk.Frame(c, bg=COLORS["glass_bg"])
        edit_frame.pack(fill=tk.X, pady=(8, 0))

        tk.Label(edit_frame, text="开始", bg=COLORS["glass_bg"], fg=COLORS["text"],
                 font=("微软雅黑", 9)).grid(row=0, column=0, padx=2)
        start_e = tk.Entry(edit_frame, width=6, bg=COLORS["glass_cell"], fg=COLORS["text"],
                           insertbackground=COLORS["text"], font=("微软雅黑", 10), relief="flat")
        start_e.grid(row=0, column=1, padx=2)
        start_e.insert(0, "08:00")

        tk.Label(edit_frame, text="时长(分)", bg=COLORS["glass_bg"], fg=COLORS["text"],
                 font=("微软雅黑", 9)).grid(row=0, column=2, padx=2)
        dur_e = tk.Entry(edit_frame, width=4, bg=COLORS["glass_cell"], fg=COLORS["text"],
                         insertbackground=COLORS["text"], font=("微软雅黑", 10), relief="flat")
        dur_e.grid(row=0, column=3, padx=2)
        dur_e.insert(0, "45")

        def add_slot():
            try:
                sh, sm = map(int, start_e.get().strip().split(":"))
                dur = int(dur_e.get().strip())
            except Exception:
                messagebox.showwarning("提示", "时间格式 HH:MM，时长为分钟数", parent=dlg)
                return
            start_min = sh * 60 + sm
            end_min = start_min + dur
            end_h, end_m = divmod(end_min, 60)
            self.slots.append({
                "num": len(self.slots) + 1,
                "start": f"{sh:02d}:{sm:02d}",
                "end": f"{end_h:02d}:{end_m:02d}",
            })
            self.slots.sort(key=lambda s: _time_to_min(s["start"]))
            for i, s in enumerate(self.slots):
                s["num"] = i + 1
            refresh_list()
            next_start = end_min + 10
            nh, nm = divmod(next_start, 60)
            start_e.delete(0, tk.END)
            start_e.insert(0, f"{nh:02d}:{nm:02d}")

        def del_slot():
            sel = lb.curselection()
            if not sel:
                return
            self.slots.pop(sel[0])
            for i, s in enumerate(self.slots):
                s["num"] = i + 1
            refresh_list()

        def save_settings():
            self._save_slots()
            self.current_period = self._get_current_period()
            self._highlight_period_tab()
            self.update_display()
            dlg.destroy()

        bf = tk.Frame(c, bg=COLORS["glass_bg"])
        bf.pack(fill=tk.X, pady=(8, 0))
        self.make_btn(bf, "添加节次", add_slot, COLORS["accent"]).pack(side=tk.LEFT, padx=2)
        self.make_btn(bf, "删除选中", del_slot, COLORS["red"]).pack(side=tk.LEFT, padx=2)
        self.make_btn(bf, "恢复默认", lambda: self._reset_slots(refresh_list), COLORS["glass_line"]).pack(side=tk.LEFT, padx=2)

        bf2 = tk.Frame(c, bg=COLORS["glass_bg"])
        bf2.pack(fill=tk.X, pady=(6, 0))
        self.make_btn(bf2, "保存", save_settings, COLORS["accent"]).pack(side=tk.LEFT, padx=2)
        self.make_btn(bf2, "取消", dlg.destroy, COLORS["glass_line"]).pack(side=tk.LEFT, padx=2)

    def _reset_slots(self, refresh_fn):
        self.slots = [dict(s) for s in DEFAULT_SLOTS]
        refresh_fn()

    def import_data(self):
        fp = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if fp:
            try:
                with open(fp, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                if "semesters" in d:
                    self.data["semesters"].extend(d["semesters"])
                    self.save_data()
                    if not self.current_semester and self.data["semesters"]:
                        self.current_semester = self.data["semesters"][0]
                    self.update_display()
            except Exception as e:
                messagebox.showerror("错误", str(e))

    def export_data(self):
        fp = filedialog.asksaveasfilename(defaultextension=".json",
                                          filetypes=[("JSON", "*.json")])
        if fp:
            try:
                with open(fp, 'w', encoding='utf-8') as f:
                    json.dump(self.data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                messagebox.showerror("错误", str(e))
