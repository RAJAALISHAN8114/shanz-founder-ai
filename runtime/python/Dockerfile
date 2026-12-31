FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

# Run the API as an unprivileged user. The service has no shell-based job runner.
USER 65532:65532

EXPOSE 8080
CMD ["python", "-I", "/app/app.py"]
