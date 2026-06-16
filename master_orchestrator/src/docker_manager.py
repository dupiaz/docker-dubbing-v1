import docker
import time
import logging

# Cấu hình log để dễ dàng theo dõi
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DockerManager:
    def __init__(self):
        try:
            # Kết nối với Docker Daemon của máy Host thông qua docker.sock
            self.client = docker.from_env()
            logger.info("Đã kết nối thành công tới Docker Host!")
        except Exception as e:
            logger.error(f"Không thể kết nối tới Docker Host. Vui lòng kiểm tra lại volume mount. Lỗi: {e}")
            raise e

    def start_worker(self, container_name: str) -> bool:
        """Bật một container (Worker) lên để làm việc."""
        try:
            container = self.client.containers.get(container_name)
            if container.status == 'running':
                logger.info(f"Worker '{container_name}' đang chạy sẵn.")
                return True
            
            logger.info(f"Đang khởi động Worker '{container_name}'...")
            container.start()
            
            # Đợi một chút để dịch vụ bên trong container (API) khởi động hoàn tất
            time.sleep(3) 
            logger.info(f"Worker '{container_name}' đã sẵn sàng nhận lệnh.")
            return True
        except docker.errors.NotFound:
            logger.error(f"Không tìm thấy Worker '{container_name}'.")
            return False
        except Exception as e:
            logger.error(f"Lỗi khi bật '{container_name}': {e}")
            return False

    def stop_worker(self, container_name: str) -> bool:
        """Tắt container ngay lập tức để giải phóng 100% VRAM."""
        try:
            container = self.client.containers.get(container_name)
            if container.status != 'running':
                logger.info(f"Worker '{container_name}' đã ở trạng thái tắt.")
                return True
            
            logger.info(f"Đang tiến hành tiêu diệt Worker '{container_name}' để giải phóng VRAM...")
            # Dùng .stop() thay vì .kill() để container có thời gian dọn dẹp nhẹ nhàng
            container.stop(timeout=5)
            logger.info(f"Worker '{container_name}' đã bị tắt hoàn toàn.")
            return True
        except Exception as e:
            logger.error(f"Lỗi khi tắt '{container_name}': {e}")
            return False