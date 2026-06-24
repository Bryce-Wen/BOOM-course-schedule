#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOOM课程表 - 主程序入口
"""

import tkinter as tk
from app import CourseScheduleApp

def main():
    """主函数"""
    root = tk.Tk()

    # 创建应用实例
    app = CourseScheduleApp(root)

    # 运行主循环
    root.mainloop()

if __name__ == "__main__":
    main()