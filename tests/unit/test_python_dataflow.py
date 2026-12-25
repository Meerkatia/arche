"""Spark reads and writes, Kafka topics and Airflow tasks read out of Python code (langs/python_dataflow.py)."""
import ast
import textwrap

import pytest

from arche_lib.langs.python_dataflow import dataflow


def _read(code, **given):
    code = textwrap.dedent(code)
    return dataflow(ast.parse(code), code, **given)


def _steps(code, **given):
    """[(reads, writes, mode, ops)], a name followed by "?" when it is not sure."""
    def names(items):
        return sorted(f"{item['kind']}:{item['name']}{'' if item['sure'] else '?'}" for item in items)
    return [(names(s["reads"]), names(s["writes"]), s["mode"], [op[0] for op in s["ops"]]) for s in _read(code, **given).get("steps", [])]


def _dag(code):
    [dag] = _read(code)["dags"]
    names = [task["id"] for task in dag["tasks"]]
    return names, {(names[a], names[b]) for a, b in dag["edges"]}


def test_a_stream_is_followed_from_topic_to_table_across_functions():
    assert _steps("""
        TOPIC = "orders"
        def source(spark):
            return spark.readStream.format("kafka").option("subscribe", TOPIC).load()
        def clean(df):
            return df.filter("amount > 0")
        def main(spark):
            clean(source(spark)).writeStream.format("iceberg").toTable("lake.orders")
        """) == [(["topic:orders"], ["table:lake.orders"], "stream", ["filter"])]


def test_every_write_keeps_only_its_own_reads():
    assert _steps("""
        def run(spark):
            a, b = spark.table("raw.a"), spark.read.table("raw.b")
            a.write.saveAsTable("out.a")
            a.join(b, "id").groupBy("id").count().writeTo("out.ab").append()
        """) == [(["table:raw.a"], ["table:out.a"], "batch", []),
                 (["table:raw.a", "table:raw.b"], ["table:out.ab"], "batch", ["aggregate", "join"])]


def test_foreach_batch_reads_what_the_stream_reads():
    assert _steps("""
        def save(batch, batch_id):
            batch.write.mode("append").saveAsTable("lake.events")
        def run(spark):
            spark.readStream.format("kafka").option("subscribe", "events").load().writeStream.foreachBatch(save).start()
        """) == [(["topic:events"], ["table:lake.events"], "stream", [])]


def test_a_name_from_the_environment_is_its_default_and_not_sure():
    assert _steps("""
        import os
        def run(spark):
            spark.readStream.format("kafka").option("subscribe", os.getenv("TOPIC", "orders")).load().writeStream.toTable("lake.orders")
        """) == [(["topic:orders?"], ["table:lake.orders"], "stream", [])]


def test_a_name_known_only_at_run_time_is_not_guessed():
    assert _steps("""
        import sys
        def run(spark):
            spark.readStream.format("kafka").option("subscribe", sys.argv[1]).load().writeStream.format("console").start()
        """) == []


def test_kafka_clients_and_a_loop_over_topics():
    assert _steps("""
        from kafka import KafkaConsumer, KafkaProducer
        FEEDS = {"a": "topic.a", "b": "topic.b"}
        consumer = KafkaConsumer("topic.in")
        producer = KafkaProducer()
        for name, topic in FEEDS.items():
            producer.send(topic, b"x")
        """) == [(["topic:topic.in"], [], "stream", []), ([], ["topic:topic.a"], "stream", []), ([], ["topic:topic.b"], "stream", [])]


def test_code_without_these_packages_is_not_read():
    assert _read("def send(producer):\n    producer.send('orders')\n") == {}


def test_a_dag_is_read_with_groups_labels_and_chains():
    names, edges = _dag("""
        from airflow import DAG
        from airflow.models.baseoperator import chain
        from airflow.operators.empty import EmptyOperator
        from airflow.utils.edgemodifier import Label
        from airflow.utils.task_group import TaskGroup
        with DAG("d", schedule="@daily") as dag:
            start = EmptyOperator(task_id="start")
            with TaskGroup("g") as g:
                a, b = EmptyOperator(task_id="a"), EmptyOperator(task_id="b")
                a >> b
            ends = [EmptyOperator(task_id=f"end_{i + 1}") for i in range(2)]
            start >> Label("ok") >> g
            chain(g, *ends)
        """)
    assert names == ["start", "g.a", "g.b", "end_1", "end_2"]
    assert edges == {("start", "g.a"), ("g.a", "g.b"), ("g.b", "end_1"), ("end_1", "end_2")}


def test_taskflow_results_are_the_order_and_a_second_call_gets_its_own_name():
    names, edges = _dag("""
        from airflow.decorators import dag, task, task_group
        @dag(schedule=None)
        def flow():
            @task
            def extract():
                return {"rows": 1}
            @task
            def load(rows):
                print(rows)
            @task_group
            def twice(rows):
                load(rows)
                load(rows)
            twice(extract()["rows"])
        flow()
        """)
    assert names == ["extract", "twice.load", "twice.load__1"]
    assert edges == {("extract", "twice.load"), ("extract", "twice.load__1")}


def test_an_operator_waits_for_the_result_it_is_given():
    names, edges = _dag("""
        from airflow import DAG
        from airflow.operators.python import PythonOperator
        with DAG("d"):
            a = PythonOperator.partial(task_id="a", python_callable=print).expand(op_args=[[1], [2]])
            b = PythonOperator(task_id="b", python_callable=print, op_kwargs={"x": a.output})
        """)
    assert (names, edges) == (["a", "b"], {("a", "b")})


def test_one_task_written_in_two_branches_is_one_task():
    names, edges = _dag("""
        from airflow import DAG
        from airflow.operators.bash import BashOperator
        with DAG("d"):
            first = BashOperator(task_id="first", bash_command="true")
            if FAST:
                last = BashOperator(task_id="last", bash_command="true")
            else:
                last = BashOperator(task_id="last", bash_command="sleep 1")
            first >> last
        """)
    assert (names, edges) == (["first", "last"], {("first", "last")})


@pytest.mark.parametrize("call, ids", [("range(1, 6, 2)", ["t_1", "t_3", "t_5"]), ("range(N)", ["t_{}"]), ("range(100)", ["t_{}"])])
def test_a_loop_over_numbers(call, ids):
    assert _dag(f"""
        from airflow import DAG
        from airflow.operators.empty import EmptyOperator
        with DAG("d"):
            for i in {call}:
                EmptyOperator(task_id=f"t_{{i}}")
        """)[0] == ids


def test_a_dag_named_after_its_file():
    assert _read("""
        from pathlib import Path
        from airflow import DAG
        from airflow.operators.empty import EmptyOperator
        with DAG(dag_id=Path(__file__).stem):
            EmptyOperator(task_id="t")
        """)["dags"][0]["id"] == "{__name__}"


def test_a_file_with_too_much_to_follow_is_marked_and_keeps_what_was_read():
    body = "\n".join(f"    spark.table('a.t{i}').write.saveAsTable('b.t{i}')" for i in range(20000))
    found = _read("def run(spark):\n" + body + "\n")
    assert found["degraded"] and found["steps"]


def test_recursion_and_self_reference_end():
    # What the loop of calls returns is not known, so the write is not reported with a source it may not have.
    assert _steps("""
        def a(df):
            return b(df)
        def b(df):
            return a(df)
        def run(spark):
            a(spark.table("x.y")).write.saveAsTable("x.z")
        """) == []
