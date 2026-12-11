FROM python:3.11-slim
WORKDIR /relief
COPY src ./src
ENV PYTHONPATH=/relief/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 23010
CMD ["python", "-m", "relieflab", "--home", "/press", "serve", "--listen", "0.0.0.0", "--port", "23010"]
