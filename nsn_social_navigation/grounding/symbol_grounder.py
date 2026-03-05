"""符号接地模块：AgentState -> SymbolicPredicate，支持可学习参数。"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Tuple, Mapping, Sequence, Any

import numpy as np

try:  # 可选 PyTorch 支持
    import torch
    import torch.nn as nn
except ImportError:  # pragma: no cover
    torch = None  # type: ignore
    nn = None  # type: ignore
try:
    from src.data_models import AgentState, SymbolicPredicate  # type: ignore[import]
except ImportError:  # pragma: no cover
    from nsn_social_navigation.data_models import AgentState, SymbolicPredicate  # type: ignore[import]


class _PredicateNet(nn.Module):  # pragma: no cover - 仅在启用 learnable 时使用
    def __init__(self, feature_dim: int = 3, hidden: int = 16) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(feature_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 2),  # CloseTo, MovingFast
        )

    def forward(self, feats: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.net(feats))


class _RichPredicateNet(nn.Module):  # pragma: no cover - 仅在 RichSymbolGrounder 中使用
    """多模态谓词网络：同时输出 CloseTo / MovingFast / HighRisk."""

    def __init__(self, feature_dim: int, hidden: int = 64) -> None:
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(feature_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
        )
        self.close_head = nn.Linear(hidden, 1)
        self.fast_head = nn.Linear(hidden, 1)
        self.risk_head = nn.Linear(hidden, 1)

    def forward(self, feats: torch.Tensor) -> torch.Tensor:
        shared = self.backbone(feats)
        close = torch.sigmoid(self.close_head(shared))
        fast = torch.sigmoid(self.fast_head(shared))
        risk = torch.sigmoid(self.risk_head(shared))
        return torch.cat([close, fast, risk], dim=-1)


class SymbolGrounder:
    """从 AgentState 生成符号谓词，可选 learnable 模式。"""

    def __init__(
        self,
        distance_threshold: float = 4.0,
        speed_threshold: float = 0.8,
        *,
        learnable: bool = False,
    ) -> None:
        self.distance_threshold = distance_threshold
        self.speed_threshold = speed_threshold
        self.learnable = learnable and torch is not None
        self._model: Optional[_PredicateNet] = _PredicateNet() if self.learnable else None
        self._optimizer = torch.optim.Adam(self._model.parameters(), lr=1e-3) if self._model else None

    @staticmethod
    def _l2(pos_a: tuple[float, float], pos_b: tuple[float, float]) -> float:
        return math.dist(pos_a, pos_b)

    def build_feature_vector(self, robot: AgentState, human: AgentState) -> np.ndarray:
        """公开特征提取函数，便于数据记录与训练。"""

        distance = self._l2(robot.position, human.position)
        speed = math.hypot(human.velocity[0], human.velocity[1])
        rel_angle = math.atan2(human.position[1] - robot.position[1], human.position[0] - robot.position[0])
        return np.array([distance, speed, rel_angle], dtype=np.float32)

    def _predict_learnable(self, feature: np.ndarray) -> Tuple[float, float]:
        if not self._model:
            return 0.0, 0.0
        with torch.no_grad():
            feats = torch.from_numpy(feature).float()
            probs = self._model(feats)
        close_prob, fast_prob = probs.tolist()
        return float(close_prob), float(fast_prob)

    def ground(self, robot: AgentState, humans: Dict[str, AgentState]) -> List[SymbolicPredicate]:
        predicates: List[SymbolicPredicate] = []
        for human in humans.values():
            feature = self.build_feature_vector(robot, human)
            if self.learnable:
                close_prob, fast_prob = self._predict_learnable(feature)
                if close_prob > 0.2:
                    predicates.append(
                        SymbolicPredicate("CloseTo", (robot.agent_id, human.agent_id), confidence=close_prob)
                    )
                if fast_prob > 0.2:
                    predicates.append(
                        SymbolicPredicate("MovingFast", (human.agent_id,), confidence=fast_prob)
                    )
                continue

            distance = feature[0]
            if distance < self.distance_threshold:
                predicates.append(
                    SymbolicPredicate(
                        "CloseTo",
                        (robot.agent_id, human.agent_id),
                        confidence=max(0.0, 1 - distance / self.distance_threshold),
                    )
                )
            speed = feature[1]
            if speed > self.speed_threshold:
                predicates.append(
                    SymbolicPredicate("MovingFast", (human.agent_id,), confidence=min(1.0, speed / 2.0))
                )
        return predicates

    # ------------------------------------------------------------------ 学习接口
    def train_step(
        self,
        features: Iterable[np.ndarray],
        labels: Iterable[Tuple[int, int]],
    ) -> None:
        """用 (feature, label_close, label_fast) 数据微调。"""

        if not self._model or not self._optimizer:
            raise RuntimeError("未启用 learnable 模式")
        feats = torch.tensor(np.stack(list(features)), dtype=torch.float32)
        lbls = torch.tensor(list(labels), dtype=torch.float32)
        preds = self._model(feats)
        loss = torch.nn.functional.binary_cross_entropy(preds, lbls)
        self._optimizer.zero_grad()
        loss.backward()
        self._optimizer.step()

    def save(self, path: str) -> None:
        if not self._model:
            raise RuntimeError("未启用 learnable 模式")
        torch.save(self._model.state_dict(), path)

    def load(self, path: str) -> None:
        if not self._model:
            raise RuntimeError("未启用 learnable 模式")
        state = torch.load(path, map_location="cpu")
        self._model.load_state_dict(state)


class RichSymbolGrounder(SymbolGrounder):
    """扩展符号接地器：支持视觉 / LiDAR / 场景上下文等多模态特征。"""

    _VISUAL_DIM = 8  # mean/std RGB + texture + area ratio
    _LIDAR_DIM = 4   # min/max/mean/free_ratio
    _LIDAR_SUMMARY_DIM = 4  # min_distance, mean_distance, close_density, max_speed
    _CONTEXT_DIM = 5 # scene type + crowd/lighting

    def __init__(
        self,
        distance_threshold: float = 1.5,
        speed_threshold: float = 0.8,
        *,
        learnable: bool = True,
        use_visual: bool = True,
        use_lidar: bool = True,
        use_lidar_summary: bool = True,  # 是否使用 LiDAR 摘要特征（兼容旧模型）
        use_scene_context: bool = True,
    ) -> None:
        super().__init__(distance_threshold, speed_threshold, learnable=False)
        self.use_visual = use_visual
        self.use_lidar = use_lidar
        self.use_lidar_summary = use_lidar_summary  # 新增标志
        self.use_scene_context = use_scene_context
        self.learnable = learnable and torch is not None

        base_dim = 3
        if self.use_visual:
            base_dim += self._VISUAL_DIM
        if self.use_lidar:
            base_dim += self._LIDAR_DIM
            if self.use_lidar_summary:
                base_dim += self._LIDAR_SUMMARY_DIM
        if self.use_scene_context:
            base_dim += self._CONTEXT_DIM
        
        # 如果 learnable=True，需要创建模型（父类没有创建因为 learnable=False）
        if self.learnable:
            self._model = _RichPredicateNet(base_dim)
            self._optimizer = torch.optim.Adam(self._model.parameters(), lr=1e-3) if torch is not None else None
        else:
            self._model = None
            self._optimizer = None

    # ------------------------------------------------------------------ 多模态特征
    def build_rich_feature_vector(
        self,
        robot: AgentState,
        human: AgentState,
        *,
        rgb_image: Optional[np.ndarray] = None,
        human_bbox: Optional[Tuple[int, int, int, int]] = None,
        lidar_scan: Optional[Sequence[float]] = None,
        lidar_summary: Optional[Mapping[str, Any]] = None,
        scene_context: Optional[Mapping[str, Any]] = None,
    ) -> np.ndarray:
        """构建多模态特征：几何 + 视觉 + LiDAR + 场景上下文."""

        features: List[float] = list(super().build_feature_vector(robot, human))

        if self.use_visual:
            features.extend(
                self._extract_visual_features(rgb_image, human_bbox)
                if rgb_image is not None
                else [0.0] * self._VISUAL_DIM
            )

        if self.use_lidar:
            features.extend(
                self._extract_lidar_features(lidar_scan)
                if lidar_scan is not None
                else [0.0] * self._LIDAR_DIM
            )
            # 只有在启用时才添加 LiDAR 摘要特征
            if self.use_lidar_summary:
                summary_features = (
                    self._extract_lidar_summary_features(lidar_summary)
                    if lidar_summary is not None
                    else [0.0] * self._LIDAR_SUMMARY_DIM
                )
                features.extend(summary_features)

        if self.use_scene_context:
            features.extend(self._encode_scene_context(scene_context))

        return np.asarray(features, dtype=np.float32)

    @staticmethod
    def _extract_visual_features(
        image: np.ndarray,
        bbox: Optional[Tuple[int, int, int, int]],
    ) -> List[float]:
        """使用简单统计特征 (mean/std) 表示 RGB 视觉上下文."""

        region = image
        if bbox is not None:
            x1, y1, x2, y2 = bbox
            x1, y1 = max(x1, 0), max(y1, 0)
            x2 = min(x2, image.shape[1])
            y2 = min(y2, image.shape[0])
            if x2 > x1 and y2 > y1:
                region = image[y1:y2, x1:x2]

        region = region.astype(np.float32) / 255.0
        mean_rgb = region.mean(axis=(0, 1))
        std_rgb = region.std(axis=(0, 1))
        gray = region.mean(axis=2)
        gy, gx = np.gradient(gray)
        texture = float((np.abs(gx) + np.abs(gy)).mean())
        total_area = float(image.shape[0] * image.shape[1]) or 1.0
        area_ratio = float(region.shape[0] * region.shape[1]) / total_area
        return [
            float(mean_rgb[0]),
            float(mean_rgb[1]),
            float(mean_rgb[2]),
            float(std_rgb[0]),
            float(std_rgb[1]),
            float(std_rgb[2]),
            texture,
            area_ratio,
        ]

    @staticmethod
    def _extract_lidar_features(scan: Sequence[float]) -> List[float]:
        arr = np.asarray(scan, dtype=np.float32)
        valid = arr[np.isfinite(arr)]
        if valid.size == 0:
            return [0.0] * RichSymbolGrounder._LIDAR_DIM
        min_r = float(valid.min())
        max_r = float(valid.max())
        mean_r = float(valid.mean())
        free_ratio = float(np.mean(valid > 2.0))
        return [min_r, max_r, mean_r, free_ratio]

    @staticmethod
    def _extract_lidar_summary_features(summary: Mapping[str, Any]) -> List[float]:
        """提取 LiDAR 高层摘要：最小/平均距离、近距离密度和最大速度。"""
        return [
            float(summary.get("min_distance", 10.0)),
            float(summary.get("mean_distance", 10.0)),
            float(summary.get("close_density", 0.0)),
            float(summary.get("max_speed", 0.0)),
        ]

    def _encode_scene_context(self, context: Optional[Mapping[str, Any]]) -> List[float]:
        if not context:
            return [0.0] * self._CONTEXT_DIM
        # 支持 "type" 或 "scene_type" 键
        scene_type = context.get("type") or context.get("scene_type", "unknown")
        crowd = float(context.get("crowd_level", 0.5))
        
        # 处理 lighting：支持字符串或数值
        lighting_val = context.get("lighting", 0.5)
        if isinstance(lighting_val, str):
            lighting_map = {"normal": 0.5, "bright": 0.8, "dark": 0.2, "dim": 0.3}
            lighting = float(lighting_map.get(lighting_val.lower(), 0.5))
        else:
            lighting = float(lighting_val)
        
        emergency = 1.0 if context.get("emergency", False) else 0.0
        type_vec = {
            "hospital": [1.0, 0.0],
            "mall": [0.0, 1.0],
        }.get(scene_type, [0.0, 0.0])
        return type_vec + [crowd, lighting, emergency]

    # ------------------------------------------------------------------ 多模态推理
    def _predict_rich(self, feature: np.ndarray, fallback_context: Optional[Mapping[str, Any]] = None) -> Tuple[float, float, float]:
        if not self.learnable or not self._model:
            # 退化为启发式：优先使用 LiDAR 最近距离
            distance, speed, *_ = feature
            
            # 优先使用 LiDAR 摘要中的最近距离（如果可用）
            lidar_min_dist = None
            if fallback_context:
                lidar_min_dist = fallback_context.get("lidar_min_distance")
                if lidar_min_dist is None and "lidar_proximity_summary" in fallback_context:
                    lidar_min_dist = fallback_context["lidar_proximity_summary"].get("min_distance")
            
            # 使用 LiDAR 最近距离或特征中的距离（优先 LiDAR）
            effective_distance = lidar_min_dist if lidar_min_dist is not None else distance
            
            # CloseTo 判断：基于最近距离
            close = float(effective_distance < self.distance_threshold)
            # 如果距离很近（< 2.0m），增加 close 概率
            if effective_distance < 2.0:
                close = max(close, 1.0 - (effective_distance / 2.0))
            
            # MovingFast 判断
            fast = float(speed > self.speed_threshold)
            
            # Risk 计算：主要基于最近距离（权重 60%）
            # 距离越近，风险越高
            if effective_distance < 1.0:
                risk = 1.0  # 1m 内，高风险
            elif effective_distance < 2.0:
                risk = 0.8 - 0.3 * (effective_distance - 1.0)  # 1-2m，风险递减
            elif effective_distance < 3.0:
                risk = 0.5 - 0.3 * (effective_distance - 2.0)  # 2-3m，风险递减
            else:
                risk = max(0.0, 0.2 - 0.05 * (effective_distance - 3.0))  # 3m 外，低风险
            
            # 速度因素（权重 20%）
            if fast:
                risk = min(1.0, risk + 0.2)
            
            # 人群密度因素（权重 20%）
            crowd_lvl = float(fallback_context.get("crowd_level", 0.5)) if fallback_context else 0.5
            risk = min(1.0, risk + 0.2 * crowd_lvl)
            
            return close, fast, risk

        with torch.no_grad():
            feats = torch.from_numpy(feature).float().unsqueeze(0)
            probs = self._model(feats).squeeze(0).tolist()
        close_prob, fast_prob, risk_prob = probs
        return float(close_prob), float(fast_prob), float(risk_prob)

    def build_feature_vector(self, robot: AgentState, human: AgentState) -> np.ndarray:  # type: ignore[override]
        """兼容旧接口，默认仅使用几何特征。"""
        return super().build_feature_vector(robot, human)

    def ground_with_context(
        self,
        robot: AgentState,
        humans: Dict[str, AgentState],
        *,
        rgb_image: Optional[np.ndarray] = None,
        human_bboxes: Optional[Mapping[str, Tuple[int, int, int, int]]] = None,
        lidar_scan: Optional[Sequence[float]] = None,
        lidar_summary: Optional[Mapping[str, Any]] = None,
        scene_context: Optional[Mapping[str, Any]] = None,
    ) -> List[SymbolicPredicate]:
        """使用多模态特征生成谓词。"""

        results: List[SymbolicPredicate] = []
        for human_id, human in humans.items():
            bbox = human_bboxes[human_id] if human_bboxes and human_id in human_bboxes else None
            feature = self.build_rich_feature_vector(
                robot,
                human,
                rgb_image=rgb_image,
                human_bbox=bbox,
                lidar_scan=lidar_scan,
                lidar_summary=lidar_summary,
                scene_context=scene_context,
            )
            close_prob, fast_prob, risk_prob = self._predict_rich(feature, scene_context)
            if close_prob > 0.2:
                results.append(
                    SymbolicPredicate("CloseTo", (robot.agent_id, human_id), confidence=close_prob)
                )
            if fast_prob > 0.2:
                results.append(SymbolicPredicate("MovingFast", (human_id,), confidence=fast_prob))
            if risk_prob > 0.3:
                results.append(
                    SymbolicPredicate("HighRisk", (robot.agent_id, human_id), confidence=risk_prob)
                )
        return results
    
    # ------------------------------------------------------------------ 模型加载（自动适配旧模型）
    def load(self, path: str) -> None:
        """加载模型，自动检测维度并适配旧模型（20维 -> 24维）。"""
        if not self.learnable:
            raise RuntimeError("未启用 learnable 模式")
        
        # 先加载状态字典，检测输入维度
        state = torch.load(path, map_location="cpu")
        
        # 检测模型的输入维度（通过第一层权重）
        if "backbone.0.weight" in state:
            model_input_dim = state["backbone.0.weight"].shape[1]
        else:
            raise RuntimeError(f"无法检测模型输入维度，检查点中缺少 'backbone.0.weight'")
        
        # 计算当前期望的特征维度
        expected_dim = 3
        if self.use_visual:
            expected_dim += self._VISUAL_DIM
        if self.use_lidar:
            expected_dim += self._LIDAR_DIM
            if self.use_lidar_summary:
                expected_dim += self._LIDAR_SUMMARY_DIM
        if self.use_scene_context:
            expected_dim += self._CONTEXT_DIM
        
        # 如果维度不匹配，尝试禁用 LiDAR 摘要特征
        if model_input_dim != expected_dim:
            if model_input_dim == expected_dim - self._LIDAR_SUMMARY_DIM:
                # 旧模型（20维），缺少 LiDAR 摘要特征（4维）
                import warnings
                warnings.warn(
                    f"检测到旧模型（{model_input_dim}维），自动禁用 LiDAR 摘要特征以兼容。"
                    f"建议重新训练模型以获得更好的性能。"
                )
                # 禁用 LiDAR 摘要特征并重新创建模型
                self.use_lidar_summary = False
                # 重新计算维度
                expected_dim = 3
                if self.use_visual:
                    expected_dim += self._VISUAL_DIM
                if self.use_lidar:
                    expected_dim += self._LIDAR_DIM
                    # 不再添加 LiDAR 摘要维度
                if self.use_scene_context:
                    expected_dim += self._CONTEXT_DIM
                # 重新创建模型
                self._model = _RichPredicateNet(expected_dim)
                self._optimizer = torch.optim.Adam(self._model.parameters(), lr=1e-3) if torch is not None else None
            else:
                raise RuntimeError(
                    f"模型维度不匹配：检查点期望 {model_input_dim} 维，"
                    f"当前模型期望 {expected_dim} 维。"
                    f"请重新训练模型或调整特征配置。"
                )
        
        # 加载状态字典
        self._model.load_state_dict(state)
