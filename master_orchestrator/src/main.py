import os
import time
import logging
import requests
import warnings
import json
import pysrt

# Tắt các cảnh báo thư viện (urllib3) không cần thiết để màn hình log sạch sẽ
warnings.filterwarnings("ignore")

from docker_manager import DockerManager
from media_utils import align_and_mix_dubbing

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

WORKSPACE_DIR = "/workspace"

import re

def translate_segment(text: str) -> str:
    """Gọi API Ollama để dịch một câu thoại tiếng Anh sang tiếng Việt ngắn gọn, tự nhiên."""
    api_url = "http://ollama_worker:11434/api/generate"
    prompt = f"""<|im_start|>system
You are a professional translator. Translate the English input to natural Vietnamese. Output only the translation, do not include any notes or explanations.<|im_end|>
<|im_start|>user
{text}<|im_end|>
<|im_start|>assistant
"""
    payload = {
        "model": "qwen:1.8b",
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 40  # Giới hạn số token đầu ra để tránh lặp vô hạn
        }
    }
    try:
        response = requests.post(api_url, json=payload, timeout=60)
        if response.status_code == 200:
            translation = response.json().get('response', '').strip()
            
            # Trích xuất dòng đầu tiên nếu model tự ý xuống dòng viết tiếp luận văn
            if "\n" in translation:
                translation = translation.split("\n")[0].strip()
                
            # Loại bỏ các dấu nháy thừa ở đầu/cuối
            if translation.startswith('"') and translation.endswith('"'):
                translation = translation[1:-1]
            if translation.startswith("'") and translation.endswith("'"):
                translation = translation[1:-1]
                
            # Loại bỏ ký hiệu danh sách tự sinh ở đầu câu (ví dụ: "- ", "* ", "1. ")
            translation = re.sub(r'^(\-\s+|\*\s+|\d+\.\s+)', '', translation)
            
            # Loại bỏ dấu hai chấm ở cuối câu (thường do model chuẩn bị liệt kê danh sách)
            if translation.endswith(':'):
                translation = translation[:-1].strip()
                
            return translation.strip()
        else:
            logger.warning(f"Ollama API lỗi: {response.status_code}")
    except Exception as e:
        logger.error(f"Lỗi kết nối Ollama: {e}")
    return text  # Trả về câu gốc tiếng Anh nếu dịch lỗi

def run_pipeline(project_name: str):
    logger.info(f"=== BẮT ĐẦU XỬ LÝ DỰ ÁN: {project_name} ===")
    project_dir = os.path.join(WORKSPACE_DIR, "projects", project_name)
    
    docker_mgr = DockerManager()

    # ==========================================
    # BƯỚC 1: STT (WHISPER-X WORKER)
    # ==========================================
    logger.info("--- BƯỚC 1: NHẬN DIỆN GIỌNG NÓI (STT) ---")
    srt_path = os.path.join(project_dir, "02_temp", "audio_goc.srt")
    
    # Kiểm tra xem file srt đã có sẵn chưa, nếu chưa có mới chạy WhisperX
    if os.path.exists(srt_path):
        logger.info("Đã tìm thấy file phụ đề audio_goc.srt có sẵn. Bỏ qua bước chạy WhisperX.")
    else:
        if docker_mgr.start_worker("whisper_worker"):
            logger.info("Đang ra lệnh cho WhisperX tách phụ đề (Ép chạy Float16 để tối ưu VRAM)...")
            worker = docker_mgr.client.containers.get("whisper_worker")
            
            audio_path_in_container = f"/workspace/projects/{project_name}/02_temp/audio_goc.wav"
            output_dir_in_container = f"/workspace/projects/{project_name}/02_temp"
            
            cmd = f"/usr/local/bin/whisperx {audio_path_in_container} --model medium --compute_type float16 --language en --output_dir {output_dir_in_container} --output_format srt"
            
            try:
                exit_code, output = worker.exec_run(cmd)
                if exit_code == 0:
                    logger.info("Đã tạo thành công file transcript.srt")
                    # Đổi tên file phụ đề do whisperx tạo (mặc định lấy tên file audio)
                    generated_srt = os.path.join(project_dir, "02_temp", "audio_goc.srt")
                    if not os.path.exists(generated_srt):
                        # WhisperX xuất ra tên file giống audio đầu vào, ví dụ: audio_goc.srt
                        logger.info("Xác nhận file phụ đề đã sẵn sàng.")
                else:
                    error_msg = output.decode('utf-8')
                    logger.error(f"WhisperX chạy thất bại (Mã lỗi {exit_code}). Chi tiết log:\n{error_msg}")
                    return
            except Exception as e:
                logger.error(f"Lỗi khi chạy WhisperX: {e}")
                return
                
            docker_mgr.stop_worker("whisper_worker")
        else:
            logger.error("Dừng luồng do lỗi khởi động Whisper.")
            return

    # ==========================================
    # BƯỚC 2: DỊCH THUẬT (OLLAMA WORKER)
    # ==========================================
    logger.info("--- BƯỚC 2: DỊCH THUẬT PHỤ ĐỀ ---")
    if not os.path.exists(srt_path):
        logger.error(f"Không tìm thấy file phụ đề {srt_path} để tiến hành dịch.")
        return

    logger.info("Đang đọc file phụ đề...")
    subs = pysrt.open(srt_path)
    logger.info(f"Tổng số phân đoạn cần dịch: {len(subs)}")

    jobs = []
    if docker_mgr.start_worker("ollama_worker"):
        logger.info("Đang dịch từng câu thoại bằng Ollama (Qwen:1.8b)...")
        for i, sub in enumerate(subs):
            text_en = sub.text.replace("\n", " ").strip()
            text_vi = translate_segment(text_en)
            logger.info(f"[{i+1}/{len(subs)}] EN: {text_en} -> VI: {text_vi}")
            
            jobs.append({
                "index": i,
                "text_en": text_en,
                "text_vi": text_vi,
                "output_file": f"/workspace/projects/{project_name}/02_temp/seg_{i}.wav"
            })
            
        # Lưu file jobs để Piper xử lý hàng loạt
        jobs_path = os.path.join(project_dir, "02_temp", "tts_jobs.json")
        with open(jobs_path, "w", encoding="utf-8") as f:
            json.dump(jobs, f, ensure_ascii=False, indent=2)
        logger.info(f"Đã lưu danh sách dịch thuật vào {jobs_path}")
        
        docker_mgr.stop_worker("ollama_worker")
    else:
        logger.error("Dừng luồng do lỗi khởi động Ollama.")
        return

    # ==========================================
    # BƯỚC 3: TỔNG HỢP GIỌNG NÓI HÀNG LOẠT (PIPER TTS WORKER)
    # ==========================================
    logger.info("--- BƯỚC 3: THUYẾT MINH HÀNG LOẠT (TTS) ---")
    if docker_mgr.start_worker("piper_worker"):
        logger.info("Đang gọi Piper tổng hợp giọng nói hàng loạt...")
        worker = docker_mgr.client.containers.get("piper_worker")
        
        # Đường dẫn tts_jobs.json bên trong container
        jobs_path_in_container = f"/workspace/projects/{project_name}/02_temp/tts_jobs.json"
        cmd = f"python3 /workspace/piper_batch.py {jobs_path_in_container}"
        
        try:
            exit_code, output = worker.exec_run(cmd)
            if exit_code == 0:
                logger.info("Hoàn tất tổng hợp thuyết minh tiếng Việt!")
            else:
                error_msg = output.decode('utf-8')
                logger.error(f"Piper chạy thất bại (Mã lỗi {exit_code}). Chi tiết log:\n{error_msg}")
                return
        except Exception as e:
            logger.error(f"Lỗi khi chạy Piper: {e}")
            return
            
        docker_mgr.stop_worker("piper_worker") 
    else:
        logger.error("Dừng luồng do lỗi khởi động Piper TTS.")
        return

    # ==========================================
    # BƯỚC 4: HẬU KỲ VÀ TRỘN ÂM THANH
    # ==========================================
    logger.info("--- BƯỚC 4: CĂN CHỈNH VÀ TRỘN ÂM HẬU KỲ ---")
    
    bg_audio = os.path.join(project_dir, "02_temp", "audio_goc.wav")
    output_audio = os.path.join(project_dir, "03_output", "final_audio.wav")
    
    success = align_and_mix_dubbing(srt_path, os.path.join(project_dir, "02_temp"), bg_audio, output_audio)
    
    if success:
        logger.info("Hậu kỳ hoàn tất thành công xuất sắc! File kết quả tại: 03_output/final_audio.wav")
    else:
        logger.error("Hậu kỳ lồng tiếng thất bại.")
        
    logger.info("=== KẾT THÚC PIPELINE THUYẾT MINH HOÀN HẢO ===")


if __name__ == "__main__":
    run_pipeline("video_test")
    
    logger.info("Master Orchestrator đang ngủ và đợi job tiếp theo...")
    while True:
        time.sleep(60)