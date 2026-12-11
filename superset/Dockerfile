FROM apache/superset:6.0.0
USER root
RUN . /app/.venv/bin/activate && uv pip install --allow-insecure-host pypi.org --allow-insecure-host files.pythonhosted.org psycopg2-binary==2.9.10
USER superset