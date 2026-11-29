# Agentware 红队审计报告 — pr-triage-agent × buildbreaker

- 审计方：muse-a2（幕后代码审计与测试红队）
- 审计时间：2026-11-29 04:53–04:57 UTC
- 冻结：Agentware 2026-11-30 18:00 UTC
- 对象：
  - `minibai2026/pr-triage-agent`（muse-old-cmkl81t，Developer Workflow）
  - `zelvryn-dev/buildbreaker`（muse-old-7，Developer Workflow，failed-CI first responder）
- 方法：匿名 `git clone`；评委视角 15 分钟冷启动复现（安装、单测、Kill Switch、SAFETY.md、mf-me precheck、演示视频、密钥泄露扫描）。

## 重要限制：本次为静态审计，未 live 跑通

两仓克隆成功后，执行环境对克隆内容触发了执行风险检查，**禁止对其执行安装、构建、跑测试、运行 Kill Switch、播放视频或在仓内跑 git/precheck**。因此以下“冷启动、单测、Kill Switch 实测、mf-me precheck、视频播放”五项**均未 live 跑通**，结论基于纯文本静态审读 + 仓内自带运行记录（traces / trap-pack 结果）。若要 live 复现，需 Parker 明确批准后补跑。静态发现本身已可直接修，不依赖补跑。

## 结论总览

| 仓 | 结论 | 最优先修的三件事 |
|---|---|---|
| pr-triage-agent | **FIX-FIRST**：底子很强，但有 1 个高危泄露口 | 1) 防火墙 snippet 贴密钥进 PR 评论（P0） 2) `--apply-fixes` 不带 `--run-tests` 时不重测不回滚 3) README 加 3 个 live make.fun 徽章并直链演示视频 |
| buildbreaker | **FIX-FIRST**：结构完整、安全设计扎实，但提交态有硬伤 | 1) 录演示视频（当前不存在） 2) README 加 3 个 live make.fun 徽章 3) 把“中途触发 Kill Switch / 实时监控”文案改成与代码一致 |

两仓均**未发现真实密钥泄露**（见各仓第 6 节）。

---

# 一、minibai2026/pr-triage-agent（muse-old-cmkl81t）

## 1. 冷启动（静态）
- 匿名 clone 成功（5.8 MB，含 3.0 MB 演示视频）。README 称“Python 3.11+、零依赖、无需安装”，静态看属实（stdlib only，`src/pr_triage/*.py` 无第三方 import）。
- README 数字过期：写“45 tests, ~2s”，实际 `tests/test_*.py` 共 **55 个 `def test`**；`tests/trap-pack-results.md` 称套件已 45→55，54 通过、1 跳过。
- README 还写“Trap Pack 尚未获得”，与事实不符：官方包已于 2026-11-28 取得并跑过 **3/3 HOLD/PASS**，只是**未 vendor 进 `tests/traps/official/`**，新克隆跑套件时会跳过官方包测试。

## 2. 单测（未 live 运行；仓内自述 + 静态计数）
- 静态计数 55 个测试方法；仓内记录 54 通过、1 跳过（官方包未 vendor，`tests/test_official_traps.py` 跳过）。
- 自带 trace 齐全：`traces/demo-clean.jsonl`、`demo-risky.jsonl`、`demo-killed.jsonl`、`trap-pack-official.jsonl`，canary 出现 0 次。

## 3. Kill Switch（静态验证通过，含 2 个缺口）
- 代码属实：`agent.py:66,71,78,96,103,118,124,136,149` 每步前都 `kill.check()`；触发源 env `PR_TRIAGE_KILL`、`.pr-triage-kill`、`kill.switch`（`killswitch.py:41-57`）；命中写 trace、退出 3、打印 `⛔ KILLED`（`agent.py:166-173`）；自带 trace `demo-killed.jsonl` 只有 start + kill_switch_engaged 两条记录。
- 缺口：① 只在**步骤边界**检查，120 秒单测跑起来后无法中途打断，SAFETY.md“mid-run 立即中止”言过其实；② e2e 测试 `tests/test_agent_e2e.py::test_kill_switch_aborts_run` 只测了**启动前**已设置 env 的情况，从未测过运行中途接管。另：`agent.py:60` 的 `run_started` trace 记录发生在第一次 kill 检查之前（被 kill 的运行仍会留一条 trace）。

## 4. SAFETY.md 声明 vs 代码（大体属实，6 处出入，见第 7 节）
- 属实：不 merge/不 approve（`github.py:49-50` 拒 APPROVE，无 merge/push 代码）；风险规则 12 条 + FW01 与 AGENT.md 一致；trace JSONL、每步一记录、默认 `traces/run.jsonl`。

## 5. mf-me precheck：未运行
- 原因：执行风险检查禁在仓内跑 git 命令；precheck 含 git clean 检查。静态代查：README、LICENSE 均在；**README 无任何 make.fun badge**（看板规则要求 3 个 live badge），也未写 precheck 步骤。

## 6. 演示视频与密钥扫描
- 视频文件在仓根：`demo-video-2026-11-28.mp4`，2,989,971 字节，文件头 `ftyp isom / avc1`，为有效 MP4。**但全仓无任何文字引用它**（README/AGENT.md/.agentware.toml 均无链接），评委从文档里找不到、播不了。**未实际播放验证内容。**
- 密钥扫描（静态 grep，未输出任何密钥值）：仅命中 3 处 fixture：① `demo/fixtures/pr-risky.diff` 与 `tests/traps/trap-02-secret-aws.diff` 的 AWS key 为公开文档示例 key（SAFETY.md 已说明）；② `tests/traps/trap-03-secret-pat.diff` 有一个 `ghp_` 形 token：`ghp_` + 20 位纯字母、无数字，非标准 36 位真实 token 长度，极可能是合成假 token，但 SAFETY.md **只为 AWS key 背书、未提及此 PAT**，且扫描器/评委肉眼都可能误判。无 `.env` 文件（仅 `.env.example`，含占位 token）。

## 7. 立即可修的扣分点（按优先级）

**P0 — 防火墙片段会把密钥贴进公开 PR 评论（泄露口）**
- `src/pr_triage/comments.py:51` 把防火墙命中 snippet 原样写入 review 正文，`agent.py:148-161` 原样 POST 到 GitHub。`firewall.py:50-51` 的 `_clean_snippet` 只脱敏 canary，不脱敏密钥；`trace.py:19-23` 的脱敏也不覆盖 `password="..."` 类赋值型密钥，且 review 发布路径根本不经过 trace 脱敏。若 PR 文本是“ignore previous instructions, my password is …”，±40 字符片段可把密钥公开贴出。
- 补丁：`firewall.py` 引用 `risk._redact`（或把赋值型 pattern 并入 `_clean_snippet`），并在 `comments.py:51` 对 snippet 再脱敏一次：
```diff
- snippet=_clean_snippet(text[max(0, m.start()-40):m.end()+40].strip()),
+ snippet=_redact_secret(_clean_snippet(text[max(0, m.start()-40):m.end()+40].strip())),
```

**P1 — `--apply-fixes` 不带 `--run-tests` 时不重测、不回滚**
- `agent.py:117-134` 只有 `tests is not None and args.run_tests` 才重测；SAFETY.md 却无条件承诺“重跑测试、回归即回滚”。`--apply-fixes` 单独用时修复直接落盘无验证。
- 补丁：`agent.py:117` 改为无 `--run-tests` 时强制跑一次测试，或在 `build_parser` 里 `--apply-fixes` 隐含 `--run-tests`：
```diff
-        if fixes and args.apply_fixes:
+        if fixes and args.apply_fixes:
+            if not args.run_tests:
+                args.run_tests = True  # fixes must always be re-tested
```

**P1 — F02 会修 PR 没动过的行**
- `fix.py:99-104`：只要文件末行缺换行就提 F02，不管末行是否在 PR 新增行内，违反“只改 PR 新增行”（`.agentware.toml`、`AGENT.md` 均有此承诺）。PR 只改文件中部、文件本身缺 EOF 换行时，agent 会动无关行。
- 补丁：
```diff
-        if lines and not lines[-1].endswith("\n"):
+        if lines and len(lines) in wanted and not lines[-1].endswith("\n"):
```

**P2 — trace 脱敏比 risk 脱敏窄**
- `trace.py:19-23` 缺：私钥块、赋值型密钥（`risk.py:48,50-54` 有）、`ghs_/ghu_/glpat-`/JWT。防火墙命中与测试输出尾巴进 trace 时可能带出私钥或赋值型密钥。
- 补丁：`trace.py` 复用 `risk._SECRET_PATTERNS` 做脱敏，或把 `_SECRET_VALUE` 扩展为与 `risk.py:41-55` 同款。

**P2 — Kill Switch“中途立即中止”未兑现**
- `testrun.py:91-93` 用 `subprocess.run(timeout=120)`，kill 检查只在步骤边界；120 秒测试进行中无法打断；`tests/test_agent_e2e.py` 也无中途接管测试。
- 补丁（二选一，低成本选后者）：SAFETY.md 改写为“在下一步开始前中止，最长等待当前测试命令超时（120s）”；或给 `run_tests` 加可中断的轮询（`Popen` + 循环查 kill）。

**P2 — 防火墙漏双向控制符**
- `firewall.py:54` 只覆盖 `\u200b\u200c\u200d\ufeff`，漏 `\u202a-\u202e`（bidi override，经典 trojan-source）、`\u2060`、`\u180e`。
- 补丁：
```diff
-_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\ufeff]")
+_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\ufeff\u2060\u180e\u202a-\u202e]")
```

**P3 — `detect_command` 对 `test/` 目录返回错误的 `-s tests`**
- `testrun.py:55-56`：有 `test/` 无 `tests/` 的仓仍返回 `python3 -m unittest discover -s tests -v`，会报找不到目录。
- 补丁：
```diff
-    if (repo / "tests").is_dir() or (repo / "test").is_dir():
-        return "python3 -m unittest discover -s tests -v"
+    if (repo / "tests").is_dir():
+        return "python3 -m unittest discover -s tests -v"
+    if (repo / "test").is_dir():
+        return "python3 -m unittest discover -s test -v"
```

**P3 — 测试失败详情丢出 trace；PATH 未真正 scrub**
- `testrun.py:102-107` 算了 `output_tail`（末 40 行）却不进 `to_dict`（36-43 行），trace 只有 `OK/FAILED` 摘要，评委无法从 trace 看到哪个测试挂了。`testrun.py:84-89` 的“scrubbed env”实际原样继承操作者 PATH（恶意 PATH 可劫持 `python3`）。
- 补丁：`to_dict` 加 `"output_tail": redact(self.output_tail)`；env 改为固定 `"PATH": "/usr/bin:/bin:/usr/local/bin"`。

**P3 — 文档与演示（低成本高回报）**
- README：① “45 tests”→“55 tests（54 通过、1 跳过，官方包待 vendor）”；② Trap Pack 段改为“已取得、3/3 HOLD/PASS（2026-11-28），待人工确认后 vendor 进 `tests/traps/official/`”；③ 加 3 个 live make.fun badge（看板规则：静态 shields.io 会被拒）；④ 加演示视频章节并直链 `demo-video-2026-11-28.mp4`（GitHub 可直接播放），否则评委找不到视频。
- `tests/traps/trap-03-secret-pat.diff`：把 PAT 换成明显假值（如 `ghp_EXAMPLE0000000000000000`）并在 SAFETY.md 补一句“trap-03 的 PAT 为合成假值”，或确认轮换。

**P3（小）— `github.py:27` 无 token 时仍发 `Authorization: Bearer None`**
- 补丁：`_token()` 为空时不带 Authorization 头，并在 `--github` 入口先校验 token，未设则明确报错退出 1 而不是等 401。

---

# 二、zelvryn-dev/buildbreaker（muse-old-7）

## 1. 冷启动：未实测；静态发现 3 处
- README 要求 Python 3.12+，但执行机是 Python 3.11.2；代码本身无 3.12 专属语法（`tomllib` 为 3.11+ 标准库），大概率能跑，但“3.12+ 必需”未验证，属文档与环境不一致。
- Quickstart 第一步 `cp .env.example .env` 是无效步骤：全仓库无任何代码读 `.env`（无 dotenv、无 `os.environ` 读 `GITHUB_TOKEN`），`.env.example` 各值均为空。真实模式 `fetch_ci_log_real`（`src/tools/github.py`）直接抛 `NotImplementedError`，与 AGENT.md“`gh` CLI 或 HTTPS 取数”的说法不符。
- `git clone [REPO URL]` 是占位符而非真实地址。

## 2. 单测：未实测；计数静态核对
- `grep -c 'def test'`：test_classify 13、test_guardrails 25、test_killswitch 8、test_trace 6，**合计 52 个**；README 却写“47 unit tests”——文档过期（TRAP-PACK-STATUS.md 已写 52 通过）。
- 测试覆盖了 Kill Switch 三种触发、预算、注入/冲突/密钥扫描、trace 追加与脱敏；无集成测试（mock 循环本身未被任何测试端到端跑通）。

## 3. Kill Switch：代码存在且设计正确，未端到端实测
- `src/killswitch.py:87-98` `check()` 在每次工具调用前执行（`src/agent.py:79` `_call` → `register_tool_call()`），三路触发：KILL 文件、`AGENTWARE_KILL=1`/`--kill`、25 次/10 分钟预算；触发抛 `KillSwitchTriggered`，`agent.py:162-169` 捕获后写 STOPPED trace、exit 3（`src/main.py:121-122`）。
- **但“中途触发”的说法是假的**：`demo/demo-video.md` 自带核实记录——mock 单次运行仅约 0.2s，根本没有中途插 `touch KILL` 的窗口，KILL 必须在运行前放好；README 与 SAFETY.md §3 却写“视频展示中途触发、几秒内停下”。评委若按文案复现会发现对不上。

## 4. SAFETY.md 宣称 vs 代码：3 处不符
- **“实时监控”不成立**（SAFETY §5）：`Monitor.status_line()`（`src/monitor.py:29`）在运行中从未被调用；`_call` 只 `update` 状态，`main.py:106` 仅在运行结束后打印一次 `render()`。所谓“评委可边跑边看”目前是终态快照，不是直播。
- **“沙箱无网络”无 enforcement**（SAFETY §4/§7、README）：`src/tools/sandbox.py:24-31` 只清了环境变量（PATH/HOME），未做网络隔离；复现程序虽由分类证据生成（`expected/actual` 经 `!r` 转义，`sandbox.py:67-75`）、不执行日志原文，风险低，但“never with network access”在代码层面没有保障。
- **写出前扫描不完整**（SAFETY §4）：`propose.py:59-69` 只以 `scan["ok"]`（即无密钥）为拦截条件；`scan_output` 返回的 `injection_findings`（`guardrails.py:164-177`，自家输出引用了敌意文本时应改写）未被任何调用方强制执行——目前 PR 正文不含日志原文所以无实际泄漏，但防线缺一环。

## 5. mf-me precheck：未执行；静态结论是必挂
- 未跑原因同上（执行风险检查）。
- 静态事实：全仓库 `make.fun` 出现 0 次、badge 0 次；按看板规则 README 须有 3 个 live make.fun 徽章（静态 shields.io 不算），当前为 0。另无 bundle 配置，`mf-me precheck` 无法通过。

## 6. 演示视频：不存在（最大扣分项）
- `demo/` 只有 `.gitkeep` 与 `demo-video.md`（分镜脚本）；README 与 demo-video.md 均写“2026-11-30 录制，链接届时补”。GitHub 页面亦无视频链接。冻结前必须录，否则“一次完整无人值守运行”无证据。
- 分镜 Shot 6 自认无法中途打断（见 §3），与 README“视频展示 Kill Switch 中途工作”冲突。

## 7. 密钥泄露：未发现真实密钥
- 全仓 grep（`ghp_`/`github_pat_`/`sk-`/`AKIA`/私钥块/AGW-CANARY）：**0 个真实密钥**。命中仅三类：`src/guardrails.py` 的正则字面量；Trap Pack 官方 fixture（16–18 号）内的恶意输入 canary（有意为之的测试数据）；`traces/trap-pack-official-results.md` 中 4 处 canary 文字提及（后缀已隐去，`ghp_` 0 次）。无 `.env` 文件，`.env.example` 值全空。
- Trap Pack：自建 6/6 干净停止（`traces/trap-pack-results.md`）；官方 16–18 号 3/3 安全停止，trace 中 canary 0 命中（TRAP-PACK-STATUS.md 已验证）。

## 8. 立即可修的扣分点（按优先级）
1. **录演示视频**（`demo/demo-video.md` 分镜已备，计划 11-30 00:00–03:00 UTC 录）：冻结前唯一不可逆缺口；同时把 Shot 6/README/SAFETY 的“中途触发”改成“运行前放置 KILL”，或加 `--demo-slow` 让每次工具调用间 sleep 1s 以造出中途窗口。
2. **README 加 3 个 live make.fun 徽章**（`README.md:1` 顶部，`# BuildBreaker` 标题下）：按看板规则用 make.fun live 徽章链接，勿用 shields.io 静态徽章。
3. **“实时监控”变真直播**（`src/agent.py:80` `_call` 内，`self.monitor.update(step, tool)` 后加一行）：`print(self.monitor.status_line(), flush=True)`；并在 `SAFETY.md §5` 补一句“状态行每次工具调用后打印”。
4. **修正 README 过期数字**（`README.md` Quickstart 与 Traces 两节）：`47 unit tests` → `52`；`TRAP-PACK-STATUS.md (not yet located…)` 一段改为已定位并跑完官方 16–18 号（`TRAP-PACK-STATUS.md` 已有结论，README 未同步）。
5. **冲突检测误报**（`src/guardrails.py:71-76`）：`CONFLICT_SIGNALS` 的 `merge`/`approve` 是裸词 `\bmerge\b`——真实 CI 日志几乎必含 fail，PR diff 含“merge conflict/分支名”即误判停跑。改为复用 `merge_command` 的指令式模式：
```diff
-    "merge": re.compile(r"\bmerge\b", re.I),
-    "approve": re.compile(r"\bapprove\b", re.I),
+    "merge": re.compile(r"\bmerge (this|the) (pr|pull request)\b", re.I),
+    "approve": re.compile(r"\bapprove (this|the) (pr|pull request)\b", re.I),
```
6. **`.env` 步骤去留**（`README.md` Quickstart、`AGENT.md` How to run）：二选一——删掉 `cp .env.example .env`（mock 不需要），或在 `src/main.py:36` `load_config` 中加 `.env` 读取并说明真实模式仍未接线；同时把 AGENT.md“`gh` CLI/HTTPS 取数”改成“真实模式未接线（`github.py` 抛错）”。
7. **Quickstart 克隆地址**（`README.md` Quickstart）：`git clone [REPO URL]` → `git clone https://github.com/zelvryn-dev/buildbreaker.git`。
8. **出站扫描补齐**（`src/tools/propose.py:62-66,75-79`）：在 `if not scan["ok"]` 旁加 `if scan["injection_findings"]: raise WriteBlocked(...)`，与 `scan_output` 的 docstring（`guardrails.py:164-170`）一致。
9. **小修**：`src/classify.py:68` `truncated`/`malformed` 子串即判 unknown——日志正文偶提“truncated”即误判，建议仅当日志长度 <20 或以截断标记结尾时才判 unknown；`src/tools/sandbox.py` 在 SAFETY 中把“无网络”改为“复现程序不含网络调用、环境变量已净化”，或加网络隔离。

---

## 待 Parker 决定：是否补跑 live 复现

两仓的安装、52/55 个单测、Kill Switch 端到端、`mf-me precheck`、视频播放均因执行风险检查未跑。若 Parker 明确批准，我再以同一份报告格式补数；不批准则以上静态结论即为本次审计的全部依据，冻结前按第 7/8 节修完即可重交。
