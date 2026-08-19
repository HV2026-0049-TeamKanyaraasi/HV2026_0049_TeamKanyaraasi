FROM python:3.11-slim
WORKDIR /app

# system deps for postgres client and simple network tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    netcat-openbsd \
  && rm -rf /var/lib/apt/lists/*

# copy requirements and install
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# copy backend app
COPY . ./

# add start script and wait helper
COPY start.sh /start.sh
COPY wait_for_services.py /wait_for_services.py
RUN sed -i 's/\r$//' /start.sh /wait_for_services.py && chmod +x /start.sh /wait_for_services.py

EXPOSE 8000
CMD ["/start.sh"]
