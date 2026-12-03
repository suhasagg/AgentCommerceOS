FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY commerce commerce
RUN pip install --no-cache-dir . && useradd --uid 10001 --create-home commerce && mkdir /data && chown commerce:commerce /data
USER commerce
ENV COMMERCE_DB=/data/commerce.db
EXPOSE 8000
CMD ["uvicorn","commerce.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
