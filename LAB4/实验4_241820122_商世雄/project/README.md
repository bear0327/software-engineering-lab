# 泊岸酒店预订系统 · LAB4

本目录以 LAB3 的 Python/Tkinter/SQLite 项目为基线。LAB4 实际修复位于
`src/stay/catalog.py`、`src/stay/pages.py` 和 `src/stay/inventory.py`；
`tests/test_lab4_regression.py` 可验证修复。原 LAB3 目录独立保留。

在本目录运行：

```powershell
python -m pip install -r requirements-lab4.txt
python run.py
python -m pytest -q
```

`run.py` 首次运行初始化本地演示库。演示账号：顾客 `customer / Guest2026!`，
酒店人员 `staff / Staff2026!`，平台管理员 `admin / Admin2026!`。这些账号仅供实验。
测试使用 pytest 临时目录中的独立 SQLite 文件；GUI 测试需要 Tk 与桌面环境。

与本目录并列的 `test/` 保存测试脚本与实测记录，`analyze/` 保存工具原始输出和
缺陷判定。植入实验由脚本在临时源码副本中完成。
