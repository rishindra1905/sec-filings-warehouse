# Airflow image with the pipeline's Python packages added.
FROM apache/airflow:3.2.2
COPY requirements.txt requirements-cloud.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements-cloud.txt
