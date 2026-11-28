# claude-code-repro

Zenn の記事で使った、Claude Code の動きを手元で確かめるスクリプトです。どれも Python の標準ライブラリだけで動きます。

| スクリプト | 確かめること | 記事 |
|---|---|---|
| [sigint-exit-code/repro_interrupt.py](sigint-exit-code/repro_interrupt.py) | SIGINT で止めた `claude -p` が終了コード 0 を返す | [SIGINT で止めた claude -p が「成功」を返していた](https://zenn.dev/usagit/articles/40e16633e9f62f) |
| [allowedtools/repro_tools_flag.py](allowedtools/repro_tools_flag.py) | `--allowedTools Read` だけでは Bash を止められない。絞るのは `--tools` | 準備中 |

## 動かす

Claude Code にログインした端末で打ちます。

```sh
python3 sigint-exit-code/repro_interrupt.py
python3 allowedtools/repro_tools_flag.py
```

- 本物の `claude -p`（モデルは haiku）を 2〜3 回呼びます。Max・Pro のプランなら、プランの使用量を使います
- `ANTHROPIC_API_KEY` は子プロセスに渡しません。渡すと、プランではなく API キーの従量課金になるためです
- `allowedtools/repro_tools_flag.py` の 1 回目は、モデルが本当に Bash で `date` を動かします。そのため、空の一時ディレクトリで動かします
- 環境変数 `CLAUDE_BIN` で `claude` の場所を差し替えられます。偽の `claude` を指せば、本物を呼ばずに動きを試せます

## 確かめた版

記事に載せた結果は、macOS の Claude Code 2.1.308 と 2.1.319 で打ったものです。版が上がったら打ち直してみてください。

## ライセンス

[MIT](LICENSE)
