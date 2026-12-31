FROM python:3.12-slim AS test
WORKDIR /test
COPY app.py test_app.py worker_security.py test_worker_security.py test_runtime_http.py ./
RUN python -m unittest discover -v && touch /test/tests-passed

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random

WORKDIR /app
COPY --from=test /test/tests-passed /app/tests-passed
COPY app.py /app/app.py
COPY worker_security.py /app/worker_security.py

# Run the API as an unprivileged user. Submitted source is interpreted by an
# allowlisted AST engine; it is never run by the host interpreter or a shell.
USER 65532:65532

EXPOSE 8080
CMD ["python", "-I", "/app/app.py"]
