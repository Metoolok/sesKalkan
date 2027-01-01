# İşlemciyle çalışan sürüm. Kurulum: docker build -t seskalkan .
# Çalıştırma: docker run -p 127.0.0.1:7860:7860 -v seskalkan-modeller:/home/app/.cache seskalkan
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libportaudio2 \
    && rm -rf /var/lib/apt/lists/* && useradd -m app
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
COPY app app
COPY src src
COPY models models
COPY scenarios scenarios
RUN mkdir -p /home/app/.cache && chown -R app /home/app/.cache
USER app
ENV GRADIO_SERVER_NAME=0.0.0.0 GRADIO_ANALYTICS_ENABLED=False
EXPOSE 7860
CMD ["python", "-m", "app.app"]
