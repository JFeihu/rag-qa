# Day 2 练习 · 聚合与分组（8 题）

> 还是只碰 `todos` 一张表。今天的关键词：**分组前过滤（WHERE）** vs **分组后过滤（HAVING）**。
> 工具：`uv run python scripts/sql.py "你的 SQL"`

## 今天的新函数

| 函数 | 作用 |
| --- | --- |
| `COUNT(*)` | 数行数（含 NULL） |
| `COUNT(列)` | 数非 NULL 的行 |
| `SUM(列)` | 求和（`done` 是 0/1，`SUM(done)` 就是完成数） |
| `AVG(列)` | 平均 |
| `MIN/MAX(列)` | 最小 / 最大 |
| `ROUND(x, 2)` | 保留两位小数 |

---

## 第 1 题：一行两个数

查出**全部任务数**和**已完成数**（结果应该是一行两列）。

<details><summary>期望结果</summary>

```
total  | done
100000 | 39960
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "SELECT count(*) as total, sum(done) as done FROM todos"
total | done
------------
100000 | 39960
(1 行, 4.4 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107162123879.png" alt="image-20261107162123879" style="zoom:80%;" />

</details>

## 第 2 题：按人分组

每个 `owner_id` 有多少条任务？按数量**从多到少**排。

<details><summary>期望结果</summary>

```
1 | 69721
2 | 30279
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "SELECT owner_id, count(*) as total FROM todos group by owner_id  ORDER BY total DESC"
owner_id | total
----------------
1 | 69721
2 | 30279
(2 行, 39.6 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107171935255.png" alt="image-20261107171935255" style="zoom:80%;" />

</details>

## 第 3 题：一列变两列

每个 `owner_id` 的**已完成数**和**未完成数**，一行显示。

<details><summary>期望结果</summary>

```
1 | 27863 | 41858
2 | 12097 | 18182
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "SELECT owner_id, sum(done) as done, count(*) - sum(done) as not_done FROM todos group by owner_id"
owner_id | done | not_done
--------------------------
1 | 27863 | 41858
2 | 12097 | 18182
(2 行, 68.0 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107162643033.png" alt="image-20261107162643033" style="zoom:80%;" />

> 技巧：`done` 是 0/1，所以 `SUM(done)` = 已完成数，`COUNT(*) - SUM(done)` = 未完成数。
> 也可以写 `SUM(CASE WHEN done = 1 THEN 1 ELSE 0 END)`，效果一样但更啰嗦。
> </details>

## 第 4 题：算比例

每个 `owner_id` 的**完成率**（百分比，保留 2 位小数）。

<details><summary>期望结果</summary>

```
1 | 39.96
2 | 39.95
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "SELECT owner_id, round(100.0 * sum(done)/count(*), 2) as done_rate FROM todos group by owner_id"
owner_id | done_rate
--------------------
1 | 39.96
2 | 39.95
(2 行, 28.1 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107162931210.png" alt="image-20261107162931210" style="zoom:80%;" />

> 确实踩了这个坑，看了提示以后我又重写了一次，就通过了。还用round函数取小数点后前两位。
>
> ⚠️ 坑：`SUM(done) / COUNT(*)` 在 SQLite 里是**整数除法**，结果会是 `0`。
> 必须写成 `100.0 * SUM(done) / COUNT(*)`，先乘浮点数再除。
> </details>

## 第 5 题：分组后再过滤（HAVING）

每个 `owner_id` 的任务数，但**只显示任务数超过 50000 的人**。

<details><summary>期望结果</summary>

```
1 | 69721
```

```
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "SELECT owner_id, count(*) as total FROM todos group by owner_id having total>50000"
owner_id | total
----------------
1 | 69721
(1 行, 4.5 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107163153439.png" alt="image-20261107163153439" style="zoom:80%;" />

> 这题的关键不是结果，而是**为什么不能写 `WHERE COUNT(*) > 50000`**——
> `WHERE` 在分组**之前**执行，那时还没有 `COUNT(*)`。分组后的条件必须用 `HAVING`。
> </details>

## 第 6 题：按月份统计

按 `created_at` 的**年月**分组，统计每月任务数，取**任务最多的 5 个月**。

> 提示：`created_at` 是 `'2026-05-21 15:12:37'` 这种文本，`substr(created_at, 1, 7)` 能截出 `'2026-05'`。

<details><summary>期望结果</summary>

```
2025-12 | 8602
2026-01 | 8594
2026-10 | 8512
2026-05 | 8458
2026-03 | 8446
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select substr(created_at, 1, 7) as month, count(*) as n from todos group by month order by n desc limit 5"
month | n
---------
2025-12 | 8602
2026-01 | 8594
2026-10 | 8512
2026-05 | 8458
2026-03 | 8446
(5 行, 60.8 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107170518942.png" alt="image-20261107170518942" style="zoom:80%;" />

</details>

## 第 7 题：最早和最晚

每个 `owner_id` 的**最早**和**最晚**创建时间。

<details><summary>期望结果</summary>

```
1 | 2025-11-06 01:40:37 | 2026-11-07 01:15:37
2 | 2025-11-06 01:53:37 | 2026-11-07 00:55:37
```
```
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select owner_id, min(created_at), max(created_at)  from todos group by owner_id"
owner_id | min(created_at) | max(created_at)
--------------------------------------------
1 | 2025-11-06 01:40:37 | 2026-11-07 01:15:37
2 | 2025-11-06 01:53:37 | 2026-11-07 00:55:37
(2 行, 26.7 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107171113958.png" alt="image-20261107171113958" style="zoom:80%;" />

</details>

## 第 8 题：WHERE 和 HAVING 一起用

只统计 **`description` 非空**的任务，按 `owner_id` 分组计数，**只保留数量超过 10000 的**。

<details><summary>期望结果</summary>

```
1 | 20863
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select owner_id, count(*) as a from todos where description is not NULL group by owner_id having a > 10000"
owner_id | a
------------
1 | 20863
(1 行, 21.2 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107171442177.png" alt="image-20261107171442177" style="zoom:80%;" />

> 注意这题的**两层过滤**：
>
> 1. `WHERE description IS NOT NULL` —— **先筛行**（10 万 → 29739 条）
> 2. `HAVING COUNT(*) > 10000` —— **再筛组**
>
> 执行顺序：`FROM` → `WHERE` → `GROUP BY` → `HAVING` → `SELECT` → `ORDER BY` → `LIMIT`
> </details>

---

## 自查清单（答案）

**1. `WHERE` 和 `HAVING` 的区别是什么？**

你的答案“where 过滤行，having 过滤组”**方向对**，再补三点就完整了：

| | `WHERE` | `HAVING` |
| --- | --- | --- |
| 执行阶段 | `GROUP BY` **之前** | `GROUP BY` **之后** |
| 过滤对象 | 一行一行 | 一组一组 |
| 能否用聚合函数 | ❌ 不能 | ✅ 能 |
| 必须配 `GROUP BY` 吗 | 不 | 是（否则整表算一组） |

```sql
WHERE done = 0 AND owner_id = 1     -- ① 先砍数据，分组工作量变小
GROUP BY owner_id
HAVING COUNT(*) > 100               -- ② 分组后再砍小组
```

> 性能上还有一条：**能用 `WHERE` 就别用 `HAVING`**。`WHERE` 在分组前砍数据；`HAVING` 是分组算完了才砍，白干。

**2. 为什么 `SUM(done) / COUNT(*)` 会得到 0？**

   SQLite 里 `SUM(done)` 和 `COUNT(*)` **都是整数**，两个整数相除 → **整数除法，小数部分直接截断**：

   代码块

   ```
   27863 / 69721 = 0.3996...  →  0
   ```

   改法（任意一个即可）：

   ```sql
   100.0 * SUM(done) / COUNT(*)          -- 乘一个浮点数
   CAST(SUM(done) AS REAL) / COUNT(*)    -- 显式转浮点
   SUM(done) * 1.0 / COUNT(*)            -- 同理
   ```

   > 对比 Python 3：`1 / 2 = 0.5`（自动转浮点）；**SQL 不自动**，这是两门语言最容易混的地方之一。

**3. 聚合函数遇到 `NULL` 会怎样？**

你答“直接跳过，不计入”——**对，但有一个例外和两个后果**。

| 表达式 | 遇到 NULL 时 |
| --- | --- |
| `COUNT(*)` | **不跳过**（数的是“行”） |
| `COUNT(列)` | 跳过，只数非空 |
| `SUM` / `AVG` / `MIN` / `MAX` | 跳过该行 |

两个后果：

1. **`AVG` 的分母变小**：10 行里 3 行是 `NULL`，`AVG(col)` 是 **7 个非空值的平均**，不是除以 10。
2. **聚合可能整体返回 `NULL`**：如果所有值都是 `NULL`，`SUM`/`AVG` 返回 `NULL`，不是 0。这正是 W3 里 `int(total or 0)` 的由来。
