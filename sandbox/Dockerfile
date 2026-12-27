# SayDo safe box: the only place a QR link is ever opened.
FROM python:3.12-slim
# browsers go in a shared folder so the non-root user can run them
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
# Playwright's bundled node needs libatomic, which the slim image lacks
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "playwright==1.*"
RUN playwright install --with-deps chromium \
 && useradd -m visitor \
 && mkdir /out && chown visitor /out
COPY visit.py /app/visit.py
USER visitor
ENTRYPOINT ["python", "/app/visit.py"]
