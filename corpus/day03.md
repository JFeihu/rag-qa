# Day 3 练习 · 联表查询 JOIN（8 题）

> 今天第一次同时面对两张以上的表：`users` / `todos` / `tags` / `todo_tags`。
> 工具：`uv run python scripts/sql.py "你的 SQL"`

## 表关系

```
users ──< todos >── todo_tags ──< tags
 1         n          n:1          1
```

| 表 | 说明 |
| --- | --- |
| `users` | 2 个用户：alice(1)、bob(2) |
| `todos` | 10 万任务，`owner_id` 指向 users |
| `tags` | 32 个标签（**其中 2 个没被任何任务使用**） |
| `todo_tags` | 中间表，`(todo_id, tag_id)`，约 6 万行 |

## 今天的核心

| 连接 | 保留什么 |
| --- | --- |
| `INNER JOIN`（简写 `JOIN`） | **两边都匹配**的行 |
| `LEFT JOIN` | **左表全部** + 右表匹配的（匹配不到填 `NULL`） |

判断用哪个：

> **问自己“哪一边必须全部出现”**——必须全出现的放左边，用 `LEFT JOIN`。

---

## 第 1 题：三表内连接

取 id 最小的 5 条任务，显示 `id`、`title` 和它的**标签名**（一条任务可能有多个标签）。

<details><summary>期望结果</summary>

```
1 | 写迁移脚本 - 详情页 #410     | 标签1-13
1 | 写迁移脚本 - 详情页 #410     | 标签1-17
3 | 整理接口文档 - 统计页 #1680  | 标签1-06
3 | 整理接口文档 - 统计页 #1680  | 标签1-18
3 | 整理接口文档 - 统计页 #1680  | 标签1-02
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select t.id, t.title, g.name FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id ORDER BY t.id LIMIT 5"
id | title | name
-----------------
1 | 写迁移脚本 - 详情页 #410 | 标签1-13
1 | 写迁移脚本 - 详情页 #410 | 标签1-17
3 | 整理接口文档 - 统计页 #1680 | 标签1-06
3 | 整理接口文档 - 统计页 #1680 | 标签1-18
3 | 整理接口文档 - 统计页 #1680 | 标签1-02
(5 行, 81.3 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107210704392.png" alt="image-20261107210704392" style="zoom:80%;" />

</details>

## 第 2 题：每个标签被用了几次（含 0 次）

统计每个标签被多少条任务使用，按次数**从少到多**取前 4。

<details><summary>期望结果</summary>

```
31 | 未使用-归档  | 0
32 | 未使用-待定  | 0
21 | 标签2-00     | 1746
24 | 标签2-03     | 1751
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select g.id, g.name, count(t.id) AS c FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id RIGHT JOIN tags AS g ON g.id = tt.tag_id GROUP BY g.id ORDER BY c LIMIT 4"
id | name | c
-------------
31 | 未使用-归档 | 0
32 | 未使用-待定 | 0
21 | 标签2-00 | 1746
24 | 标签2-03 | 1751
(4 行, 53.7 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107213932229.png" alt="image-20261107213932229" style="zoom:80%;" />

> 如果你写 `JOIN`，`31`、`32` 这两行**会消失**——因为它们在 `todo_tags` 里没有任何匹配。
> </details>

## 第 3 题：找出没被使用的标签

列出**完全没有被任何任务使用**的标签（id + name）。

<details><summary>期望结果</summary>

```
31 | 未使用-归档
32 | 未使用-待定
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select g.id, g.name FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id RIGHT JOIN tags AS g ON g.id = tt.tag_id WHERE t.id IS NULL"
id | name
---------
31 | 未使用-归档
32 | 未使用-待定
(2 行, 22.8 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107214135877.png" alt="image-20261107214135877" style="zoom:80%;" />

> 技巧：`LEFT JOIN` 之后，右表匹配不到的部分是 `NULL`，所以用
> `WHERE todo_tags.todo_id IS NULL` 就能筛出“没有匹配”的行。
> </details>

## 第 4 题：带上用户名

每个用户的**用户名**和**任务数**（任务多的在前）。

<details><summary>期望结果</summary>

```
alice | 69721
bob   | 30279
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select u.username, count(u.username) AS c FROM users AS u JOIN todos AS t ON u.id = t.owner_id GROUP BY u.username ORDER BY c DESC"
username | c
------------
alice | 69721
bob | 30279
(2 行, 7.1 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107214754566.png" alt="image-20261107214754566" style="zoom:80%;" />

</details>

## 第 5 题：标签使用排行

使用次数最多的 5 个标签（标签名 + 次数）。

<details><summary>期望结果</summary>

```
标签1-18 | 2171
标签1-03 | 2154
标签1-15 | 2138
标签1-02 | 2128
标签1-07 | 2122
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select g.name, count(t.id) AS c FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id GROUP BY g.id ORDER BY c DESC LIMIT 5"
name | c
--------
标签1-18 | 2171
标签1-03 | 2154
标签1-15 | 2138
标签1-02 | 2128
标签1-07 | 2122
(5 行, 41.8 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107215028699.png" alt="image-20261107215028699" style="zoom:80%;" />

</details>

## 第 6 题：小心重复计数

alice（`owner_id = 1`）**已完成且至少有一个标签**的任务有多少条？

> ⚠️ 这题有个坑：一个任务挂了 3 个标签，JOIN 之后就会变成 3 行。
> 直接 `COUNT(*)` 会把同一个任务数 3 次。

<details><summary>期望结果</summary>

```
8358
```

```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select count(DISTINCT t.id) FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id WHERE t.done = 1 AND t.owner_id = 1"
count(DISTINCT t.id)
--------------------
8358
(1 行, 17.9 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107220808478.png" alt="image-20261107220808478" style="zoom:80%;" />

> 正确写法：`COUNT(DISTINCT t.id)`。
> </details>

## 第 7 题：每个用户用过多少种标签

每个用户用过的**不同标签数**（去重）。

<details><summary>期望结果</summary>

```
alice | 20
bob   | 10
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select u.username, count(DISTINCT g.id) FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id JOIN users AS u ON u.id = t.owner_id GROUP BY t.owner_id"
username | count(DISTINCT g.id)
-------------------------------
alice | 20
bob | 10
(2 行, 44.3 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107221600753.png" alt="image-20261107221600753" style="zoom:80%;" />

</details>

## 第 8 题：三表 + 聚合 + 过滤

对**任务数超过 1000** 的标签，算它们的完成率，取完成率最高的 5 个。

输出：标签名、任务数、已完成数、完成率（保留 1 位小数）。

<details><summary>期望结果</summary>

```
标签2-00 | 1746 | 745 | 42.7
标签2-06 | 1778 | 744 | 41.8
标签1-03 | 2154 | 888 | 41.2
标签2-08 | 1784 | 733 | 41.1
标签1-18 | 2171 | 891 | 41.0
```
```powershell
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select g.name, count(DISTINCT t.id) AS c, sum(t.done), ROUND(100.0 * sum(t.done)/count(DISTINCT t.id), 1) AS r FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id GROUP BY g.id ORDER BY r DESC LIMIT 5"
name | c | sum(t.done) | r
--------------------------
标签2-00 | 1746 | 745 | 42.7
标签2-06 | 1778 | 744 | 41.8
标签1-03 | 2154 | 888 | 41.2
标签2-08 | 1784 | 733 | 41.1
标签2-05 | 1835 | 752 | 41.0
(5 行, 55.8 ms)
PS E:\deepseek\workspace\fastapi-starter> uv run python scripts/sql.py "select g.name, count(DISTINCT t.id) AS c, sum(t.done), ROUND(100.0 * sum(t.done)/count(DISTINCT t.id), 2) AS r FROM todos AS t JOIN todo_tags AS tt ON tt.todo_id = t.id JOIN tags AS g ON g.id = tt.tag_id GROUP BY g.id ORDER BY r DESC LIMIT 5"
name | c | sum(t.done) | r
--------------------------
标签2-00 | 1746 | 745 | 42.67
标签2-06 | 1778 | 744 | 41.84
标签1-03 | 2154 | 888 | 41.23
标签2-08 | 1784 | 733 | 41.09
标签1-18 | 2171 | 891 | 41.04
(5 行, 52.9 ms)
```

<img src="C:\Users\user-J\AppData\Roaming\Typora\typora-user-images\image-20261107224245689.png" alt="image-20261107224245689" style="zoom:80%;" />

</details>

---

## 自查清单

1. `INNER JOIN` 和 `LEFT JOIN` 的区别？什么时候必须用 `LEFT JOIN`？

   INNER JOIN 是内连接，相当于两个表相交的部分，而 LEFT  JOIN 则会加上两表连接的前者，没有对其的部分用‘NULL’填充。当不能缺少前表元素的时候，必须使用 LEFT JOIN。

   **订正**：

   你的答案**正确**，两点都抓到了。补一句判断标准，写代码时更好用：

   > **问“哪张表必须全部出现”，把它放左边，用 `LEFT JOIN`。**

   本题的“必须全部出现”的是 `tags`（要看到所有标签，包括没人用的），所以：

   ```sql
   FROM tags g LEFT JOIN todo_tags tt ON tt.tag_id = g.id
   ```

   另外提醒：你用了 `RIGHT JOIN`，**结果对**，但两个原因不建议常用：

   | 原因 | 说明 |
   | --- | --- |
   | 可读性 | `A RIGHT JOIN B` 等价于 `B LEFT JOIN A`，人脑要倒着读 |
   | 可移植性 | SQLite **3.39 以前不支持** `RIGHT JOIN`；老版本 MySQL/部分数据库行为也不一致 |

2. `LEFT JOIN` 之后，怎么筛出“右表没有匹配”的行？

   使用有表中独有的列，筛选为 ‘NULL’

   **订正**：

   方向对，但“独有列”这个词太模糊。准确说法是：

   > **筛“右表的主键列 / 外键列”为 `NULL`**——`LEFT JOIN` 没匹配时，右表所有列都会是 `NULL`。

   ```sql
   FROM tags g
   LEFT JOIN todo_tags tt ON tt.tag_id = g.id
   WHERE tt.todo_id IS NULL          -- ✅ 用右表的连接列
   ```

   为什么要用**连接列**而不是随便挑一列？因为如果右表那一列本身就允许 `NULL`，用它会误判——连接列能匹配上就一定非空，没匹配就一定是 `NULL`，**语义最准**。

3. 为什么第 6 题要写 `COUNT(DISTINCT t.id)`？不写会多算出什么？

   要跳过重复项，两表 JOIN 后，每个标签都会新增一行出来，不写的话，就会多加上多条数据

   **订正**：

   结论对，但措辞要改一个字：不是“多加上多条数据”，而是**同一个任务被重复计数**。

   ```
   任务 A（挂了 3 个标签）
   JOIN 结果：A-标签1, A-标签2, A-标签3   ← 3 行
   COUNT(*)          → 3   ❌ 把 1 个任务数成 3 个
   COUNT(DISTINCT t.id) → 1  ✅
   ```

   **数据没有变多，是“你数的东西”变了**：`COUNT(*)` 数的是连接结果的行数，`COUNT(DISTINCT t.id)` 数的是不同的任务。

   一个自查方法：**JOIN 之后如果还要 `COUNT`，先问自己“一行代表什么”**。

4. 三张表 JOIN 时，`ON` 条件写在哪一步？（`users JOIN todos JOIN todo_tags`）

   写在 JOIN 表后面

   **订正**：

   对，但太简，容易漏。完整规则：

> **每个 `JOIN` 后面紧跟它自己的 `ON`，按“表 → 关联列”一对一配对。**

```sql
FROM users u
JOIN todos t      ON t.owner_id  = u.id     -- 这一跳：users ↔ todos
JOIN todo_tags tt ON tt.todo_id  = t.id     -- 这一跳：todos ↔ todo_tags
JOIN tags g       ON g.id  = tt.tag_id -- 这一跳：todo_tags ↔ tags
```

   **为什么不能把条件都堆到最后**：`ON` 决定“这张表怎么接上前面的结果”，漏一个就会变成**笛卡尔积**（行数爆炸）。三张表各 10 万行、漏一个 `ON`，结果就是 10^12 行，查询会卡死。

   再补一个容易混的点（`LEFT JOIN` 时尤其重要）：

   | 条件写在哪 | 效果 |
   | --- | --- |
   | `ON` 里 | 只影响“怎么匹配”，左表行**不会**被删 |
   | `WHERE` 里 | 匹配不上的行（右表是 `NULL`）会被过滤掉 → `LEFT JOIN` **退化成 `INNER JOIN`** |

---

## 第 8 题的一个提醒

你做对了结果，但**漏了题目要求的一个条件**：`任务数超过 1000` 的标签。

你现在的 SQL 没有 `HAVING`：

```sql
GROUP BY g.id ORDER BY r DESC LIMIT 5
```

因为使用最多的标签都超过 1000 条任务，所以这个例子里**碰巧**结果一样。但如果数据里有“只挂了 3 个标签”的标签，它可能因为完成率高而排到前面——那就错了。

正确写法：

```sql
GROUP BY g.id, g.name
HAVING COUNT(DISTINCT t.id) > 1000
ORDER BY r DESC
LIMIT 5
```

**规律：题目里每一个“超过 / 不低于 / 至少”都是过滤条件，一个都不能漏。**

## 顺便：第 8 题的排序有个细节

你第一次用 `ROUND(..., 1)` 排在前面，结果第 5 名是 `标签2-05 41.0`；第二次改成 2 位小数，第 5 名变成 `标签1-18 41.04`。

**原因**：`ORDER BY r` 排的是**舍入之后的值**，`41.04` 和 `41.00` 舍到 1 位都成了 `41.0`，名次就乱了。

**正确做法：用原始值排序，最后再舍入。**

```sql
ORDER BY 100.0 * SUM(t.done) / COUNT(t.id) DESC    -- 排原始值
```

或者先算出精确值再 `ROUND` 到输出列（但 `ORDER BY` 仍用原表达式）。
