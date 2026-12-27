# slide-renderer

设计语言代码化渲染器：输入固定 JSON 契约，输出符合**全屏叙事暗色版**设计 spec 的单页飞书 Slides XML，可直接喂 `lark-cli slides +add-slide`。

配套项目：[ppt-doctor-mcp](https://github.com/shanqiu-123/ppt-doctor-mcp)（体检归并）、[slide-contact-sheet](https://github.com/shanqiu-123/slide-contact-sheet)（整稿自检）、[marp-to-renderer](https://github.com/shanqiu-123/marp-to-renderer)（Marp 草稿→JSON 转换）。四者合起来覆盖高端 PPT 的“写 → 查 → 修 → 草稿导入”链路，本项目负责“写”这一环的自动化。

## 动机

历史成稿的 style-spec（色板/字号阶梯/对齐轴/组件坐标）只存在于会话记忆里，换一次会话就丢了。本工具把 spec 固化成代码常量：**改风格只改一处，写页不再依赖会话记忆，渲染结果永远确定。**

## 用法

```bash
# 渲染单页：JSON → <slide> XML
python slide_render.py page.json page.xml

# 确定性自检：同一 JSON 渲染 5 次 SHA256 必须一致
python slide_render.py --selftest

# 真机闭环（lark-cli 两步创建）
lark-cli slides +create --title "测试"
lark-cli slides +add-slide --presentation <PID> --slide "@./page.xml"
```

## JSON 契约

```json
{
  "kicker": "第二章 · 方法",
  "title": "方法比结果更可复用",
  "points": ["第一点", "第二点", "第三点"],
  "kpi": {"value": "3 套", "label": "成稿产出"},
  "section": 2, "total_sections": 4,
  "note": "演讲备注"
}
```

除 `title` 外全部可选；`points` 最多取 3 条。

## spec v1（全屏叙事暗色版）

| 项 | 值 |
|---|---|
| 画布 | 960×540 |
| 色板 | 暗底 rgb(24,24,24) / 主字 rgba(245,241,233,1) / 次字 rgba(156,156,148,1) / 强调金 rgba(212,165,90,1) |
| 字号阶梯 | 68 / 40 / 21 / 14（4 档，与 ppt-doctor narrative 规格一致） |
| 主对齐轴 | x=80 |
| 组件 | kicker(80,64)、title(80,104)、points(80,240)、KPI(680,240)、进度点(800,66) |

## v0.5 变更（2026-12-27）

KPI 与 kicker 文本框宽度自适应：新增 `_est_text_width`（系数镜像 xml_lint 的 per-glyph 口径），
KPI 块随文本加宽、右缘钉在 880 向左扩展，短文本保持原 200px 框不变；kicker 同理（上限 720）。
修复“4.5万㎡”等长 KPI 文本 `wrap="false"` 溢出问题（详见踩坑第 4 条）。

## 验收记录

1. 确定性：同一 JSON 渲染 5 次 SHA256 一致 ✅（v0.5 复测通过）
2. lint：ppt skill xml_lint 全绿，release_ready=true ✅
3. 真机：lark-cli 两步创建写入，截图渲染符合 spec（暗底/金色 kicker/白大标/KPI/进度点）✅
4. 回归：短 KPI（“3 套”）渲染框保持原坐标不变 ✅；长 KPI（“4.5万㎡”）lint 通过、真机无溢出 ✅

## 踩坑记录

1. **Slides SXSD 不接受 XML 声明**：输出必须是裸 `<slide>`，带 `<?xml ...?>` 会被 xml_lint 判 `sxsd_unsupported_declaration` 拦截。
2. **颜色格式分工**：页面元素用 `color` 属性 + `rgba()`；`fontColor` 只存在于 `<theme><textStyles>`，别写混。
3. **短文本一律 `wrap="false"`**：kicker、标题、KPI 数字都是单行，先留足宽度再禁折行，避免不等宽字符导致的意外断行。
4. **固定宽度 + wrap=false 是隐形炸弹**：KPI 框写死 200px，长数字/长标签估宽 261px 直接溢出，真机截图不露馅（溢出方向还在画布内），**lint 才是唯一裁判**。修复：文本框宽度用镜像 lint 口径的估宽函数自适应，右缘对齐。

## License

MIT
