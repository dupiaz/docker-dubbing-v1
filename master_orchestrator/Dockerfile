# Sử dụng bản Python gọn nhẹ nhất để tiết kiệm RAM
FROM python:3.11-slim

# Cài đặt FFmpeg lõi cho thư viện pydub
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Thiết lập thư mục làm việc trong container
WORKDIR /app

# Copy file thư viện và cài đặt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy toàn bộ mã nguồn vào container
COPY src/ ./src/

# LƯU Ý TRONG LÚC PHÁT TRIỂN: 
# Tạm thời giữ container chạy ngầm (không tự thoát) để chúng ta dễ dàng viết code ở Phần 3
CMD ["tail", "-f", "/dev/null"]