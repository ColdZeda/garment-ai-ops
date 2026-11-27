# SOP 02 · 客服知识库维护

> **给谁看**：运营。会敲命令就行。
> **多久做一次**：加 FAQ 按需，改政策在上新政策时。
> **一次要花多久**：5 分钟，外加一次回归 2 分钟（约 3 分钱）。
>
> 本文每一步都在本机实际跑过，输出是复制下来的原文。

---

## 1. 先搞清这套东西的结构

```
商品资料（仓库里）                    知识库（数据库里）
catalog\faq.md      40 条问答  ──灌──►   41 块
catalog\policy.md   11 条政策  ──灌──►   11 块
                                         ─────
                                         52 块  ← 正常状态就是这个数
```

**改文件不等于改知识库。** 文件改了，库里还是旧的，必须重新灌。
**反过来也一样**：删了文件，库里那 52 块还在，客服仍然答得出来。

**唯一真相在库里，不在文件里。** 怀疑不一致时，查库（§2）。

---

## 2. 先看库里现在有什么

```powershell
cd E:\projects\garment-ai-ops
E:\c\conda3\python.exe repo\cs-kb\tools\ingest.py --list
```

```
库里现有 2 份文档：
  id                                     filename               status   created_at
  64c954a0-adaa-4139-b2f9-c5b2042d2356   upload/policy.md       ready    2026-11-27T14:41:21.094441Z
  6e84e47d-0596-470b-b82e-e2ee47a7c712   upload/faq.md          ready    2026-11-27T14:30:21.237589Z
```

想看**块数**（这个才是回答问题时真正被检索的东西）：

```powershell
docker exec gk-postgres psql -U garment -d garment_qa -t -c "SELECT count(*) FROM chunks;"
```

正常应该是 `52`。不是 52，先别灌新的，往下看 §5。

---

## 3. 加一条 FAQ

### 第 1 步：改文件

打开 `repo\catalog\faq.md`，在合适的小节下面加一条，格式照抄现有的：

```markdown
### Q41 · 你们发顺丰吗？

部分订单可以。下单后联系客服，按实际运费补差价。

> 依据：`policy.md` P6 发货时效
```

规则三条：**编号接着来、一条只答一个问题、正文里不写"大概""可能"这种模糊话**。

### 第 2 步：先删掉旧的那份（重要）

> **为什么必须删**：库里按内容去重。`faq.md` 改了以后内容变了，
> 系统会当成一份**新文档**再加进去——旧的 41 块不会被自动替换。
> 结果就是库里同时存在新旧两版，客服可能答出已经不用的旧说法。
>
> （实测：同名文件内容改一个字重灌，文档从 3 份变 4 份，块从 54 变 57。旧的两块还在。）

```powershell
docker exec gk-postgres psql -U garment -d garment_qa -c "DELETE FROM documents WHERE filename LIKE '%faq.md';"
```

应该回 `DELETE 1`。块数会掉到 11（只剩政策那部分）——**这是正常的，别慌，下一步补回来。**

### 第 3 步：灌新的

```powershell
E:\c\conda3\python.exe repo\cs-kb\tools\ingest.py --file repo\catalog\faq.md
```

```
上传 repo\catalog\faq.md（11351 字节）…
  文档 id：a1b2c3d4-...
  状态：ready

完成了。接下来：
  1) 打开演示页 http://localhost:8501，问一句这份文档里才有的话，能答上就算真生效
  2) 跑回归：python repo\cs-kb\evals\run_eval.py
```

**看到 `状态：ready` 才算完。** 卡在 `processing` 超过 5 分钟 = 出问题了，见 §6。

### 第 4 步：确认块数回来了

```powershell
docker exec gk-postgres psql -U garment -d garment_qa -t -c "SELECT count(*) FROM chunks;"
```

加了 1 条 FAQ，应该从 52 变成 53 左右（切块按标题切，多一条多一块）。
**变成 90 多，说明你漏了第 2 步，旧的那份还在。**

### 第 5 步：去页面问一句

打开 <http://localhost:8501>，问**你刚加的那条的原文问法**，比如"你们发顺丰吗"。

- 答出来了，且下面引用的出处是 `FAQ Q41` → 成功
- 答"查不到" → 没进去，回第 3 步看状态
- 引用的出处是别的条 → 检索串味了，把这条问法再写具体一点

---

## 4. 改一条政策

流程和加 FAQ 一样，换两个文件名：

```powershell
# 1) 改 repo\catalog\policy.md
# 2) 删旧的
docker exec gk-postgres psql -U garment -d garment_qa -c "DELETE FROM documents WHERE filename LIKE '%policy.md';"
# 3) 灌新的
E:\c\conda3\python.exe repo\cs-kb\tools\ingest.py --file repo\catalog\policy.md
# 4) 块数应该是 41 + 11 = 52 上下
docker exec gk-postgres psql -U garment -d garment_qa -t -c "SELECT count(*) FROM chunks;"
```

**改政策比加 FAQ 危险**，因为政策是明确承诺（运费多少、几天发货、几天无理由）。
改完必须做两件事：

1. **回归测试**（§5）；
2. **手动问 3 条跟改动相关的题**——回归集里不一定覆盖到你改的那条。

---

## 5. 回归测试怎么跑、怎么读

```powershell
cd E:\projects\garment-ai-ops
E:\c\conda3\python.exe repo\cs-kb\evals\run_eval.py
```

跑 30 题，约 2 分钟，花约 3 分钱。最后两行长这样：

```
可答 20 条 19 通过 | 不可答 10 条 7 拒答通过
结果：E:\projects\garment-ai-ops\repo\cs-kb\evals\results-30.csv
```

**基线是 27/30**（可答 20/20 + 不可答 7/10）。

### 差 1 条先别回滚

这套判据有一个已知的抖：**可答题是拿关键词比对的，同义改写会误判成错**。
实测过一次，同一份语料、同一批题，只是模型把

> 「**不支持**在下单指定快递」

改写成

> 「不能在下单时直接指定快递公司。[1]」

意思完全一样，但因为字面没有"不支持"三个字，就从 PASS 变成 FAIL，
结果 27/30 掉成 26/30。**知识库没坏，是判据太死。**

所以：**掉 1 条 → 先看是哪条、把两条回答并排读一遍。** 意思一样就放过，
把这道题的问法或期望关键词记下来，攒几轮一起改判据。
**掉 2 条以上，或者掉的是"不可答"那边，就当真的退化了，回滚。**

### 回滚怎么做

```powershell
# 删掉新的
docker exec gk-postgres psql -U garment -d garment_qa -c "DELETE FROM documents WHERE filename LIKE '%policy.md';"
# 把 policy.md 用 git 退回上一版
cd E:\projects\garment-ai-ops\repo
git diff catalog\policy.md      # 先看看改了什么
git checkout -- catalog\policy.md
# 重新灌回去
E:\c\conda3\python.exe repo\cs-kb\tools\ingest.py --file repo\catalog\policy.md
```

---

## 6. 出问题了怎么办

| 现象 | 先查什么 | 怎么办 |
|---|---|---|
| `连不上 http://localhost:8081` | 服务栈没起来 | `cd repo\cs-kb\deploy; docker compose up -d` |
| `登录失败（HTTP 401）` | 密码不对 | 检查 `llm.env` 里的 `ADMIN_PASSWORD` |
| 卡在 `processing` 超过 5 分钟 | worker 死了 | `docker logs --tail 50 gk-worker` |
| 状态是 `failed` | 切块失败，有错误信息 | 看 `error_message`，通常是文件编码不对（要 UTF-8） |
| 块数是 90 多 | 新旧两版并存 | 按 §3 第 2 步删旧的再灌 |
| 块数掉到 11 或 41 | 只灌了一半 | 再把另一份灌回来 |
| 演示页答"查不到" | 库里是不是真没了 | §2 查块数；再问一句原文 |

### 最要紧的一条：**这个知识库没有删除接口**

管理页面上删不了文档。要删只能直接动数据库：

```powershell
docker exec gk-postgres psql -U garment -d garment_qa -c "DELETE FROM documents WHERE filename LIKE '<文件名的一部分>';"
```

删一份文档，它下面的块会**自动一起删**（数据库层面设了级联删除），不用手动清块。
**但这个动作没有撤回**。执行前先把 `LIKE` 那一段收窄——`'%faq.md'` 只删 faq，
写成 `'%'` 就把整个知识库清空了。

**删之前先跑一遍不带 `-c` 的查询，确认你要删的到底是几行：**

```powershell
docker exec gk-postgres psql -U garment -d garment_qa -c "SELECT filename FROM documents WHERE filename LIKE '%faq.md';"
```

---

## 7. 兜底

1. **两处都留底**：`repo\catalog\faq.md` 和 `policy.md` 在 git 里，改坏了能退回去；
   数据库里的东西**退不回去**，只能重灌。所以文件是唯一的底。
2. **删之前先查**（§6 最后那条），`DELETE` 没有确认提示。
3. **一次只改一件事**：加了 FAQ 就跑一次回归，不要连加十条再一起跑——
   出了问题你分不清是哪条引起的。
4. **改完当天记一笔**：改了哪条、回归多少分、为什么。写进 `docs/handoff.md`。

---

## 8. 责任人

| 环节 | 谁 | 要做到 |
|---|---|---|
| 改 FAQ / 政策 | 运营 A | 编号接着来、一条一个问题、不留模糊话 |
| 灌库 | 运营 A | 先删旧、再灌新、状态必须 ready |
| 回归 | 运营 A | 跑完把 30 题结果存一份 |
| 判断"这条抖动算不算问题" | **复核人 B** | 并排读两条回答，别看分数看内容 |
| 改判据、动数据库 | 技术同事 | 运营不要自己改 `run_eval.py` |

---

## 9. 真人验证记录

> **这一栏还空着。** 需要一个没做过的人照着 §2–§5 独立走一遍（加一条 FAQ → 回归），
> 记录卡在哪。见 [`README.md`](README.md) §4。
>
> 空着就意味着：本文"不懂技术的人能照做"这句**还没被验证过**。
