"""
ModelFactory — YAML 설정 기반 동적 모델 로드 (Factory + DI 패턴)

사용법:
    factory = ModelFactory('/ros_v4/config/models.yaml')
    slam = factory.create('unified_slam')       # DA3Adapter 인스턴스 반환
    detector = factory.create('object_detection')  # YOLOWorldAdapter 반환

모델 교체:
    config/models.yaml의 active_model 값만 바꾸면 됨.
"""
import importlib
import logging
from pathlib import Path
from typing import Any, Optional
import yaml

logger = logging.getLogger(__name__)


class ModelFactory:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self._config: dict = {}
        self._instances: dict = {}  # 싱글톤 캐시
        self._reload()

    def _reload(self) -> None:
        with open(self.config_path) as f:
            self._config = yaml.safe_load(f)
        logger.info(f"[ModelFactory] config loaded: {self.config_path}")

    def create(self, module_type: str, force_reload: bool = False) -> Any:
        """
        module_type: 'unified_slam' | 'object_detection' | 'segmentation' |
                     'place_recognition' | 'feature_matching' | 'grasp_planning'
        """
        if not force_reload and module_type in self._instances:
            return self._instances[module_type]

        cfg = self._config.get(module_type)
        if cfg is None:
            raise ValueError(f"[ModelFactory] 알 수 없는 모듈 타입: {module_type}")

        active = cfg.get("active_model")
        if active is None:
            raise ValueError(f"[ModelFactory] {module_type}에 active_model 없음")

        model_cfg = cfg.get("models", {}).get(active)
        if model_cfg is None:
            raise ValueError(f"[ModelFactory] 모델 '{active}' 설정 없음 in {module_type}")

        module_path = model_cfg["module"]
        class_name = model_cfg["class"]
        params = model_cfg.get("params", {})

        logger.info(f"[ModelFactory] {module_type} → {active} ({module_path}.{class_name})")

        try:
            module = importlib.import_module(module_path)
            cls = getattr(module, class_name)
        except (ImportError, AttributeError) as e:
            raise RuntimeError(
                f"[ModelFactory] {module_path}.{class_name} 로드 실패: {e}"
            ) from e

        instance = cls()
        instance.initialize(params)
        self._instances[module_type] = instance
        return instance

    def get_active_model(self, module_type: str) -> str:
        return self._config.get(module_type, {}).get("active_model", "unknown")

    def switch_model(self, module_type: str, new_model: str) -> Any:
        """런타임 모델 교체 (Admin Web의 Model Manager 지원)."""
        if module_type in self._instances:
            old = self._instances.pop(module_type)
            if hasattr(old, "cleanup"):
                old.cleanup()
        self._config[module_type]["active_model"] = new_model
        logger.info(f"[ModelFactory] {module_type} 교체 → {new_model}")
        return self.create(module_type)

    def cleanup_all(self) -> None:
        for key, instance in self._instances.items():
            if hasattr(instance, "cleanup"):
                try:
                    instance.cleanup()
                    logger.info(f"[ModelFactory] {key} cleanup 완료")
                except Exception as e:
                    logger.warning(f"[ModelFactory] {key} cleanup 실패: {e}")
        self._instances.clear()
