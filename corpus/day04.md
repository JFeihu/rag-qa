# Day 4 实验 · 索引与执行计划（6 个实验）

> 今天不写新查询，只做**实验**：同一件事，有索引 / 没索引，差别有多大。
> 每个实验都要**记录数字**，最后自己写结论。

## 工具

```powershell
uv run python scripts/sql.py "EXPLAIN QUERY PLAN SELECT ..."   # 看执行计划
uv run python scripts/sql.py "SELECT ..."                      # 看耗时（括号里的 ms）
```

## 怎么读 `EXPLAIN QUERY PLAN` 的输出

```
id | parent | notused | detail
3  | 0      | 0       | SEARCH todos USING INDEX ix_todos_owner_id (owner_id=?)
```

| 关键词 | 含义 | 好坏 |
| --- | --- | --- |
| `SCAN table` | **全表扫描**，逐行看 | ❌ 数据越多越慢 |
| `SEARCH table USING INDEX ...` | **走索引**定位 | ✅ |
| `SEARCH ... USING COVERING INDEX` | 走索引且**不需要回表** | ✅✅ 最快 |
| `USE TEMP B-TREE FOR ORDER BY` | 排序要用临时结构 | ⚠️ 说明索引没帮忙排序 |

---

## 实验 1：有索引 vs 没索引

**① 有索引的列**

```sql
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE owner_id = 1;
SELECT COUNT(*) FROM todos WHERE owner_id = 1;
```

**② 没索引的列**（`created_at` 没有索引）

```sql
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE created_at >= '2026-11-01';
SELECT COUNT(*) FROM todos WHERE created_at >= '2026-11-01';
```

**记录**：

| 查询 | 计划（SCAN / SEARCH） | 耗时 |
| --- | --- | --- |
| `WHERE owner_id = 1` | SEARCH | 6.7 ms |
| `WHERE created_at >= ...` | SCAN | 38.1 ms |

**问题**：两次都扫了 10 万行吗？为什么耗时差这么多？

前者没有扫描 10 万行，值对 `owner_id = 1` 的数量进行统计，后者则需要扫描10 万行，并做判断

---

## 实验 2：加索引，再看一次

```sql
CREATE INDEX ix_todos_created_at ON todos(created_at);
```

重复实验 1 的 ②：

```sql
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE created_at >= '2026-11-01';
SELECT COUNT(*) FROM todos WHERE created_at >= '2026-11-01';
```

**记录**：

| | 加索引前 | 加索引后 |
| --- | --- | --- |
| 计划 | SCAN | SEARCH |
| 耗时 | 38.1 ms | 0.3 ms |

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261108102455803.png" alt="image-20261108102455803" style="zoom:80%;" />

**问题**：加索引的代价是什么？（想想：每次 `INSERT` 会多做什么）

每次表内数据更新内容都要对索引进行维护，这就会增加后续更新操作的时间

---

## 实验 3：`LIKE` 前缀 vs 包含

先给 `title` 建索引：

```sql
CREATE INDEX ix_todos_title ON todos(title);
```

然后对比：

```sql
-- A：前缀匹配
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE title LIKE '复习%';
SELECT COUNT(*) FROM todos WHERE title LIKE '复习%';

-- B：包含匹配
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE title LIKE '%bug%';
SELECT COUNT(*) FROM todos WHERE title LIKE '%bug%';
```

**记录**：

| 查询 | 计划 | 耗时 |
| --- | --- | --- |
| `LIKE '复习%'` | SEARCH | 0.7 ms |
| `LIKE '%bug%'` | SCAN | 16.1 ms |

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261108104027519.png" alt="image-20261108104027519" style="zoom:80%;" />

**问题**：**同一个索引**，为什么一个用得上、一个用不上？

`x%` 表示查询以 x 开头的，这样就可以对照索引开头进行查询，而  `%x%` 则表示内容里包含 x 的，这样索引无从查起，就只能全表扫描。

> 💡 **实际做下来会发现：默认情况下 `LIKE '复习%'` 也是 `SCAN`。**
> 原因和三种正确写法见下面「实验 3 的真相」。

---

### 实验 3 的真相：`LIKE` 前缀**不一定**能走索引

SQLite 的 `LIKE` **默认大小写不敏感**（对 ASCII），而普通索引是 `COLLATE BINARY`（按字节排序）。**排序规则不匹配，索引就用不上。**

实测输出：

```
LIKE '复习%'（默认）        → SCAN todos
LIKE '%bug%'                → SCAN todos
GLOB '复习*'                → SEARCH todos USING INDEX ix_todos_title (title>? AND title<?)
case_sensitive_like=ON 后   → SEARCH todos USING INDEX ix_todos_title
NOCASE 索引 + 默认 LIKE      → SEARCH todos USING INDEX ix_todos_title_nocase
```

| 写法 | 计划 | 说明 |
| --- | --- | --- |
| `LIKE '复习%'`（默认） | `SCAN` | ❌ 排序规则不匹配 |
| `GLOB '复习*'` | `SEARCH` | ✅ GLOB 大小写敏感，能用 BINARY 索引 |
| `PRAGMA case_sensitive_like = ON` + `LIKE` | `SEARCH` | ✅ 只对当前连接生效 |
| `CREATE INDEX ... (title COLLATE NOCASE)` + `LIKE` | `SEARCH` | ✅ 索引排序规则对上 LIKE |

**面试可以讲**：

> “前缀 `LIKE` 能走索引，但前提是**排序规则匹配**——默认 LIKE 大小写不敏感，配普通索引用不上，要么用 `GLOB`，要么把索引建成 `NOCASE`。”

大多数人只记得前半句，这就是加分点。

---

## 实验 4：选择性低的列（`done`）

`todos.done` 上已经有一个索引 `ix_todos_done`，但它只有两个值。

```sql
-- A：只用 done
EXPLAIN QUERY PLAN SELECT COUNT(*) FROM todos WHERE done = 1;
SELECT COUNT(*) FROM todos WHERE done = 1;

-- B：done + owner_id
EXPLAIN QUERY PLAN SELECT COUNT(*) FROM todos WHERE done = 1 AND owner_id = 1;
SELECT COUNT(*) FROM todos WHERE done = 1 AND owner_id = 1;
```

**记录**：

| 查询 | 计划 | 耗时 |
| --- | --- | --- |
| `done = 1` | SEARCH | 6.1 ms |
| `done = 1 AND owner_id = 1` | SEARCH | 18 ms |

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261108104913802.png" alt="image-20261108104913802" style="zoom:80%;" />

**问题**：`done` 索引在这里有用吗？如果一个索引能筛掉 60% 或 40% 的数据，值得建吗？

有用，但是 done 的值不是0，既是1，这样能够被筛选掉的数据太少了，我认为如果算上对索引的维护从成本、内存成本来看的话，并不值得建。

**订正**：

你的结论（不值得建）**和我实测一致**，补两点让理由更硬：

**① 你的数据里有个反常识现象：加了索引反而更慢**

| 查询 | 计划 | 耗时 |
| --- | --- | --- |
| `done = 1` | 走 `ix_todos_done` | 6.1 ms |
| `done = 1 AND owner_id = 1` | 走 `ix_todos_done` 再过滤 | **18 ms** ← 更慢 |

为什么加了条件反而慢？因为优化器选了 `done` 索引：

```
done 索引 → 找到 6 万个 rowid → 逐个回表读整行 → 再判断 owner_id
```

**它比全表扫描还亏**：多了一次“按 rowid 随机回表”的开销。

> 这也是“索引不是越多越好”的另一面：**优化器可能选错**，而选错的代价比不用索引更高。

**② 什么时候 `done` 类型的索引有价值？**

| 场景 | 值得吗 |
| --- | --- |
| 只有 0/1，各占一半 | ❌ 筛不掉什么，回表亏 |
| 只有 0/1，但 99% 是 0（你要查那 1%） | ✅ 筛掉 99% |
| 写少读多、且你**只查这一列**（覆盖索引） | 🟡 可以，不回表 |

正确的做法不是给 `done` 单建索引，而是建**复合索引** `(owner_id, done)`——先按人缩小范围，再按状态筛：

```sql
-- 实测：有了复合索引，B 查询走 (owner_id=? AND done=?)
SEARCH todos USING INDEX ix_todos_owner_done (owner_id=? AND done=?)
```

这也解释了为什么第 5 个实验值得做。

---

## 实验 5：复合索引与最左前缀

```sql
CREATE INDEX ix_todos_owner_done ON todos(owner_id, done);
```

测三个查询（每个都先 `EXPLAIN QUERY PLAN`）：

```sql
-- A：owner_id（复合索引的第一列）
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE owner_id = 1;

-- B：owner_id + done（两列都能用上）
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE owner_id = 1 AND done = 0;

-- C：只有 done（第二列，前面缺了 owner_id）
EXPLAIN QUERY PLAN SELECT * FROM todos WHERE done = 0;
```

**记录**：

| 查询 | 用上了哪个索引 | 用了复合索引吗 |
| --- | --- | --- |
| `owner_id = 1` | ✅ | ❌ |
| `owner_id = 1 AND done = 0` | ✅ | ✅ |
| `done = 0` | ✅ | ❌ |

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261108110738666.png" alt="image-20261108110738666" style="zoom:80%;" />

**问题**：为什么 C 用不上 `(owner_id, done)` 这个复合索引？

复合索引是先按前面的索引排序，在前面索引相同的情况下再对后面的索引进行排序，如果跨国前面的索引，后面的索引就会分布在整个索引树的各个地方，所以复合索引没有办法用。

**订正**：

你的理解**完全正确**（就是“电话簿按姓+名排序，但你只知道名”的道理）。补两个实测细节：

**① A 那行你标“没用复合索引”——对，但不是“不能用”**

实测三种情况：

```sql
-- ① 同时存在 ix_todos_owner_id 和 (owner_id, done)
SELECT * FROM todos WHERE owner_id = 1
→ SEARCH todos USING INDEX ix_todos_owner_id (owner_id=?      ← 选了更小的单列索引

-- ② 把单列索引删掉
DROP INDEX ix_todos_owner_id;
→ SEARCH todos USING INDEX ix_todos_owner_done (owner_id=?)   ← 复合索引顶上来了

-- ③ 恢复单列索引
→ SEARCH todos USING INDEX ix_todos_owner_id (owner_id=?)
```

**结论**：复合索引的**第一列**本来就能用，只是优化器会挑“更小的索引”——单列索引只存 `owner_id`，复合索引要存 `owner_id + done`，同样能定位时当然用小的。

**② 一个排错陷阱**

我第一次在同一个连接里 drop 完再 `EXPLAIN`，结果还显示旧索引——**SQLite 在同一连接内会缓存语句计划**。改完 DDL 要确认计划，**换一个新连接**（比如重跑一次 `scripts/sql.py`）最稳。

> 提示：想一本按“姓 + 名”排序的电话簿——你能靠它快速找到“所有叫张三的人”吗？（不能，姓不同的人散在各处）

---

## 实验 6：覆盖索引（不回表）

```sql
-- A：只查索引里有的列
EXPLAIN QUERY PLAN SELECT owner_id FROM todos WHERE owner_id = 1;

-- B：查其他列
EXPLAIN QUERY PLAN SELECT title FROM todos WHERE owner_id = 1;
```

**记录**：

| 查询 | 计划里有 COVERING 吗 |
| --- | --- |
| `SELECT owner_id` | ✅ |
| `SELECT title` | ❌ |

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261108110827222.png" alt="image-20261108110827222" style="zoom:80%;" />

**问题**：什么叫“回表”？为什么 A 不需要回表？

在查询过程中，在索引中查询到相对应的索引在数据表中拿到数据并返回的过程就叫做回表，在中要查询的关键字已经在索引中，可以直接返回索引中的值，所以就不需要回表。

**订正**：

定义**对**。补一句更精确的机制：

**索引里到底存了什么？**

```
B 树索引（owner_id）：   owner_id=1 → rowid=5
                         owner_id=1 → rowid=99
                         ...（按 owner_id 排好序，附带 rowid）
```

- 索引**只存“键 + rowid”**，不存其他列；
- 要拿 `title`，就得用 `rowid` 回主表读那一行 → **回表**；
- 如果查询要的列**全在索引里**，就不用回表 → `COVERING INDEX`。

**判定标准**：`SELECT` 里出现的列 ∪ `WHERE` 里用到的列 ⊆ 索引包含的列。

```sql
SELECT owner_id FROM todos WHERE owner_id = 1;   -- 只要 owner_id ✅ 覆盖
SELECT owner_id, done FROM todos WHERE owner_id = 1;  -- 需要 (owner_id, done) 索引才覆盖
SELECT * FROM todos WHERE owner_id = 1;          -- 全列 ❌ 必回表
```

---

## 收尾：清理实验用的索引

```sql
DROP INDEX IF EXISTS ix_todos_created_at;
DROP INDEX IF EXISTS ix_todos_title;
DROP INDEX IF EXISTS ix_todos_owner_done;
```

> 留着 `ix_todos_owner_id`（项目本身需要）。删完再跑一次 `EXPLAIN QUERY PLAN SELECT * FROM todos WHERE owner_id = 1`，确认它还在用索引。

---

## 最后：把结论写成三句话

实验做完，回答这三个问题（凭数字说话，不要背理论）：

1. **什么情况下索引没用？**（举两个今天实验里的例子）

   LIKE "%X%" 的情况下索引没有用

   复合索引下，跳过前索引，直接查询后索引的情况下索引没用

   **订正**：

   两个例子都对，再补两个今天实测到的（更少人知道）：

   | 例子 | 计划 | 原因 |
   | --- | --- | --- |
   | `LIKE '%bug%'` | `SCAN` | 前面有通配符，索引无法定位起点 |
   | `WHERE done = 0`（跳过复合索引首列） | 用不上复合索引 | 最左前缀 |
   | **`LIKE '复习%'`（默认）** | `SCAN` | **排序规则不匹配**：LIKE 大小写不敏感，索引是 BINARY |
   | **`done = 1`（选择性低）** | 走了索引，但**更慢** | 筛不掉多少，还多一次回表 |

   > 所以“索引没用”有三种：**定位不了**（%前缀）、**顺序不对**（最左前缀）、**不划算**（选择性低）。

2. **复合索引 `(a, b)` 什么时候能用、什么时候不能用？**

   是查询索引a，和插询索引a和b时能用，如果跳过索引a，直接查询索引b就不能用这个复合索引

   **订正**：

   完全正确，加一个精确说法：

   > 复合索引 `(a, b)` 支持的前缀：`a`、`a+b`。**不支持** `b`、`b+a`（顺序也能换——`WHERE b = 1 AND a = 2` 等价于 `a = 2 AND b = 1`，照样能用 `a` 那部分）。

   判断口诀：**从最左往右数，连续用上的列才有用**。

   ```sql
   WHERE a = 1                  → 用 a
   WHERE a = 1 AND b = 2        → 用 a + b
   WHERE a > 1 AND b = 2        → 只用到 a（范围查询之后，后面的列无法再精确定位）
   WHERE b = 2                  → 用不上
   ```

3. **`todos.done` 这个索引，你会保留还是删掉？为什么？**

   删掉，结合索引的代价，我认为保留的收益比不上删掉的收益大

   **订正**：

   同意删，理由可以说得更具体（面试版）：

   > “`done` 只有两个值、分布接近 1:1，选择性太低——查询要走 `ix_todos_done` 得先拿 6 万个 rowid 再逐行回表，实测比全表扫描还慢（6.1 ms → 18 ms）。而且每次写入都要维护它。所以我会删掉它，改成在真正需要‘按人筛状态’的地方建复合索引 `(owner_id, done)`。”

   落地动作（D5 可以做）：把 `models.py` 里 `done` 列的 `index=True` 去掉，加一个 `Index("ix_todos_owner_done", "owner_id", "done")`。**改表结构要配 Alembic 迁移**——正好是明天要做的事。
