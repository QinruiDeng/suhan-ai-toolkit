# SpacetimeAI 中转站 GPT Image 2.5 接口与排错手册

## 1. 认证与安全配置

- **Base URL**：`https://spacetimeai.cc/v1`（OpenAI 兼容接口）
- **密钥加载优先级**：
  1. 进程环境变量 `SPACETIMEAI_API_KEY`
  2. Skill 本地配置文件 `~/.gemini/config/skills/suhan-cvpr-fig/.env`（权限 `600`，已在 `.gitignore` 中排除，严禁提交到仓库或写入日志/文档）
- **配置变量**：
  ```bash
  SPACETIMEAI_API_KEY=sk-...
  SPACETIMEAI_BASE_URL=https://spacetimeai.cc/v1
  SPACETIMEAI_DEFAULT_MODEL=gpt-image-2.5-sunburst
  ```

---

## 2. 已实测可用图像模型与别名

| CLI 别名 (`--model`) | 实际 API 模型 ID | 适用场景 | 推荐 `quality` |
| :--- | :--- | :--- | :--- |
| `sunburst`（默认） | `gpt-image-2.5-sunburst` | 顶会主图/模块图正式出图与多轮局部精准编辑（文字拼写与结构一致性最强） | `high`（极致细节可用 `xhigh` / `max`） |
| `flare` | `gpt-image-2.5-flare` | 早期快速构图试错、低成本多版式探索 | `medium` / `high` |
| `image2` | `gpt-image-2` | 兼容备选回退 | `high` |

> **说明**：`spacetimeai.cc` 的 `/v1/models` 不存在字面 ID `gpt-image-2.5`，因此脚本通过别名自动解析到 `gpt-image-2.5-sunburst` 或 `gpt-image-2.5-flare`；同时也支持传入任意原始模型 ID 透传。

---

## 3. CLI 常用命令速查

所有命令均支持 `--json` 输出统一结构化字段（`ok`, `mode`, `model`, `version`, `image_path`, `meta_path`, `prompt_path`, `archived_files`, `elapsed_sec`, `inspect`, `models_found`, `error`）。

```bash
# 1. 连通性与模型核验（零额度消耗）
python3 ~/.gemini/config/skills/suhan-cvpr-fig/scripts/generate_figure.py check --json

# 2. 首轮文生图（POST /v1/images/generations）
python3 ~/.gemini/config/skills/suhan-cvpr-fig/scripts/generate_figure.py generate \
  --prompt-file ./fig_prompt.txt \
  --out-dir ./figures \
  --name fig2_overview \
  --model sunburst \
  --size 2048x1024 \
  --quality high \
  --json

# 3. 多轮局部精修（POST /v1/images/edits，带入上一轮原图）
python3 ~/.gemini/config/skills/suhan-cvpr-fig/scripts/generate_figure.py edit \
  --image ./figures/fig2_overview_v1.0001.png \
  --prompt-file ./fig_edit_r2.txt \
  --out-dir ./figures \
  --name fig2_overview \
  --model sunburst \
  --size 2048x1024 \
  --quality high \
  --json

# 4. 本地无网图像预检（尺寸、近白底占比、四边触边裁切风险；接续上一步已生成 v1.0002，v1.0001 已归档至 figures/tmp/fig-iterations/）
python3 ~/.gemini/config/skills/suhan-cvpr-fig/scripts/generate_figure.py inspect \
  ./figures/fig2_overview_v1.0002.png --json
```

> **预检字段口径**：
> - `white_bg_ratio`：将透明图（RGBA/LA/透明调色板）先合成到纯白画布后，计算 RGB 三通道均 `>= 245`（近白）像素占比；无 Pillow 时为 `null`。
> - `edge_touch_risk`：对象 `{top, bottom, left, right, nonwhite_ratios}`（四边外缘 4px 非近白像素占比超过 `2%` 则对应方向为 `true`）；无 Pillow 时为 `null`。

---

## 4. 常见错误与降级排错策略

| 现象 / HTTP 状态码 | 原因定位 | 处理策略 |
| :--- | :--- | :--- |
| `403 Forbidden (error code: 1010)` | Cloudflare 拦截默认 `Python-urllib` UA | `generate_figure.py` 已内置显式 `User-Agent: suhan-cvpr-fig/1.0`；若自定义脚本直调中转站，务必设置合法 `User-Agent` |
| `401 Unauthorized` | 密钥失效、额度用尽或未加载 `.env` | 运行 `check --json` 核验；提示用户检查 `https://spacetimeai.cc/usage` 余额与密钥 |
| `400 Bad Request`（提示不支持某 `size`） | 中转站或上游仅接受标准宽高（如 `1536x1024`、`1024x1024`、`1024x1536`、`auto`） | 将 `--size` 降级为 `1536x1024`（横向主图）或 `1024x1024`（模块图）重试 |
| `400 Bad Request`（提示不支持 `quality=xhigh/max`） | 中转站透传限制 | 将 `--quality` 降级为 `high` 或 `auto` |
| `400/404/405` on `/v1/images/edits` | 极少数中转渠道未开放 `edits` 多图或 `markup` 字段 | 去掉 `--markup` 仅传单张 `--image` 重试；若渠道彻底不支持 `edits`，降级为强化版 `generate` 并如实告知用户 |
| Cloudflare `HTTP 524`（120s 网关超时） | Phase 2 高密度母版图使用 `sunburst` 时，上游未在网关时限内返回结果 | 停止重放原付费请求，记录请求标识并核对用量。保留提示词、尺寸及参考图，直接切换 `--model flare --quality high` 快速定型构图。延长客户端超时无法延长网关时限，重复提交有重复扣费风险 |
| `429 Too Many Requests` / `500` / `502` / `503` / `504` / 超时 | 中转站限流、上游高负载或网关超时 | 付费 POST 仅对 `429`/`500`/`502`/`503` 自动指数退避重试（默认 `--retries 2`）；**`504` 与网络读取中断不自动重试付费 POST** 以防重复扣费（安全 GET 检查与图片 URL 下载仍自动重试）。持续拥堵时可延长 `--timeout 240` 或切 `--model flare` |
| 生成图片触边裁切（`edge_touch_risk` 任一方向 `top`/`bottom`/`left`/`right` 为 `true`） | 模型把元素画到画布最边缘 | 在下一轮 `edit` Prompt 中显式加入 `"Add 5% pure white outer margin on all four edges without shrinking text legibility"` |
