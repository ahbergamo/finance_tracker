import json
import re
from sqlalchemy import event
from app import db
from tests.routes.utils import login


def test_index_shows_loading_screen_that_opens_dashboard(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Loading FRacker" in html
    assert 'location.replace("/dashboard")' in html


def test_index_does_not_touch_the_database(app, client):
    login(client, "user1", "test123")
    queries = []
    with app.app_context():
        engine = db.engine
    listener = lambda *args: queries.append(args[2])  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert client.get("/").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert queries == []


def test_dashboard_without_login_still_goes_to_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


def test_pages_load_nothing_from_outside_sites(client):
    login(client, "user1", "test123")
    for path in ("/", "/login", "/dashboard", "/transactions", "/categories", "/reports/monthly", "/reports/budgets"):
        html = client.get(path).get_data(as_text=True)
        outside = re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
        # The only outside link allowed is the footer's link to report an issue.
        assert [url for url in outside if "github.com/ahbergamo" not in url] == [], path


def test_library_files_are_cached_but_app_files_are_checked(client):
    library = client.get("/static/vendor/bootstrap-5.3.0/bootstrap.min.css")
    assert library.status_code == 200
    assert library.cache_control.max_age == 365 * 24 * 60 * 60
    library.close()
    own = client.get("/static/css/base.css")
    assert own.status_code == 200
    assert own.cache_control.max_age is None
    own.close()


def test_linked_library_files_exist(client):
    login(client, "user1", "test123")
    html = client.get("/dashboard").get_data(as_text=True)
    files = set(re.findall(r'(?:src|href)="(/static/vendor/[^"]+)"', html))
    assert files == {
        "/static/vendor/bootstrap-5.3.0/bootstrap.min.css",
        "/static/vendor/bootstrap-5.3.0/bootstrap.bundle.min.js",
        "/static/vendor/bootstrap-icons-1.10.5/bootstrap-icons.min.css",
        "/static/vendor/chartjs-4.6.3/chart.umd.min.js",
        "/static/vendor/sortablejs-1.15.0/Sortable.min.js",
    }
    for path in files | {"/static/vendor/bootstrap-icons-1.10.5/fonts/bootstrap-icons.woff2"}:
        response = client.get(path)
        assert response.status_code == 200, path
        response.close()


def test_manifest_starts_at_the_loading_screen(client):
    response = client.get("/static/manifest.json")
    manifest = json.loads(response.get_data(as_text=True))
    response.close()
    assert manifest["start_url"] == "/"
    assert client.get(manifest["icons"][0]["src"]).status_code == 200


def test_top_bar_stays_clear_of_the_iphone_status_bar(client):
    """Home screen apps on newer iOS blur the status bar area unless the page sits below it under a pinned bar."""
    login(client, "user1", "test123")
    html = client.get("/dashboard").get_data(as_text=True)
    assert '<meta name="apple-mobile-web-app-status-bar-style" content="default">' in html
    assert re.search(r'<nav class="[^"]*\bsticky-top\b', html)
