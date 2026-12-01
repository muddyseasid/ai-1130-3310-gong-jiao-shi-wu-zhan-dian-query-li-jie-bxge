> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 公交失物站点查询理解

客运站失物登记员用它处理乘客失物检索留言，取得分站可执行的失物查询工单。解析线路与方向、站名异写和夜班跨日时间，按设备枢纽消歧并生成站点联查范围。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m tour_modes.cli file-lost-query --summary
docker compose exec -T app python -m tour_modes.cli file-lost-query --case exception --summary
docker compose exec -T app python -m tour_modes.cli inspect rider_note
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18269/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

[业务规格](docs/SPEC.md)
