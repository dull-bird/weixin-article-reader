# weixin-article-reader

An agent skill for reading public WeChat Official Account articles from `mp.weixin.qq.com` links.

It avoids a common failure mode where WeChat returns `HTTP 200 text/html` but the page is only a verification or shell page. The skill treats extraction as successful only when the HTML contains `id="js_content"`. If the normal fetch lacks that node, it retries with a mobile WeChat/MicroMessenger User-Agent and extracts the public article HTML returned by WeChat.

## Install

With the `skills` npm CLI:

```bash
npx skills add dull-bird/weixin-article-reader -g -a openclaw -y
```

Install for all supported agents:

```bash
npx skills add dull-bird/weixin-article-reader -g --all
```

OpenClaw native install:

```bash
npx openclaw skills install git:https://github.com/dull-bird/weixin-article-reader --global --force-install
```

## Use

Ask your agent to read or summarize a WeChat Official Account article URL:

```text
Read this WeChat article: https://mp.weixin.qq.com/s/...
```

You can also run the script directly:

```bash
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format md
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format json
```

Save Markdown output:

```bash
python3 scripts/read_weixin_article.py 'https://mp.weixin.qq.com/s/...' --format md --output article.md
```

## Output

JSON output includes:

- `ok`
- `attempt`
- `url`
- `final_url`
- `http_status`
- `content_type`
- `has_js_content`
- `title`
- `author`
- `publish_time`
- `create_time`
- `ct`
- `ct_beijing`
- `paragraphs`
- `text`
- `images`
- `diagnostics`

## Boundaries

This skill only reads public article HTML returned by WeChat. It does not use cookies, login state, paywall bypasses, or private permissions.
