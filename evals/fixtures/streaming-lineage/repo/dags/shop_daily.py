from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.utils.task_group import TaskGroup

from jobs.checks import row_counts

MODELS = ["daily_sales", "top_stores"]

with DAG("shop_daily", schedule="0 1 * * *", start_date=datetime(2026, 1, 1), catchup=False) as dag:
    ingest = SparkSubmitOperator(task_id="ingest", application="jobs/ingest_orders.py")
    with TaskGroup("models") as models:
        previous = None
        for model in MODELS:
            run = BashOperator(task_id=model, bash_command=f"spark-sql -f sql/{model}.sql")
            if previous is not None:
                previous >> run
            previous = run
    check = PythonOperator(task_id="check", python_callable=row_counts)
    exports = [BashOperator(task_id=f"export_{n}", bash_command=f"echo export {n}") for n in range(2)]
    ingest >> models >> check >> exports
