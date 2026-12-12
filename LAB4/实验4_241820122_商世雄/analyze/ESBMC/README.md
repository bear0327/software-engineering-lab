# ESBMC 使用说明

- 版本：ESBMC 8.8.0 64-bit x86_64 linux，来自官方 release `v8.8` 的 `esbmc-linux.zip`，在 WSL（Ubuntu 24.04）中运行。
- 命令：`esbmc <model>.py --unwind 3 --no-unwinding-assertions`，完整命令行见 `raw/run.sh`，每个模型的原始输出见 `raw/*.out`。

## 为什么要建模

ESBMC 的 Python 前端只支持 Python 的一个子集。本项目用到 `sqlite3`、`tkinter`、`datetime`、`Decimal`、
`dataclass` 等，无法直接把整个项目交给它。所以只对**纯计算的三个函数**建模，且模型**不是手写的缺陷版本**，
而是 `build_models.py` 从 `domain.py`、`inventory.py` 的真实文本里提取、再用同一份 `inject.py` 植入后生成的：

| 模型 | 取自 | 检查的性质 |
| --- | --- | --- |
| `nights` | `domain.py::nights` 的 366 晚分支 | 合法范围内不得抛出未捕获异常，返回数量等于晚数 |
| `money` / `money_fstring` | `domain.py::money` | 函数体只能使用自己的参数 |
| `stock` | `inventory.py::replace` 的 SQL 守卫条件 | 停售的一晚，占用量不得增加 |

## 结果

| 模型 | 植入版 | 修复版 |
| --- | --- | --- |
| `nights` | **FAILED**：`night_count.assertion.2 uncaught exception: IndexError` | 26 项性质全部通过 |
| `stock` | **FAILED**：反例 supply=1000, reserved=0, delta=1000, sold_out=1 | SUCCESSFUL |
| `money`（整数模型） | 前端报 `ERROR: Variable 'amount_in_cents' is not defined`，**没有验证结论** | SUCCESSFUL |
| `money_fstring`（原样 f-string） | `WARNING` 后 **VERIFICATION SUCCESSFUL（漏报）** | SUCCESSFUL |

## 必须说明的局限

1. 这是对三个函数的**建模验证**，不是对整个项目的验证。模型与源码是否一致，靠 `build_models.py` 的文本提取保证，
   而不是靠 ESBMC 自己证明。
2. `--no-unwinding-assertions` 让它在展开深度之外不再报“展开不足”。`nights` 的结果因此只覆盖这个展开深度；
   修复版 `money_fstring` 的输出里就带有 ESBMC 自己的提示：“结果只在该上界内成立”。
3. `money_fstring` 的漏报说明：f-string 内的未定义变量被前端降级成警告。真正发现这个缺陷的是 Pylint（`E0602`）。
4. 尝试过 `--no-library`，ESBMC 8.8 在该选项下直接 `SIGSEGV`（内部错误，不是验证结果），已去掉该选项重跑。
