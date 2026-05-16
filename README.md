# r_u_good_girl

这是一个 AstrBot 插件。

它会拦截类似下面的问题：

- `南条是好女孩吗`
- `小张是好女孩吗？`

然后自动回复对应句式，例如：

- `别逗你南条姐笑了`
- `别逗你小张姐笑了`

## 功能

- 支持默认回复模板
- 支持按名字设置例外句式
- 支持群聊 / 私聊 / 全部范围生效
- 支持自定义匹配正则
- 支持普通整句发送
- 支持逐字竖排发送
- 支持逐字发送延迟和随机抖动
- 支持命中后停止事件传播，避免继续交给后续插件或 LLM

## 安装

将仓库克隆到 AstrBot 的插件目录：

```bash
cd AstrBot/data/plugins
git clone https://github.com/Rhongomiant1227/r_u_good_girl.git astrbot_plugin_good_girl
```

然后在 AstrBot WebUI 里重载插件，或重启 AstrBot。

## 简单用法

安装并启用插件后，直接发送：

```text
南条是好女孩吗
```

默认会回复：

```text
别逗你南条姐笑了
```

如果你想给某些名字换句式，可以在插件配置的 `名字例外句式` 里添加规则，例如：

- `target_name`: `南条`
- `reply_template`: `{target}当然是好女孩`

如果你想逐字竖排发，可以把：

- `send_mode` 设为 `vertical`
- `vertical_delay_ms` 设为字间基础延迟
- `vertical_jitter_ms` 设为随机抖动范围

这样回复会变成：

```text
别
逗
你
南
条
姐
笑
了
```
