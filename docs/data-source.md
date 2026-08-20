# 数据来源说明（data-source.md）

## 评论数据：Apple iTunes RSS（官方、免费、无需 key）

```
https://itunes.apple.com/{storefront}/rss/customerreviews/page={n}/id={appId}/sortby={sortby}/json
```

- `storefront`：固定 `us`（美区）
- `sortby`：`mostrecent`（最新）/ `mosthelpful`（最有帮助）
- `page`：1~10，每页最多 50 条

### 字段映射

| 目标字段 | RSS 路径 |
|---|---|
| id | `entry.id.label` |
| author | `entry.author.name.label` |
| title | `entry.title.label` |
| body | `entry.content.label` |
| rating | `entry.im:rating.label` |
| version | `entry.im:version.label` |
| date | `entry.updated.label` |

## 应用元数据：iTunes Lookup

```
https://itunes.apple.com/lookup?id={appId}&country=us
```

获取应用名称、平均评分、评价数、当前版本。

## 数据局限（如实披露）

1. 每种排序最多约 500 条，两种排序合并约 1000 条。
2. RSS 不提供评论国家/地区，`country` 字段留空。
3. 采集受网络环境影响；失败时建议走「导入模式」。

## 缓存标注规范

原始响应缓存于 `backend/data/cache/{app_id}/`：

```
raw_mostrecent_1.json   # 单页原始响应
raw_mosthelpful_1.json
meta.json               # 采集时间、来源、页数、条数、错误
```

`meta.json` 必含：`source`、`collected_at`、`storefront`、`total`、`pages`、`errors`。

分析结果的 `meta` 字段必含：`data_source`（itunes_rss / import）、`is_cache`（是否来自缓存）、`generated_at`。

## 导入数据格式

JSON（对象含 `reviews`/`entries`/`data` 键，或顶层数组）或 CSV，字段兼容：

`id, rating, title, body, date, version, author`

缺失字段置空；rating 非法（非 1~5）或正文为空的行跳过并记录错误。
