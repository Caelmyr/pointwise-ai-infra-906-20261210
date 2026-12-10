# 滚球台导览接棒工作台

记录巡展滚球台复测，查看实际报出的过门时刻，并把导览接棒提示交到下一组。场务时钟、光门观察和停场分开登记。所有入口使用 Python 3.11 标准库。

## 本机验证与命令行

```sh
export PYTHONPATH=src
python3 -m unittest discover -s tests -v
workdir=$(mktemp -d)
python3 -m rollcall --db "$workdir/show-book.json" demo
python3 -m rollcall bench --size 120
python3 -m rollcall fuzz --seed 7 --rounds 25
```

`demo` 在独立的场次簿导入两轨复测，从初始场次登记到手工定时安排、光门事件、到点和接棒，再重开场次簿读取回执。`bench` 报登记和报表的实际延迟与峰值内存。`fuzz` 比较分片与重放时的数据一致性。

## 巡展工作流

在单独的目录启一个新场次簿。以下命令可以单独重跑。`pickup` 返回提示单的 `digest`。实际接棒时用 `release` 提交 `order`、`digest` 与该场景的 `evidence`，与工作台发出的提示单匹配。

```sh
showdir=$(mktemp -d)
python3 -m rollcall --db "$showdir/show-book.json" file-trials examples/rehearsal.json
python3 -m rollcall --db "$showdir/show-book.json" review examples/blue.json
python3 -m rollcall --db "$showdir/show-book.json" open-show examples/opening.json
python3 -m rollcall --db "$showdir/show-book.json" write-notice examples/notice.json
python3 -m rollcall --db "$showdir/show-book.json" pickup examples/pickup.json
python3 -m rollcall --db "$showdir/show-book.json" log-mark examples/gate.json
python3 -m rollcall --db "$showdir/show-book.json" log-mark examples/clock.json
```

`serve --port 8080` 从同一个 `--db` 提供 HTTP。`GET /healthz` 检查服务，`GET /routes` 列举动作。`POST /api/<动作>` 接收与 CLI 相同的 JSON。字段见 [业务接口](docs/SPEC.md)，场次文件语义见 [设计](docs/DESIGN.md)。

## 可选 Docker Compose

```sh
docker compose up --build -d
curl -fsS http://127.0.0.1:19200/healthz
curl -fsS http://127.0.0.1:19200/routes
```

单个应用使用本地 `show-data` 卷。机器已有 Python 3.11 slim 镜像时支持离线构建。
