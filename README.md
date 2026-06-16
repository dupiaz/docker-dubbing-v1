# Docker Dubbing V1

## Mô tả tổng quan

Dự án này xây dựng một pipeline phối hợp nhiều container Docker để:
1. Chạy STT với WhisperX
2. Dịch thoại sang tiếng Việt bằng Ollama
3. Tổng hợp giọng nói tiếng Việt bằng Piper TTS
4. Căn chỉnh và trộn âm thanh nền để tạo file dubbing cuối cùng

Toàn bộ quy trình được điều phối bởi một service trung tâm `master-orchestrator`, còn các service worker giữ vai trò chuyên biệt theo từng bước xử lý.

---

## Kiến trúc kỹ thuật

### 1. Docker Compose

File cấu hình: `docker-compose.yml`

Các service chính:
- `master-orchestrator`
  - Container điều phối chạy mã Python trong `master_orchestrator/src`
  - Mount: `HOST_WORKSPACE_PATH:/workspace`
  - Truyền socket Docker Host để điều khiển các container worker từ bên trong

- `ollama-worker`
  - Image: `ollama/ollama:latest`
  - Chạy Ollama model để dịch văn bản
  - Mount model từ `HOST_MODELS_PATH\ollama_models` tới `/root/.ollama`
  - Yêu cầu GPU nếu có

- `whisper-worker`
  - Xây dựng từ `worker_images/whisperx/Dockerfile`
  - Chạy WhisperX để tạo transcript SRT từ audio gốc
  - Yêu cầu GPU nếu có

- `piper-worker`
  - Xây dựng từ `worker_images/piper_tts/Dockerfile`
  - Chạy Piper TTS để sinh audio từ văn bản
  - Mount model giọng nói qua `/models`

- `ffmpeg-worker`
  - Image: `linuxserver/ffmpeg:latest`
  - Dự phòng cho cảng FFmpeg nếu cần, tuy hiện tại chỉ dùng để xác nhận worker sẵn sàng

### 2. Master Orchestrator

Thư mục: `master_orchestrator/src`

Các file chính:
- `main.py`
  - Điều khiển luồng pipeline:
    1. Kiểm tra và chạy WhisperX để tạo `audio_goc.srt`
    2. Dịch từng phân đoạn SRT bằng API Ollama
    3. Tạo danh sách job `tts_jobs.json`
    4. Gọi Piper batch để sinh audio cho từng phân đoạn
    5. Hậu kỳ bằng `align_and_mix_dubbing`

- `docker_manager.py`
  - Quản lý trạng thái container worker
  - Chức năng `start_worker` và `stop_worker`
  - Kết nối Docker client từ container chính lên Docker Host

- `media_utils.py`
  - Xử lý hậu kỳ audio
  - Căn chỉnh các phân đoạn bằng SRT
  - Overlay audio thuyết minh lên nhạc nền
  - Thực hiện ducking và trộn audio

### 3. Worker Piper Batch

File: `shared_workspace/piper_batch.py`

Chức năng:
- Đọc `tts_jobs.json` chứa các phân đoạn cần tổng hợp
- Sinh từng file WAV bằng CLI `piper` với model `/models/vi_VN-vivos-x_low.onnx`
- Xuất file `seg_{index}.wav` vào thư mục `02_temp`

### 4. File cấu hình môi trường

File: `.env`

Các biến chính:
- `HOST_WORKSPACE_PATH`
- `HOST_MODELS_PATH`
- `PROJECT_NAME`

Mục tiêu: điều khiển volume mount giữa Host và container, đồng thời định danh dự án pipeline.

---

## Luồng xử lý chi tiết

1. **WhisperX STT**
   - Nếu `shared_workspace/projects/<project>/02_temp/audio_goc.srt` đã tồn tại thì bước này được bỏ qua.
   - Nếu chưa tồn tại, master sẽ bật `whisper_worker`, gọi lệnh WhisperX để tạo transcript SRT.

2. **Dịch thuật**
   - Đọc SRT bằng `pysrt`
   - Gọi API nội bộ của `ollama_worker` tại `http://ollama_worker:11434/api/generate`
   - Dịch từng câu sang tiếng Việt
   - Lưu metadata job vào `tts_jobs.json`

3. **Piper TTS**
   - Bật `piper_worker`
   - Thực thi `python3 /workspace/piper_batch.py <jobs_json_path>` bên trong container
   - Piper đọc text tiếng Việt từ STDIN và xuất WAV theo từng đoạn

4. **Hậu kỳ audio**
   - `align_and_mix_dubbing` đọc SRT và các file `seg_{i}.wav`
   - Xuất file tổng hợp với nhạc nền gốc sau khi dùng ducking
   - File đầu ra: `03_output/final_audio.wav`

---

## Cấu trúc thư mục chính

- `docker-compose.yml` - Triển khai toàn bộ service
- `master_orchestrator/` - Mã nguồn điều phối chính
- `shared_workspace/` - Không gian chung chứa dự án và batch TTS
- `shared_models/` - Chứa model Ollama, Piper, Whisper và các tài nguyên nặng
- `worker_images/` - Dockerfile của các worker tùy chỉnh

---

## Lưu ý kỹ thuật

- `master-orchestrator` cần quyền truy cập `docker.sock` để điều khiển worker container.
- `ollama-worker` sử dụng image Ollama chuẩn và mount thư mục model để tái sử dụng.
- `whisper-worker` và `piper-worker` được thiết kế để chạy như worker on-demand và bị tắt sau khi xong.
- Dữ liệu tạm (`02_temp`, `03_output`, model nặng) được loại trừ khỏi git bằng `.gitignore`.

---

## Khởi chạy

1. Thiết lập `.env`:
   - `HOST_WORKSPACE_PATH`
   - `HOST_MODELS_PATH`
   - `PROJECT_NAME`
2. Chạy `docker compose up -d`
3. Vào container `master_orchestrator` và gọi script điều phối nếu cần

---

## Mở rộng dự án

- Thêm bước tiền xử lý audio input trước WhisperX
- Thay thuật toán dịch hoặc model Ollama khác
- Tách thêm service xử lý video và đồng bộ phụ đề với khung hình
- Thêm healthcheck và retry logic cho worker containers
