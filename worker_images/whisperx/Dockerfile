# Sử dụng base image Ubuntu tích hợp sẵn CUDA 11.8 từ NVIDIA
FROM nvidia/cuda:11.8.0-cudnn8-runtime-ubuntu22.04

# Bỏ qua các cảnh báo tương tác của Ubuntu khi cài đặt
ENV DEBIAN_FRONTEND=noninteractive

# Cài đặt Python 3, pip, git và FFmpeg (bắt buộc để xử lý audio)
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    git \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Tạo alias để dùng lệnh 'python' thay vì 'python3'
RUN ln -s /usr/bin/python3 /usr/bin/python

# Nâng cấp pip, setuptools và cài đặt wheel trước để tránh các lỗi phân tích pyproject.toml hiện đại
RUN pip3 install --no-cache-dir --upgrade pip setuptools wheel

# Cài đặt PyTorch phiên bản hỗ trợ CUDA 11.8
RUN pip3 install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# Cài đặt WhisperX trực tiếp từ Github của tác giả
RUN pip3 install --no-cache-dir git+https://github.com/m-bain/whisperx.git

# Thư mục làm việc mặc định (sẽ được map với shared_workspace)
WORKDIR /workspace

# Giữ container ở trạng thái chờ lệnh từ Master
CMD ["tail", "-f", "/dev/null"]