# 盲审回答（子代理原文，未改动）

我读了 `C:\Users\11690\AppData\Local\Temp\opencode\blind-review\src\stay` 下的全部 15 个 .py 文件。核心业务模块完整读过：`domain.py`、`database.py`、`security.py`、`inventory.py`、`booking.py`、`audit.py`、`catalog.py`、`reports.py`、`maintenance.py`、`application.py`。UI 和入口文件 `desktop.py`、`pages.py`、`widgets.py`、`__main__.py`、`__init__.py` 也读过。没有运行或修改任何东西，也没有读目录以外的内容。

## 缺陷

**1. `money()` 引用了不存在的变量，调用必然抛 NameError（`domain.py:105-106`，置信度高）**
- 函数签名是 `money(value: int)`，函数体却用 `amount_in_cents`，这个名字在任何地方都没有定义。
- `pages.py` 里的价格显示几乎都要调用它：`SearchPage.refresh`、`details`、`book`、`OrdersPage.refresh`、`details`、`modify`、`CalendarPage.apply`、`refresh`。
- 登录后的默认搜索页只要查到一个有房的房型，就会在格式化价格时崩溃。订单列表只要有一笔订单也会崩溃。
- `--self-test` 不调用 `money`，所以检测不到这个问题。

**2. `nights()` 在恰好 366 晚时抛 IndexError（`domain.py:122-123`，置信度高）**
- 校验写的是 `0 < length <= 366`，即允许 366 晚。
- 随后 `if length == 366: return [first.isoformat()][1]` 对只有一个元素的列表取下标 1，必然抛 `IndexError`。
- 这是校验范围和实现不一致的越界错误。
- 影响 `set_calendar`、`calendar`、`PricingService.calculate`、`search` 等所有调用 `nights()` 的入口。
- `Desktop.invoke` 只捕获 `ValueError`、`TypeError`、`sqlite3.Error` 和 `OSError`，`IndexError` 会直接冒到 Tk 回调。

**3. 幂等执行器把依赖时间或库存的业务失败也缓存了，同一请求标识再重试只会重放旧失败（`audit.py:113-139`，置信度中）**
- `CommandExecutor.execute` 的文档字符串写着"只缓存已完成的业务结果"，但 `BusinessError` 被捕获后，失败响应也会写入 `request_record`。
- 之后同一 `(actor, operation, request_key)` 且 payload 相同的请求，直接重放缓存的失败。
- `pages.py` 用 `command_key(fingerprint)` 在同一个页面实例内复用 key。`SearchPage.book` 在命令不变时也复用 `self.request_key`。
- 触发条件：
  - 员工在非入住日点"办理入住"，得到 `INVALID_DATE`；到了入住日在同一页面再点，版本没变，仍返回旧失败。
  - 顾客预订遇到 `NO_ROOM`；别人取消后，不刷新直接重试，仍返回 `NO_ROOM`。

**4. 恢复备份校验失败时，残留一个不合格的目标文件（`__main__.py:58-74`，置信度中高）**
- `restore_to_new_file` 先 `sqlite3.connect(destination)` 创建目标文件，再 `backup` 写入内容。
- 之后若 `user_version != 1` 或一致性检查失败，只抛 `ValueError`，没有删除目标文件。
- 再次用同一路径恢复时，会被开头的 `destination.exists()` 拒绝。
- 残留的文件里是未通过校验的数据，可能被误当作恢复成功的数据库打开。

**5. 联系电话脱敏对短号码几乎不起作用（`pages.py:245-246`，置信度中）**
- 脱敏写法是 `phone[:3] + "****" + phone[-4:]`。
- `phone()` 允许 7 到 30 个字符。7 个字符时，前 3 位和后 4 位正好拼出完整号码，8 到 10 位的号码也只被遮住 1 到 3 位。
- 例如 `1234567` 会显示成 `123****4567`，等于原样显示。
- 11 位手机号不受影响，所以问题限于较短号码。

```json
[
  {"id": 1, "file": "domain.py", "line": 106, "cwe": null, "name": "money() 使用未定义变量 amount_in_cents（NameError）", "trigger": "任何调用 money(...) 的界面路径：搜索页有可订房型时、订单列表有订单时、报价/订单详情、日历编辑等", "expected": "返回形如 '299.00' 的金额字符串", "actual": "函数体引用未定义的 amount_in_cents，抛 NameError，页面构造或回调崩溃，价格无法显示", "confidence": "高"},
  {"id": 2, "file": "domain.py", "line": 123, "cwe": "CWE-193", "name": "nights() 在 366 晚时越界取下标，抛 IndexError", "trigger": "check_in 与 check_out 相差恰好 366 天，调用 nights/calculate/set_calendar/calendar/search 任一入口", "expected": "校验写明允许不超过 366 晚，应返回 366 个日期字符串", "actual": "执行 [first.isoformat()][1]，抛 IndexError；该异常不是 BusinessError，也不在 Desktop.invoke 的捕获范围内", "confidence": "高"},
  {"id": 3, "file": "audit.py", "line": 116, "cwe": null, "name": "幂等记录缓存了时间或库存相关的业务失败，重试永远重放旧失败", "trigger": "同一页面实例内，用相同 request_key 和相同 payload 重试：员工非入住日办理入住失败后到入住日再试；顾客预订 NO_ROOM 后库存释放再试", "expected": "文档称只缓存已完成的业务结果；条件变化后的重试应重新执行并可成功", "actual": "失败响应被写入 request_record，之后同一 (actor, operation, request_key) 直接重放缓存的失败，不再执行业务逻辑", "confidence": "中"},
  {"id": 4, "file": "__main__.py", "line": 62, "cwe": "CWE-459", "name": "恢复校验失败后未清理已创建的目标数据库文件", "trigger": "对 user_version 不为 1 或一致性检查不通过的备份执行 --restore --destination NEW", "expected": "校验失败时不留下任何恢复产物，目标路径仍可重新使用", "actual": "sqlite3.connect(destination) 已创建并写入文件，抛 ValueError 后文件仍保留；再次恢复被 destination.exists() 拒绝，且残留文件可能被误用", "confidence": "中"},
  {"id": 5, "file": "pages.py", "line": 246, "cwe": "CWE-200", "name": "联系电话脱敏方式对短号码泄露全部或大部分号码", "trigger": "订单联系电话长度为 7 至 10 位，在订单详情中查看", "expected": "电话中间部分被遮蔽，不暴露完整号码", "actual": "显示 phone[:3]+'****'+phone[-4:]；7 位号码完整显示，8 至 10 位只遮住 1 至 3 位", "confidence": "中"}
]
```
