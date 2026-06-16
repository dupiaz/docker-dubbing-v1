import subprocess
import logging
import os
import pysrt
from pydub import AudioSegment
from pydub.effects import speedup

logger = logging.getLogger(__name__)

def ducking_and_mix(bg_audio_path: str, voice_audio_path: str, output_path: str) -> bool:
    """
    Hạ âm lượng nhạc nền gốc (ducking) xuống 15% và trộn với giọng thuyết minh TTS.
    Sử dụng FFmpeg trực tiếp từ bên trong Master Container.
    """
    logger.info("Đang tiến hành trộn âm thanh (Audio Ducking)...")
    
    if not os.path.exists(bg_audio_path) or not os.path.exists(voice_audio_path):
        logger.error("Không tìm thấy file âm thanh đầu vào để trộn.")
        return False
 
    cmd = [
        'ffmpeg', '-y',
        '-i', bg_audio_path,
        '-i', voice_audio_path,
        '-filter_complex', '[0:a]volume=0.15[bg];[bg][1:a]amix=inputs=2:duration=longest[out]',
        '-map', '[out]',
        output_path
    ]
    
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info(f"Đã xuất file trộn âm thành công: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Lỗi FFmpeg khi trộn âm: {e}")
        return False

def align_and_mix_dubbing(srt_path: str, temp_dir: str, bg_audio_path: str, output_path: str) -> bool:
    """
    Đọc phụ đề gốc, tải các file audio thuyết minh tương ứng từ temp_dir,
    căn chỉnh thời gian (alignment), co dãn tốc độ nếu cần, trộn nhạc nền (ducking)
    và xuất ra file âm thanh hoàn chỉnh cuối cùng.
    """
    logger.info("Bắt đầu quy trình căn chỉnh và trộn âm thanh lồng tiếng...")
    
    if not os.path.exists(srt_path):
        logger.error(f"Không tìm thấy file phụ đề: {srt_path}")
        return False
    if not os.path.exists(bg_audio_path):
        logger.error(f"Không tìm thấy file nhạc nền gốc: {bg_audio_path}")
        return False

    try:
        # Load nhạc nền gốc để biết tổng thời lượng
        logger.info(f"Đang tải file nhạc nền: {bg_audio_path}")
        bg_audio = AudioSegment.from_wav(bg_audio_path)
        total_duration_ms = len(bg_audio)
        logger.info(f"Thời lượng nhạc nền gốc: {total_duration_ms / 1000.0} giây")

        # Tạo track thuyết minh rỗng (im lặng) bằng độ dài nhạc nền gốc
        dubbed_voice = AudioSegment.silent(duration=total_duration_ms, frame_rate=bg_audio.frame_rate)

        # Đọc phụ đề
        subs = pysrt.open(srt_path)
        logger.info(f"Đã tải {len(subs)} phân đoạn phụ đề.")

        for i, sub in enumerate(subs):
            start_ms = sub.start.ordinal
            end_ms = sub.end.ordinal
            target_duration_ms = end_ms - start_ms

            seg_path = os.path.join(temp_dir, f"seg_{i}.wav")
            if not os.path.exists(seg_path):
                logger.warning(f"Không tìm thấy file audio cho phân đoạn {i}: {seg_path}. Bỏ qua phân đoạn này.")
                continue

            # Load audio thuyết minh cho phân đoạn này
            seg_audio = AudioSegment.from_wav(seg_path)
            # Khớp frame rate với nhạc nền để tránh lỗi overlay
            if seg_audio.frame_rate != bg_audio.frame_rate:
                seg_audio = seg_audio.set_frame_rate(bg_audio.frame_rate)
            
            seg_duration_ms = len(seg_audio)

            # Chỉ tăng tốc nếu thời lượng vượt quá thời lượng cho phép ít nhất 100ms
            if seg_duration_ms > target_duration_ms + 100:
                speed_factor = seg_duration_ms / target_duration_ms
                if speed_factor > 2.0:
                    speed_factor = 2.0
                if speed_factor > 1.05:
                    logger.info(f"Phân đoạn {i} dài hơn thời gian cho phép ({seg_duration_ms/1000.0}s > {target_duration_ms/1000.0}s). Tăng tốc {speed_factor:.2f}x...")
                    try:
                        seg_audio = speedup(seg_audio, speed_factor)
                    except Exception as ex:
                        logger.error(f"Lỗi khi speedup phân đoạn {i}: {ex}. Sử dụng âm thanh gốc.")

            # Đảm bảo phân đoạn âm thanh không vượt quá target_duration_ms
            if len(seg_audio) > target_duration_ms:
                seg_audio = seg_audio[:target_duration_ms]

            # Đè đoạn thuyết minh vào track thuyết minh tổng hợp tại vị trí start_ms
            dubbed_voice = dubbed_voice.overlay(seg_audio, position=start_ms)

        # Hạ âm lượng nhạc nền gốc (ducking) xuống 15% (giảm khoảng 16.5 dB)
        logger.info("Đang trộn âm thanh (Audio Ducking)...")
        ducked_bg = bg_audio - 16.5 

        # Trộn luồng thuyết minh với nhạc nền đã hạ âm lượng
        final_mix = ducked_bg.overlay(dubbed_voice)

        # Đảm bảo thư mục xuất tồn tại
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        # Xuất file kết quả
        logger.info(f"Đang xuất file kết quả lồng tiếng: {output_path}")
        final_mix.export(output_path, format="wav")
        logger.info("Hoàn tất quy trình trộn âm thanh lồng tiếng thành công!")
        return True

    except Exception as e:
        logger.error(f"Lỗi xảy ra trong quá trình căn chỉnh và trộn âm thanh: {e}")
        return False