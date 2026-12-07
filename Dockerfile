FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
ENV MEDREC_HOST=0.0.0.0 \
    MEDREC_PORT=8080 \
    MEDREC_DB_URL=sqlite:////data/records.db
VOLUME /data
EXPOSE 8080
CMD ["medrec-server"]
