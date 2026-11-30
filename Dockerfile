FROM python:3.11-slim

WORKDIR /app

# System dependencies required for OpenCV & MediaPipe
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

COPY "Main App/requirements.txt" ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ENV PORT=8501

EXPOSE 8501

CMD ["sh", "-c", "streamlit run \"Main App/main.py\" --server.port=${PORT} --server.address=0.0.0.0 --server.headless=true --browser.gatherUsageStats=false"]
