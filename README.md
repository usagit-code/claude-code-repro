# claude-code-repro

[![test](https://github.com/usagit-code/claude-code-repro/actions/workflows/test.yml/badge.svg)](https://github.com/usagit-code/claude-code-repro/actions/workflows/test.yml)

`claude -p`（Claude Code のヘッドレスモード）を子プロセスとして動かすときに、つまずきやすい動きを手元で確かめるスクリプトです。どれも Python の標準ライブラリだけで動きます。

## 何が分かるか

| スクリプト | 確かめること | 記事 |
|---|---|---|
| [allowedtools/repro_tools_flag.py](allowedtools/repro_tools_flag.py) | `--allowedTools Read` だけでは Bash を止められない。絞るのは `--tools` | [--allowedTools Read だけでは Bash を止められない](https://zenn.dev/usagit/articles/94fb79c404dfe6) |
| [sigint-exit-code/repro_interrupt.py](sigint-exit-code/repro_interrupt.py) | SIGINT で止めた `claude -p` は終了コード 0 を返す。SIGTERM は 143 | [SIGINT で止めた claude -p は終了コード 0 を返す](https://zenn.dev/usagit/articles/40e16633e9f62f) |
| [env-scrub/repro_env_scrub.py](env-scrub/repro_env_scrub.py) | `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1` は、モデルの Bash から名前が `_TOKEN` で終わる変数を消す | 準備中 |
| [mcp-disallowed/repro_mcp_disallow.py](mcp-disallowed/repro_mcp_disallow.py) | `--disallowedTools "mcp__*"` で道具を隠しても、MCP のサーバーは起動する | 準備中 |
| [headless-call/headless_call.py](headless-call/headless_call.py) | 上の注意をまとめた呼び出し方の雛形（道具の絞り方・環境変数・止め方・最後まで走ったかの判定） | 準備中 |

## 動かす

Claude Code にログインした端末で打ちます。

```sh
python3 allowedtools/repro_tools_flag.py
python3 sigint-exit-code/repro_interrupt.py
python3 env-scrub/repro_env_scrub.py
python3 mcp-disallowed/repro_mcp_disallow.py
```

- 本物の `claude -p`（モデルは haiku）を 1 本につき 2〜3 回呼びます。Max・Pro のプランなら、プランの使用量を使います
- `ANTHROPIC_API_KEY` は子プロセスに渡しません。渡すと、プランではなく API キーの従量課金になるためです
- `allowedtools/repro_tools_flag.py` の 1 回目は、モデルが本当に Bash で `date` を動かします。そのため、空の一時ディレクトリで動かします
- 環境変数 `CLAUDE_BIN` で `claude` の場所を差し替えられます

## テスト

`tests/fakes/` の偽の `claude` を `CLAUDE_BIN` で指し、各スクリプトが表を正しく作るかを確かめます。本物の `claude` もログインも要りません。

```sh
python3 -m unittest discover -s tests -v
```

偽物が確かめるのは、スクリプトの読み取りと表の作り方だけです。Claude Code そのものの動きは、上のスクリプトを本物に対して打って確かめてください。

## 確かめた版

記事に載せた結果は、macOS の Claude Code 2.1.308〜2.1.319 で打ったものです。版が上がったら打ち直してみてください。

## ライセンス

[MIT](LICENSE)
