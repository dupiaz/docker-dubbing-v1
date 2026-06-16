# Sử dụng Python slim để image cực nhẹ (chưa tới 150MB)
FROM python:3.10-slim

# Cài đặt wget và thư viện giải nén
RUN apt-get update && apt-get install -y wget tar xz-utils && rm -rf /var/lib/apt/lists/*

# Cài đặt Piper TTS thông qua pip
RUN pip install --no-cache-dir piper-tts

# Tạo thư mục chứa model tĩnh
RUN mkdir -p /models

# Thư mục làm việc
WORKDIR /workspace

# Giữ container ở trạng thái chờ
CMD ["tail", "-f", "/dev/null"]