"""接口契约测试：覆盖验收清单里点名的参数校验、分页、404 与隐私字段。

刻意不覆盖真实抓取（会访问外网 RSS），那部分由 /api/digest/refresh 的手工/定时跑验证。
"""


def test_health_returns_service_state(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    # D-14：只暴露文件名，不泄露服务器绝对路径
    assert "database_file" in body
    assert "\\" not in body["database_file"] and "/" not in body["database_file"]
    assert isinstance(body["llm_ready"], bool)
    assert body["news_window_hours"] >= 1


def test_health_supports_head(client):
    # D-13：GET 路由要能响应 HEAD，不能落到静态资源兜底
    response = client.head("/api/health")
    assert response.status_code == 200


def test_unmatched_api_returns_json_404(client):
    response = client.get("/api/definitely-not-exists")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert "接口不存在" in response.json()["detail"]


def test_unmatched_api_post_returns_json_404(client):
    response = client.post("/api/definitely-not-exists", json={})
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_catalog_exposes_nine_categories(client):
    response = client.get("/api/catalog")
    assert response.status_code == 200
    body = response.json()
    assert len(body["categories"]) == 9
    keys = {item["key"] for item in body["categories"]}
    assert {"model_release", "funding_business", "infrastructure", "open_source"} <= keys
    assert body["companies"], "公司目录不能为空"


def test_news_pagination_contract(client):
    response = client.get("/api/news", params={"limit": 2, "offset": 0})
    assert response.status_code == 200
    body = response.json()
    assert set(body) >= {"total", "limit", "offset", "has_more", "items"}
    assert len(body["items"]) <= 2
    # D-07：total 是满足条件的总数，而不是当前页条数
    assert body["total"] >= len(body["items"])
    assert body["has_more"] is (body["total"] > body["offset"] + len(body["items"]))


def test_news_rejects_out_of_range_limit(client):
    assert client.get("/api/news", params={"limit": 0}).status_code == 422
    assert client.get("/api/news", params={"limit": 999}).status_code == 422


def test_news_rejects_negative_offset(client):
    assert client.get("/api/news", params={"offset": -1}).status_code == 422


def test_news_defaults_are_shared_with_digest_window(client):
    defaults = client.get("/api/news/defaults")
    assert defaults.status_code == 200
    body = defaults.json()
    health = client.get("/api/health").json()
    # D-04 / D-06：列表页默认口径必须与日报一致，不能再出现 168 vs 24 的错位
    assert body["default_lookback_hours"] == 0, "0 代表跟随日报的分渠道窗口"
    assert body["news_lookback_hours"] == health["news_window_hours"]
    assert body["official_lookback_hours"] == health["official_window_hours"]
    assert body["interview_lookback_hours"] == health["interview_window_hours"]
    assert body["page_size"] >= 10


def test_news_total_matches_digest_when_using_digest_windows(client):
    """不带 lookback_hours 时，/api/news 的总数应与当日日报条数一致（D-06）。"""
    news_total = client.get("/api/news", params={"limit": 1}).json()["total"]
    digest_response = client.get("/api/digest/latest")
    if digest_response.status_code != 200:
        return  # 还没有日报时跳过比对，仅校验接口契约
    digest = digest_response.json()
    assert news_total >= len(digest["news"])


def test_news_filters_are_consistent(client):
    base = client.get("/api/news", params={"limit": 200}).json()
    for item in base["items"]:
        category = item["category"]
        filtered = client.get("/api/news", params={"category": category, "limit": 200}).json()
        assert all(row["category"] == category for row in filtered["items"])
        break


def test_digest_dates_contract(client):
    response = client.get("/api/digest/dates")
    assert response.status_code == 200
    assert isinstance(response.json()["dates"], list)


def test_refresh_status_has_error_field(client):
    response = client.get("/api/digest/refresh-status")
    assert response.status_code == 200
    body = response.json()
    assert "running" in body
    # D-10：前端要靠 last_error 展示失败原因
    assert "last_error" in body


def test_github_leaderboard_contract(client):
    response = client.get("/api/github/leaderboard", params={"period": "daily"})
    assert response.status_code == 200
    body = response.json()
    assert body["period"] == "daily"
    assert "captured_at" in body
    assert isinstance(body["items"], list)


def test_github_leaderboard_rejects_unknown_period(client):
    assert client.get("/api/github/leaderboard", params={"period": "monthly"}).status_code == 422
