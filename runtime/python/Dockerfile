FROM python:3.12-slim AS test
WORKDIR /test
COPY app.py test_app.py ./
RUN python -m unittest -v

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random

WORKDIR /app
COPY app.py /app/app.py

# Run the API as an unprivileged user. Submitted source is interpreted by an
# allowlisted AST engine; it is never run by the host interpreter or a shell.
USER 65532:65532

EXPOSE 8080
CMD ["python", "-I", "/app/app.py"]
