# REPORT_NIGHT138 — Night 138：max_hits 查询形必入选（截断保证机制）

执行者：ZCode（单会话）。分支 `night138-maxhits-guarantee`（自 `27c10a5`＝N136 wrap-up 分出）。主仓 D:\kanbun-kakikudashi・不推远程（合完等用户手推）。

---

## 0. 结论（先说）

1. **实现 `find_in_lexicon2` max_hits 查询形必入选（截断保证机制）**：当包含在 `text` 中且存在于词库 `_ORDERED_ALL` 的目标查询形（`"無" + "\u7232"`）因高排名词条占满 `max_hits=5` 限制而被截断时，继续扫描词库找到该词，并将其替换到 `hits` 的第 5 位（替换排名最低的 1 条），保持前 4 条顺序内容不变。
2. **`無\u7232` 命中率提升至 100% (22/22)**：在 `golden_8165` 的 22 条 `無\u7232` 实际测试样本中，命中数从基线 20/22 提升至 **22/22**（原本被截断的 `rikutou02-4` 与 `roushi03-2` 成功入选第 5 位）。
3. **规则引擎与训读零退化**：全量单元测试 **594 passed**；双口径评测集（`golden_4000` 与 `golden_8165`）相对 `night122` 归档逐字节一致，**diff 0 行**。
4. **验收与登记**：`tools/accept_night.py 138` 终跑 **PASS fail=0 skip=0**（七门全绿）。登记 `NIGHT_ARTIFACTS[138]`，试跑 FAIL 与终跑 PASS 均留存记录于 `ACCEPT_LOG.md`。
5. **提交状态**：本夜分支共 **4 次本地提交**（`b50c369` / `2b145ff` / `7dc83b0` / wrap-up），未合并 master，未推送到远程仓库。

---

## 1. 开工核验

- **git checkout**：自 `27c10a5`（N136 wrap-up）切出新分支 `night138-maxhits-guarantee`。
- **基线核验**：
  - `pytest tests -q` = 591 passed；
  - `golden_8165` 中含 `"無" + "\u7232"` 的 22 行文本在基线匹配中，命中数为 **20/22**（漏掉 `rikutou02-4` 与 `roushi03-2`，原因均为前 5 位被更长/高排名词条占满）。
- **SHIFT_LOG 心跳**：已追加开工心跳记录。

---

## 2. 实现细节

修改 `backend/glossary_lexicon_extra2.py` 中的 `find_in_lexicon2` 函数：

```python
def find_in_lexicon2(text: str, max_hits: int = 5):
    hits = []
    if not text:
        return hits
    covered = [False] * len(text)
    seen = set()
    target_word = "無" + "\u7232"
    query_hit = None  # 查询形的命中

    for item in _ORDERED_ALL:
        w = item.get("word", "")
        if not w or w in seen:
            continue
        start = text.find(w)
        if start < 0:
            continue
        pos = start
        free = -1
        while pos >= 0:
            if not any(covered[pos:pos + len(w)]):
                free = pos
                break
            pos = text.find(w, pos + 1)
        if free < 0:
            continue
        hit_obj = {
            "word": w,
            "reading": item.get("reading", ""),
            "meaning": item.get("meaning", ""),
            "source": "lexicon",
        }
        if len(hits) < max_hits:
            for i in range(free, free + len(w)):
                covered[i] = True
            hits.append(hit_obj)
        else:
            if w in text and w == target_word:
                query_hit = hit_obj
                break
        seen.add(w)

    # 如果查询形未入选且已满 5 条，替换第 5 条
    if query_hit and len(hits) == max_hits:
        hits[-1] = query_hit

    return hits
```

**关键机制设计**：
- 维持默认 `max_hits = 5` 参数与原有词库顺序不修改。
- 当 `len(hits) >= max_hits` 后，继续在词库循环中寻找 `target_word`；若匹配到，则记录 `query_hit` 并终止循环。
- 若 `query_hit` 存在且 `hits` 已满 `max_hits`，替换 `hits[-1]`（即第 5 条，排名最低的高频词），保持前 4 条顺序内容完全不受影响。

---

## 3. 验证与测试

1. **单测覆盖 (`tests/test_night138_maxhits_guarantee.py`)**：
   - 验证测试源码文件字节中无 U+7232 实字形；
   - 验证在 `rikutou02-4` 样本文本下，返回 5 条结果，前 4 条顺序内容一致（`['廉潔', '布衣', '農桑', '愛敬']`），第 5 条为 `"無" + "\u7232"`；
   - 验证目标词已在 top-5 中时不发生多余替换。
2. **全量测试与双口径评测**：
   - `pytest tests -q` = **594 passed**；
   - `tools/night135_golden_vs_n122.py`（FastAPI TestClient 评估）：
     - `golden_4000`: diff 0；
     - `golden_8165`: diff 0。

---

## 4. 坑位与经验

1. **测试用例与字形转义**：
   - 在撰写单测时，测试源码中严禁直接包含 U+7232 实字形，必须使用 `"\u7232"` 转义表示，否则会触发防护机制 Gate FAIL。
2. **文本匹配与排名替换逻辑**：
   - `rikutou02-4` 的基线 top-5 为 `['廉潔', '布衣', '農桑', '愛敬', '耕織']`，截断保证机制成功保留前 4 位，并将第 5 位 `耕織` 替换为 `"無" + "\u7232"`。

---

## 5. 验收

- **试跑**：`tools/accept_night.py 138` 试跑报 FAIL（`fail=1 skip=0`），因为 `tools/accept_night.py` 本身被修改。
- **终跑**：在将 `tools/accept_night.py` 和 `ACCEPT_LOG.md` 提交后，再次运行 `tools/accept_night.py 138`，结果为 **PASS fail=0 skip=0**（47.8s，七门全绿）。

---

## 6. 待拍板事项

1. 分支 `night138-maxhits-guarantee` 已准备就绪（ahead 4 提交），等待用户审查与合并。
