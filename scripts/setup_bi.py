import json
import os
from urllib.parse import quote_plus

from superset.app import create_app
from superset import db, security_manager

TITLE = "Персонажи — аналитический дашборд"
SLUG = "characters-dashboard"
METRICS = [
    ("total_characters", "Всего персонажей", "SUM(total_characters)", ",.0f"),
    ("alive_characters", "Живые персонажи", "SUM(alive_characters)", ",.0f"),
    ("dead_characters", "Погибшие персонажи", "SUM(dead_characters)", ",.0f"),
    ("alive_share", "Доля живых", "SUM(alive_characters) / NULLIF(SUM(total_characters), 0)", ",.1%"),
]


def main():
    app = create_app()
    with app.app_context():
        from superset.models.core import Database
        from superset.connectors.sqla.models import SqlaTable, SqlMetric
        from superset.models.slice import Slice
        from superset.models.dashboard import Dashboard
        admin = security_manager.find_user(username=os.environ.get("SUPERSET_ADMIN_USERNAME", "admin"))
        if not admin:
            raise RuntimeError("Сначала выполните docker compose run --rm superset-init")
        existing = db.session.query(Dashboard).filter_by(slug=SLUG).one_or_none()
        if existing:
            print(f"Дашборд уже существует: /superset/dashboard/{SLUG}/ (id={existing.id})")
            return

        database = db.session.query(Database).filter_by(database_name="Витрина Рик и Морти").one_or_none()
        if database is None:
            database = Database(database_name="Витрина Рик и Морти", expose_in_sqllab=True)
            database.sqlalchemy_uri = (
                "postgresql+psycopg2://bi_reader:bi_password@postgres:5432/"
                + quote_plus(os.environ.get("POSTGRES_DB", "raw_data"))
            )
            db.session.add(database)
            db.session.flush()

        dataset = db.session.query(SqlaTable).filter_by(database_id=database.id,
            schema="dm", table_name="characters_stats").one_or_none()
        if dataset is None:
            dataset = SqlaTable(database=database, schema="dm", table_name="characters_stats",
                owners=[admin])
            db.session.add(dataset)
            db.session.flush()
        dataset.fetch_metadata()
        dataset.description = "Гранулярность: статус × происхождение. Число персонажей."
        for name, label, expression, fmt in METRICS:
            metric = next((m for m in dataset.metrics if m.metric_name == name), None)
            if metric is None:
                metric = SqlMetric(metric_name=name, table=dataset)
                db.session.add(metric)
            metric.verbose_name = label
            metric.expression = expression
            metric.d3format = fmt
        db.session.flush()

        common = {"datasource": f"{dataset.id}__table", "time_range": "No filter",
            "adhoc_filters": [], "row_limit": 1000}
        specs = [
            ("Всего персонажей", "big_number_total", {"metric": "total_characters", "y_axis_format": ",.0f"}),
            ("Живые персонажи", "big_number_total", {"metric": "alive_characters", "y_axis_format": ",.0f"}),
            ("Доля живых", "big_number_total", {"metric": "alive_share", "y_axis_format": ",.1%"}),
            ("Персонажи по статусу", "echarts_timeseries_bar", {"metrics": ["total_characters"],
                "x_axis": "status_bucket", "groupby": [], "order_desc": True,
                "y_axis_format": ",.0f", "x_axis_title": "Статус", "y_axis_title": "Число персонажей"}),
            ("Персонажи по происхождению", "echarts_timeseries_bar", {"metrics": ["total_characters"],
                "x_axis": "origin_type", "groupby": [], "order_desc": True,
                "y_axis_format": ",.0f", "x_axis_title": "Происхождение", "y_axis_title": "Число персонажей"}),
        ]
        charts = []
        for name, kind, options in specs:
            chart = db.session.query(Slice).filter_by(slice_name=name,
                datasource_id=dataset.id, datasource_type="table").first()
            if chart is None:
                chart = Slice(slice_name=name, datasource_id=dataset.id,
                    datasource_type="table", owners=[admin])
                db.session.add(chart)
            chart.viz_type = kind
            chart.description = "Дашборд ДЗ3. Источник: dm.characters_stats."
            chart.params = json.dumps({**common, "viz_type": kind, **options}, ensure_ascii=False)
            db.session.flush()
            charts.append(chart)

        positions = {
            "DASHBOARD_VERSION_KEY": "v2",
            "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
            "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": ["ROW-1", "ROW-2"], "parents": ["ROOT_ID"]},
            "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": TITLE}},
        }
        for row, row_charts in [(1, charts[:3]), (2, charts[3:])]:
            row_id = f"ROW-{row}"
            ids = [f"CHART-{c.id}" for c in row_charts]
            positions[row_id] = {"id": row_id, "type": "ROW", "children": ids,
                "parents": ["ROOT_ID", "GRID_ID"], "meta": {"background": "BACKGROUND_TRANSPARENT"}}
            for chart, chart_id in zip(row_charts, ids):
                positions[chart_id] = {"id": chart_id, "type": "CHART", "children": [],
                    "parents": ["ROOT_ID", "GRID_ID", row_id], "meta": {
                        "chartId": chart.id, "sliceName": chart.slice_name,
                        "uuid": str(chart.uuid), "width": 4 if row == 1 else 6,
                        "height": 22 if row == 1 else 50}}
        scope = {"rootPath": ["ROOT_ID"], "excluded": []}
        filters = [
            {"id": "NATIVE_FILTER-status", "name": "Статус", "filterType": "filter_select",
                "targets": [{"datasetId": dataset.id, "column": {"name": "status_bucket"}}],
                "scope": scope, "cascadeParentIds": [], "controlValues": {
                    "multiSelect": False, "enableEmptyFilter": False,
                    "defaultToFirstItem": False, "searchAllOptions": False},
                "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
                "type": "NATIVE_FILTER"},
            {"id": "NATIVE_FILTER-origin", "name": "Происхождение", "filterType": "filter_select",
                "targets": [{"datasetId": dataset.id, "column": {"name": "origin_type"}}],
                "scope": scope, "cascadeParentIds": [], "controlValues": {
                    "multiSelect": False, "enableEmptyFilter": False,
                    "defaultToFirstItem": False, "searchAllOptions": False},
                "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
                "type": "NATIVE_FILTER"},
        ]
        dashboard = Dashboard(dashboard_title=TITLE, slug=SLUG, published=True,
            owners=[admin], slices=charts, position_json=json.dumps(positions, ensure_ascii=False),
            json_metadata=json.dumps({"native_filter_configuration": filters,
                "color_scheme": "supersetColors", "refresh_frequency": 0}, ensure_ascii=False))
        db.session.add(dashboard)
        db.session.commit()
        print(f"ГОТОВО: /superset/dashboard/{SLUG}/; dataset={dataset.id}; 5 графиков и 2 фильтра")


if __name__ == "__main__":
    main()