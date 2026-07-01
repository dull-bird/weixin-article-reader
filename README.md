# 微信公众号阅读.skill

一个用于读取公开微信公众号文章的 Agent Skill，支持 `mp.weixin.qq.com` 链接。

它解决的是一个常见问题：微信经常返回 `HTTP 200 text/html`，但页面实际只是验证页或空壳脚本页，不包含正文。这个 skill 不会只凭 HTTP 200 判断成功，而是检查 HTML 里是否存在 `id="js_content"`。如果普通抓取没有正文节点，会自动换成微信内置浏览器风格的移动 User-Agent 重试，然后抽取公开返回的文章 HTML。

## 安装

使用 `skills` npm CLI 安装到 OpenClaw：

```bash
npx skills add dull-bird/weixin-gongzhonghao-yuedu.skill -g -a openclaw -y
```

安装到所有支持的 agent：

```bash
npx skills add dull-bird/weixin-gongzhonghao-yuedu.skill -g --all
```

也可以使用 OpenClaw 原生命令安装：

```bash
npx openclaw skills install git:https://github.com/dull-bird/weixin-gongzhonghao-yuedu.skill --global --force-install
```

> 注意：`skills` npm CLI 当前使用的是 `add` 子命令，不是 `install`。

## 使用

直接把微信公众号文章链接发给 agent：

```text
帮我阅读并总结这篇微信公众号文章：https://mp.weixin.qq.com/s/...
```

也可以直接运行脚本：

```bash
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format md
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format json
```

保存为 Markdown：

```bash
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format md --output article.md
```

## 输出字段

JSON 输出包含：

- `ok`：是否成功抽取正文
- `attempt`：使用普通桌面 UA 还是微信 UA
- `url`：原始 URL
- `final_url`：最终 URL
- `http_status`：HTTP 状态码
- `content_type`：响应类型
- `has_js_content`：是否存在正文节点
- `title`：标题
- `author`：作者/公众号名
- `publish_time`：发布时间
- `create_time`：页面中的创建时间
- `ct`：页面时间戳
- `ct_beijing`：`ct` 换算后的北京时间
- `paragraphs`：正文段落
- `text`：合并后的正文
- `images`：图片链接
- `diagnostics`：失败或降级原因

## 边界

这个 skill 只读取微信服务器公开返回的文章 HTML。它不会使用 Cookie、微信登录态、付费绕过、私密权限或其他访问控制绕过手段。

内部 skill 名称仍是 `weixin-article-reader`，因为 Agent Skill 的 `SKILL.md` frontmatter 名称需要使用 ASCII hyphen-case。

> GitHub 仓库 URL 使用 ASCII slug `weixin-gongzhonghao-yuedu.skill`；中文名「微信公众号阅读.skill」保留为 README 标题和展示名称。
