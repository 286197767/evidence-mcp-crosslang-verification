# 跨编程语言一致性验证报告（Wire v0.1 → v0.1.1）

## 1. 实验结论（先看这个）

| 指标 | 第 1 轮（SPEC v0.1） | 第 2 轮（SPEC v0.1.1，修正后） |
|---|---|---|
| 判定内核（247 组 × 8 语言） | 7 个独立实现各 245/247 | **1976/1976（8×247 全一致）** |
| 适配器 assessment（12 例 × 8 语言） | 7 个独立实现各 10/12 | **96/96（8×12 全一致）** |
| 适配器 bundle 五闸门（12 例 × 8 语言） | 10–11/12 | 10–12/12（差异仅在 2 个异常场景的规范开放点） |
| JSON wire round-trip | 全部不变 | 全部不变 |

**一句话**：五闸门判定内核的 wire 契约已经足够精确，8 种语言（动态脚本 / JS / JVM / .NET / 系统语言）仅凭文档独立实现即可得到完全一致的判定；跨语言验证真正抓到的不是「库逻辑 bug」，而是**规范文档自身的一处错误**和**异常态下两处未规定的开放点**。

---

## 2. 实验设计

- **唯一规范来源**：`SPEC.md`（语言无关，不暴露 `evidence_mcp` 源码或 oracle 答案）+ `vectors/vectors.json` + `vectors/cases/*.csv`。
- **独立实现者**：7 个独立子智能体，分别实现 TypeScript、Java、C#、Go、Rust、C、C++；Python 基线由主控按同一 SPEC 实现，判定内核调用 `evidence_mcp 0.1.0` 公开 API 作为 oracle。全程禁止读取 Python 源码、禁止联网、禁止第三方包/模块。
- **输入向量**：
  - 243 组五闸门穷举（`source_exhausted` 三态 × `record_errors` ∈ {0,1,null} × 其余三态）+ 2 组终态 + 2 组构造守卫 = **247 组**。
  - 12 个接收完整性适配器场景：正常、缺帧、坏 payload、无时间戳损坏行、上限截断、采集器错误、文件缺失、拒绝访问、零命中覆盖已证、窗口超出心跳覆盖、同槽位重复帧、半开边界单槽位。
- **比对方式**：主控 `harness.py` 逐语言调用 `adapters/<lang>/run.sh`（stdin JSON → stdout JSON），比对 assessment 五字段、error 有无、bundle 五闸门，并做 JSON 序列化往返不变性检查。

### 工具链与实现体量

| 语言 | 版本 | 实现文件 | 行数 | 标准库 JSON |
|---|---|---|---:|---|
| Python | 3.13.14 | `adapters/python/main.py` | 208 | 有 |
| TypeScript | Node 22.23.4（`--experimental-strip-types`） | `adapters/ts/main.ts` | 668 | 有 |
| Java | 21.0.10（Zulu） | `adapters/java/Main.java` | 1166 | 无，手写解析器 |
| C# | .NET 10.0.402 | `adapters/cs/Program.cs` | 926 | 有（System.Text.Json） |
| Go | 1.27.5 | `adapters/go/main.go` | 352 | 有 |
| Rust | 1.101.0（gnu） | `adapters/rust/src/main.rs` | 1383 | 无，手写解析器 |
| C | GCC 16.2.0（MinGW-W64 UCRT） | `adapters/c/main.c` | 1355 | 无，手写解析器 |
| C++ | G++ 16.2.0（MinGW-W64 UCRT） | `adapters/cpp/main.cpp` | 496 | 无，手写解析器 |

> 注：Go / Rust / MinGW-w64 工具链原本未安装，按代理规程下载到 `F:\WorkBuddy\toolchains\`（不占 C 盘），MinGW 包经官方 sha256 校验一致。

---

## 3. Findings

### F1（规范缺陷，已修正）——终态 `is_truncated` 的取值

**现象**：第 1 轮中 7 个非 Python 实现在 `g-term-failed`、`g-term-denied`、`a-07`、`a-08` 上整齐返回 `is_truncated=true`，而参考库返回 `false`，导致判定内核 245/247、适配器 10/12。

**根因**：不是实现者集体犯错，而是 **SPEC v0.1 第 3.1 节写错了**——初版写成 `is_truncated = true`，7 个独立实现全部忠实照文档实现；参考库 `assess_completeness(..., terminal_status=...)` 实际返回 `is_truncated=False`。语义上也有所讲：failed/denied 是明确终态，不是「本次只拿了一部分」。

**处理**：保存第 1 轮证据 `results/report_round1.json`，将 SPEC 修正为 v0.1.1（`is_truncated=false`），同步 7 个实现对应单行，重跑得到 247/247 与 12/12。

**价值**：单一语言自测无法发现文档错误（每个实现都「符合」自己的理解）；跨语言独立实现把文档与参考实现的偏差直接放大成 7 票一致的差异。这是本实验最硬的收获。

### F2（开放点）——`# CAPTURE_ERROR` 下 `scope_coverage_proven` 是 `false` 还是 `null`

场景 `a-06`：TS / Java / Rust 给出 `null`（源已失败，无法判断覆盖），Python / C# / Go / C / C++ 给出 `false`（窗口未获证明）。

两派判定结果都落在 `source_scan_incomplete`（优先级 2 先命中），**assessment 完全一致**；但 bundle 语义不同：「已知未覆盖」vs「无法判断」，在收据审计与跨语言交换中不等价。建议上游明确：源失败时覆盖闸门应固定为 `null` 还是 `false`。

### F3（开放点）——`terminal_status=failed` 时其余闸门取值

场景 `a-07`（文件不存在）：`results_exhausted` 出现 `true` / `false` / `null` 三种选择，`cap_has_more` 出现 `false` / `null` 两种，`scope_coverage_proven` 出现 `false` / `null` 两种。

终态优先保证了 assessment 一致，但 wire 级 bundle 不一致。建议规范给出「终态失败模板」：例如强制 `source_exhausted=false`、其余闸门一律 `null`，或规定必须全量填 `false`。

### F4（开放点）——异常行归属与证明引用格式

- 无时间戳损坏行归属：各实现分别选择「归属最近前序时间戳」「归属最近后序」「按两侧最近时间戳区间与窗口重叠判断」「全窗口计错」「全文件无时间戳则不计」。
- 同槽位重复帧：7 个实现一致选择「不计入 `record_errors`，但令 `scope_coverage_proven=false`」，与 Python 基线一致。
- `basis_refs` 格式：各语言按 `file:` / `slots:` / `heartbeat:` / `record_errors:` 四段式，但具体字符串粒度不同。

本批 12 例 assessment 未受 F4 影响，但若要把收据跨语言持久化并逐字段比对，需上游统一或给出「允许的实现集合」。

### F5（通过项）——三态与反极性可移植性

8 种语言分别用 `Option<bool>`、`bool?`、`*bool`、`Tri` 枚举、`Boolean`/`Long` 装箱、`None` 表达三态，没有一种把 `null` 降级为 `false`/`0`；`record_errors` 对 `1.0`、`true`、`"0"`、`-1` 的拒绝在 8 种语言全部生效；`cap_has_more` 的反转极性（`false` 唯一通过）与 `result_limit_reached` 的两种 basis（`result_limit_reached` / `result_limit_unknown`）全部一致。243 组穷举中仅 1 组 `complete`，8 种语言落在同一组。

### F6（工程成本）——标准库无 JSON 的语言需手写解析器

Java / C / C++ / Rust 各自手写递归下降 JSON 解析器与 RFC 3339 日历校验（含闰年、控制字符、UTF-8 与 `\uXXXX` 代理对），合计增加数百行与主要调试成本。若协议要推广为跨语言标准，建议发布**官方 wire schema + 官方测试向量 + 构造守卫用例**，避免每个语言重复造轮子。

### F7（语言层坑摘录）

- **Java**：`Boolean` 不是 `Number`，天然避开 Python `bool` 是 `int` 子类的陷阱；但必须区分整数字面量与 `1.0`，并用 `!Boolean.TRUE.equals(x)` 覆盖 `false` 与 `null`。
- **C#**：`bool? != false` 的提升比较天然把 `null` 判为真，保住三态；`JsonElement.TryGetInt64` 拒绝 `3.0`/`1e3`；`DateTimeOffset.TryParse` 过松，须手动正则+日历校验。
- **Go**：`*bool` / `*int` 表达三态，`json.Number` 或 `RawMessage` 区分缺失、null 与浮点。
- **Rust**：`Option<bool>` / `Option<i64>`；手写解析器需保留 Int 与 Float 字面量区别（`1.0` 不是整数）。
- **C**：用 `Tri` 三态枚举 + `{has_err, err}`；Windows stdout 默认文本模式会做 CRLF 转换，须 `_setmode(_O_BINARY)`；MinGW 无 `timegm`，自行 days-from-civil。
- **C++**：`std::optional` 表达三态；`optional != false` 同样把 `nullopt` 判为真。
- **TypeScript**：`typeof true !== "number"` + `Number.isInteger` 拒绝布尔/小数/负数；严格 RFC3339 与日历校验。

---

## 4. 复跑方式

```bash
python -B "F:/WorkBuddy/evidence-mvp-crosslang/harness.py"
```

前置：本机需有 Python + `evidence-mcp 0.1.0`、Node 22、Java 21、.NET 10，以及 `F:\WorkBuddy\toolchains\` 下的 Go/Rust/MinGW（各语言 `run.sh` 已写死工具链路径或自动编译）。

输出：
- `results/report.json`：第 2 轮汇总与差异明细
- `results/report_round1.json`：第 1 轮（SPEC v0.1）差异证据
- `results/<lang>.json`：8 种语言各自的 259 条完整输出与 notes

---

## 5. 对协议作者的结论

1. **判定内核可以跨语言无歧义复现**：给定明确的五闸门三态、反极性、优先级、basis 字符串与构造守卫，8 种语言独立实现达到 1976/1976 + 96/96 一致。
2. **必须补一条规范**：终态 failed/denied 的 `is_truncated=false`（本次由跨语言验证抓出）。
3. **必须补两条开放点规定**：源失败时 `scope_coverage_proven` 的取值；终态失败时其余闸门的模板。
4. **适配器只做接收判断**的边界在 8 种实现中均被遵守：没有任何实现读取 payload 数值做业务判定（如是否 >80 ℃）。
