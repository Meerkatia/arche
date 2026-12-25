"""data_steps, dags and topic edges in graph.json: names from other files, topic patterns, stream definitions."""
import time

import pytest

from arche_lib import dataflow
from test_graph_multilang import _graph

READ = "def run(spark):\n    spark.readStream.format('kafka').option({option!r}, {topic}).load().writeStream.toTable('lake.t')\n"


def _topic_edges(graph):
    return {(e["from"][5:], e["to"][5:], e["table"], e["status"]) for e in graph["edges"] if e["kind"] == "READS" and e["table"].startswith("kafka:")}


def test_a_topic_name_is_followed_into_the_file_that_defines_it():
    graph = _graph({
        "conf.py": "import os\nORDERS = 'orders'\nALERTS = os.getenv('ALERTS', 'alerts')\nclass Settings:\n    topic = 'clicks'\nsettings = Settings()\n",
        "send.py": "from kafka import KafkaProducer\nimport conf\np = KafkaProducer()\np.send(conf.ORDERS, b'')\np.send(conf.ALERTS, b'')\np.send('clicks', b'')\n",
        "a.py": "from conf import ORDERS as T\n" + READ.format(option="subscribe", topic="T"),
        "b.py": "from conf import ALERTS\n" + READ.format(option="subscribe", topic="ALERTS"),
        "c.py": "from conf import settings\n" + READ.format(option="subscribe", topic="settings.topic"),
    })
    # Only a plain constant is sure: the environment can replace a default, and a settings object may read it.
    assert _topic_edges(graph) == {("a.py", "send.py", "kafka:orders", "verified"), ("b.py", "send.py", "kafka:alerts", "inferred"),
                                   ("c.py", "send.py", "kafka:clicks", "inferred")}


def test_a_topic_pattern_reads_the_topics_it_matches():
    graph = _graph({
        "send.py": "from kafka import KafkaProducer\np = KafkaProducer()\nfor t in ('shop.orders', 'shop.refunds', 'ops.logs'):\n    p.send(t, b'')\n",
        "job.py": READ.format(option="subscribePattern", topic="r'shop\\..*'"),
    })
    assert {(table, status) for _, _, table, status in _topic_edges(graph)} == {("kafka:shop.orders", "inferred"), ("kafka:shop.refunds", "inferred")}


@pytest.mark.parametrize("pattern", [r"(a+)+$", r"a.*a.*a.*b", "[a-z", "(?:a|a)*b"])
def test_a_pattern_that_could_run_long_is_not_run(pattern):
    start = time.perf_counter()
    assert dataflow._matches({"kind": "topic_pattern", "name": pattern}, ["a" * 200]) == []
    assert time.perf_counter() - start < 1


def test_a_stream_definition_writes_the_table_that_sql_reads():
    stream = "name: s\nsource:\n  type: kafka\n  topic: {topic}\nsink:\n  type: iceberg\n  catalog:\n    name: lab\n  table: shop.raw\n"
    graph = _graph({"s.yaml": stream.format(topic="orders"), "q.sql": "CREATE TABLE lab.shop.daily AS SELECT * FROM lab.shop.raw;\n"})
    assert [(s["reads"][0]["data"], s["writes"][0]["data"]) for s in graph["data_steps"]] == [("kafka:orders", "lab.shop.raw")]
    assert {("q.sql", "s.yaml", "lab.shop.raw")} == {(e["from"][5:], e["to"][5:], e["table"]) for e in graph["edges"] if e["kind"] == "READS"}
    unknown = _graph({"s.yaml": stream.format(topic="${TOPIC}")})
    assert unknown["data_steps"][0]["reads"][0]["status"] == "unresolved" and not _topic_edges(unknown)


def test_a_dag_points_to_the_files_its_tasks_run():
    graph = _graph({
        "dags/flow.py": ("from pathlib import Path\nfrom airflow import DAG\nfrom airflow.operators.bash import BashOperator\n"
                         "from airflow.operators.python import PythonOperator\nfrom lib.checks import count\n"
                         "with DAG(Path(__file__).stem, schedule='@daily'):\n"
                         "    a = BashOperator(task_id='a', bash_command='spark-submit jobs/load.py --day {{ ds }}')\n"
                         "    a >> PythonOperator(task_id='b', python_callable=count)\n"),
        "jobs/load.py": "print(1)\n", "lib/__init__.py": "", "lib/checks.py": "def count():\n    pass\n"})
    [dag] = graph["dags"]
    assert (dag["id"], dag["schedule"], dag["edges"]) == ("flow", "@daily", [[0, 1]])
    assert [[run["to"] for run in task["runs"]] for task in dag["tasks"]] == [["file:jobs/load.py"], ["file:lib/checks.py"]]


def test_a_repository_without_pipelines_has_neither_key():
    graph = _graph({"a.py": "import os\n"})
    assert "data_steps" not in graph and "dags" not in graph
