# analyze 目录说明

项目是 Python，实验指导书示例里的 Cppcheck 只分析 C/C++，**不能用于本项目，因此没有 `CppCheck/` 目录，也没有伪造它的结果**。
指导书允许“根据项目使用的语言选择静态分析工具”，本次用两个 Python 静态分析器代替：

| 实验要求的类型 | 本项目使用的工具 | 目录 |
| --- | --- | --- |
| 静态分析工具 | Pylint 4.1.3、Bandit 1.9.4 | `Pylint/`、`Bandit/` |
| 大语言模型 | OpenCode 中的 GPT-6.2 Sol，分为“有提示的审查”和“盲审” | `ChatGPT/` |
| 形式化工具 | ESBMC 8.8（WSL Ubuntu 24.04），另用 Z3 5.5 | `ESBMC/`、`Z3/` |

每个工具目录下的 `true_positive.json` 记录真实缺陷报告，`false_positive.json` 记录误报，原始输出在 `scan-*.json`、`raw/` 或 `proof-*.json`。

## 被检查的三种代码版本

| 版本 | 来源 | 用途 |
| --- | --- | --- |
| `baseline` | LAB3 提交的源码（`analyze/baseline.py` 用 `repairs.patch` 反向重建，已逐字节核对相同） | 查找 LAB3 中真实存在的缺陷 |
| `injected` | baseline + `analyze/inject.py` 植入 P1、P2、P3 | 实验要求“主动植入缺陷”，检查各工具能否发现 |
| `fixed` | `project/`（修复之后） | 确认缺陷消失、没有新增问题 |

## 植入的缺陷（三处，均为临时副本，不进入 `project/`）

| 编号 | 位置 | 内容 | 类别 |
| --- | --- | --- | --- |
| P1 | `domain.py::nights` | 恰好 366 晚时返回 `[first.isoformat()][1]` | 越界下标（CWE-129） |
| P2 | `domain.py::money` | 函数体引用未定义变量 `amount_in_cents` | 未定义变量 |
| P3 | `inventory.py::replace` | 停售保护条件改成恒真的 `(?=?)` | 业务规则被绕过 |

## 各工具对植入缺陷的结果

| 缺陷 | Pylint | Bandit | Z3 | ESBMC | 模型（盲审） | 模型（有提示） | Atheris 模糊测试 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 越界下标 | 发现 | 未发现 | 不适用 | 发现 | 发现 | 发现 | 发现并复现 |
| P2 未定义变量 | 发现 | 未发现 | 不适用 | 见下方说明 | 发现 | 未纳入候选 | 不适用 |
| P3 停售保护失效 | 未发现 | 未发现 | 发现 | 发现 | **漏报** | 未纳入候选 | 不适用 |

- Bandit 对三个植入缺陷都没有新增报告（基线与植入版都是 9 条，一条都不多）。它面向安全问题，不检查这类逻辑错误。
- ESBMC 对 P2：Python 前端遇到未定义变量只输出 `WARNING` 并继续，**验证结果是 SUCCESSFUL，不能算发现**；改成整数模型后它会直接报 `ERROR: Variable ... is not defined`，也不是验证结论。所以 ESBMC 在 P2 上记为“没有给出缺陷结论”。
- ESBMC 无法加载整个项目（sqlite3、tkinter 等不在它支持的 Python 子集内），所以 `ESBMC/build_models.py` 从**真实源码的文本**生成三个小模型（日期区间、金额格式、库存守卫），详见 `ESBMC/README.md`。这是该工具的真实限制。

## 复现

```powershell
python analyze/run_tools.py            # Pylint + Z3，三种版本各跑一遍
python analyze/ESBMC/build_models.py build
python analyze/ESBMC/build_models.py run     # 需要 WSL 中的 ESBMC，原始输出在 ESBMC/raw
python analyze/make_patch.py           # 修改 project/src 后重新生成 repairs.patch
```
