# Open Questions

## CAD Parser fixture provenance

- 2026-08-27 从 `construction-police` 容器请求 `http://10.201.140.243:8080/api/detection/detect`，实际结果为 `ConnectError: [Errno 111] Connection refused`。
- 同日尝试读取 `Toucming/yyh_yolo` 的 `backend/app/api/detection.py`、`backend/app/services/detection.py` 和 `backend/cache/*.json`；网页读取失败，sparse clone 因 GitHub 443 连接超时失败。
- `tests/fixtures/cv/yyh_yolo_detection_response.json` 因此是依据已确认的真实字段层级构造的 cache-compatible fixture，并非声称从当前不可达仓库下载的原始缓存。
- 待上游可访问后，需要用 `backend/cache` 中一份代表性响应替换或核验该 fixture，重点确认 `bbox` 与 `color` 的实际编码形式。fixture 中继续移除巨大的 `detected_image` base64 字段。
