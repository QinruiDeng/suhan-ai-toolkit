# `deck_spec.json` 与 `role-contract.json` 严格契约

本文件是 `scripts/build_deck.py`、`scripts/edit_template.py` 与 `scripts/audit_roles.py` 的唯一 JSON Schema 权威定义。

## 1. `deck_spec.json` 顶层结构

```json
{
  "schema_version": 1,
  "theme": "uestc-blue",
  "title": "电子科技大学科研汇报标题",
  "subtitle": "Research Presentation Subtitle in English",
  "meta": {
    "report_type": "学术汇报 / 论文精读",
    "presenter": "[汇报人]",
    "advisor": "[指导老师]",
    "school": "电子科技大学 · [学院名称]",
    "date": "[YYYY 年 MM 月]"
  },
  "default_source": "",
  "include_page_numbers": true,
  "slides": []
}
```

- `theme`：枚举 `"uestc-blue"`（默认，主色 `#004098`，主张色 `#004098`）、`"uestc-ginkgo"`（成电银杏金 × 深蓝，主色 `#0B2D5C`，金强调 `#C88A1E`，主张色 `#0B2D5C`）或 `"academic-red"`（主色 `#A61C1C`，主张色 `#A61C1C`）。
- `slides`：有序数组，每页包含必填字段 `layout`（枚举 `C01`–`C04`、`L01`–`L17`），其余字段按页型定义。

## 2. 结构页 Schema（`C01`–`C04`）

- **`C01` 封面页**：
  ```json
  {
    "layout": "C01",
    "badge": "学术汇报",
    "title": "汇报主标题",
    "subtitle": "English Subtitle",
    "presenter": "[汇报人]",
    "advisor": "[指导老师]",
    "school": "电子科技大学 · [学院名称]",
    "date": "[2026 年 12 月]",
    "notes": ""
  }
  ```
- **`C02` 目录页**：
  ```json
  {
    "layout": "C02",
    "title": "目 录",
    "subtitle": "CONTENTS",
    "items": [
      {"num": "01", "title": "研究背景与问题", "en": "Background & Problem"},
      {"num": "02", "title": "核心方法与框架", "en": "Methodology & Framework"}
    ]
  }
  ```
- **`C03` 章节过渡扉页**：
  ```json
  {
    "layout": "C03",
    "section_num": "01",
    "title": "研究背景与问题",
    "subtitle": "BACKGROUND & RESEARCH PROBLEM"
  }
  ```
- **`C04` 致谢末页**：
  ```json
  {
    "layout": "C04",
    "title": "请各位老师批评指正",
    "subtitle": "THANKS FOR LISTENING",
    "presenter": "[汇报人]",
    "school": "电子科技大学 · [学院名称]",
    "date": "[2026 年 12 月]"
  }
  ```

## 3. 正文页通用与布局专属 Schema（`L01`–`L17`）

所有正文页共享统一页眉与页脚契约：
```json
{
  "layout": "L06",
  "section_num": "02",
  "title": "核心方法：双视角特征交互框架",
  "en_kicker": "02 / METHODOLOGY",
  "claim": "横线下唯一加粗核心主张句（将自动登记入 role-contract.json）",
  "source": "来源：完整论文名称",
  "notes": "",
  "panels": [],
  "bullets": [],
  "images": [],
  "table": null,
  "flow_steps": [],
  "timeline": {},
  "footer_banner": ""
}
```

### 各元素对象约定
- **面板对象（`panels` 元素）**：
  ```json
  {
    "heading": "模块标题（嵌顶标签或卡片头）",
    "bullets": ["短要点 1", "短要点 2"],
    "image": "relative/or/abs/path.png",
    "caption": "图注或占位说明（无真实图片时渲染清晰虚线图位框）",
    "highlight": false,
    "dashed": true,
    "tag": "右侧标签（L16 专用）"
  }
  ```
- **原生表格对象（`table`）**：
  ```json
  {
    "headers": ["Method", "Metric A", "Metric B"],
    "rows": [["Baseline", "62.7", "33.9"], ["Ours", "65.1", "59.0"]],
    "highlight_rows": [1]
  }
  ```
- **流程步骤（`flow_steps`，`L11` 专用）**：
  ```json
  [
    {"step": "STEP 1", "title": "阶段标题", "desc": "简洁说明"}
  ]
  ```
- **甘特/时间轴（`timeline`，`L17` 专用）**：
  ```json
  {
    "months": ["1月", "2月", "3月", "4月", "5月", "6月"],
    "tasks": [
      {"name": "文献调研与基线复现", "start": 0, "span": 2}
    ]
  }
  ```

### 17 种布局消费字段速查
- `L01`：`left_title`, `left_subtitle`, `items` (`[{"num":"01","title":"...","desc":"..."}]`)
- `L02`：`panels` (3 栏), `footer_banner`
- `L03`：`panels` (2 栏对照)
- `L04`：`center_panel` (主图面板), `panels` (左右 2 栏意义)
- `L05`：`top_banner` (目标), `panels` (3 项任务), `footer_banner` (问题链)
- `L06`：`left_panels` (左双输入), `center_panel` (中方法主图/表), `right_panels` (右结果链 2–3 项)
- `L07`：`top_panels` (顶部 2 条件), `main_panel` (下方大图), `right_panels` (右侧结果 2–3 项)
- `L08`：`left_panel` (左策略), `center_panels` (中 2–4 图面板), `right_panels` (右结论 2–3 项)
- `L09`：`center_title` (中心目标圆), `panels` (四周 4 方法)
- `L10`：`left_panel` (左简要说明), `main_panel` (右通栏大图或表格)
- `L11`：`flow_steps` (3–5 步横向流程 + 上下交错说明)
- `L12`：`left_panels` (左 2 创新点), `right_panels` (右上下 2 图)
- `L13`：`left_panel` (左机制图), `right_panels` (右 4–6 结果图矩阵)
- `L14`：`top_banner` (顶部结论条), `main_panel` 或 `panels` (通栏多面板大图/表格)
- `L15`：`top_panels` (顶部证据横条), `left_panel` (左下补充图), `right_panels` (右下解释 2 项), `footer_banner` (汇聚结论)
- `L16`：`panels` (纵向 2–4 条论证，每条含 `heading`, `bullets`, `tag`)
- `L17`：`timeline` (`months` + `tasks`)

## 4. `role-contract.json` 契约（供 `audit_roles.py` 核验）

```json
{
  "theme": "uestc-blue",
  "body_slides": [4, 5],
  "roles": [
    {
      "slide": 4,
      "role": "claim",
      "text": "第 4 页横线下唯一主张句全文",
      "bold": true,
      "color": "004098"
    },
    {
      "slide": 5,
      "role": "claim",
      "text": "第 5 页横线下唯一主张句全文",
      "bold": true,
      "color": "004098"
    }
  ]
}
```

## 5. `edits.json` 契约（供 `edit_template.py` 非破坏式修改已有 `.pptx`）

```json
{
  "selected_slides": [1, 2, 3, 4, 25],
  "edits": [
    {
      "slide": 1,
      "match": "原始占位文本子串或完整文本",
      "new_text": "替换后的新文本",
      "preserve_font_split": true,
      "cell": [1, 1],
      "occurrence": 1,
      "allow_multiple": false
    }
  ]
}
```
- `selected_slides` 可选；省略则保留原全部页序；裁剪时会自动清理保留页指向被删页的内部关系并在归档层二次校验页数。
- 单条编辑默认要求单页唯一匹配（命中多处直接拒绝执行，防止批量误改实验数据），如需定位表格单元格传 `cell: [row, col]`，或显式传 `occurrence` / `allow_multiple: true`。
- `edit_template.py` 严禁覆写原输入文件，且保持未改动文本框的几何位置、字号、配色不变。
