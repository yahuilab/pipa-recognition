"""
琵琶识别 API 服务
FastAPI 实现，支持 Vercel 部署
"""

import os
import torch
import torch.nn as nn
import numpy as np
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import librosa
import io
import uvicorn
from typing import Dict, List, Any
import json
import tempfile
import time

# 全局变量，用于存储模型（避免重复加载）
model = None
model_loaded = False

# 创建 FastAPI 应用
app = FastAPI(
    title="琵琶音识别 API",
    description="基于深度学习的实时琵琶音识别系统",
    version="1.0.0"
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PipaNoteRecognizer(nn.Module):
    """简化版识别模型"""
    def __init__(self, num_notes=24):
        super().__init__()
        self.conv1 = nn.Conv2d(1, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.pool = nn.AdaptiveAvgPool2d((4, 8))
        self.fc1 = nn.Linear(64 * 4 * 8, 256)
        self.fc2 = nn.Linear(256, num_notes)
        self.relu = nn.ReLU()
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        x = self.relu(self.conv1(x))
        x = self.relu(self.conv2(x))
        x = self.pool(x)
        x = x.view(x.size(0), -1)
        x = self.relu(self.fc1(x))
        x = self.sigmoid(self.fc2(x))
        return x

def load_model():
    """加载模型（仅在首次请求时）"""
    global model, model_loaded

    if not model_loaded:
        try:
            # 模拟模型加载（实际项目中需要真实的模型文件）
            model = PipaNoteRecognizer()
            model.eval()

            # 如果有预训练模型，可以这样加载：
            # model_path = "models/best_model.pth"
            # if os.path.exists(model_path):
            #     model.load_state_dict(torch.load(model_path))

            model_loaded = True
            print("模型加载成功！")
        except Exception as e:
            print(f"模型加载失败: {e}")
            return False
    return True

def extract_features(audio_data: np.ndarray, sr: int = 22050) -> np.ndarray:
    """提取音频特征"""
    try:
        # 转换为频谱图
        spectrogram = librosa.feature.melspectrogram(
            y=audio_data,
            sr=sr,
            n_mels=128,
            fmax=8000
        )

        # 转换为dB
        spectrogram = librosa.power_to_db(spectrogram, ref=np.max)

        # 标准化
        spectrogram = (spectrogram - spectrogram.mean()) / (spectrogram.std() + 1e-8)

        # 添加通道维度
        spectrogram = np.expand_dims(spectrogram, axis=0)

        return torch.FloatTensor(spectrogram)
    except Exception as e:
        print(f"特征提取失败: {e}")
        return None

def format_result(model_output: torch.Tensor) -> Dict[str, Any]:
    """格式化识别结果"""
    # 找到概率最高的音符
    _, max_indices = torch.max(model_output, dim=1)

    # 音符名称
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

    result = {
        "notes": [],
        "confidence": float(torch.max(model_output).item()),
        "timestamp": time.time(),
        "format": "json"
    }

    # 处理每个时间步的预测
    for i, note_idx in enumerate(max_indices[0]):
        if note_idx < len(note_names):
            note_name = note_names[note_idx % 12]
            octave = note_idx // 12

            note_info = {
                "note": note_name,
                "octave": octave,
                "time": i * 0.1,  # 假设每帧100ms
                "confidence": float(model_output[0, i, note_idx].item())
            }

            result["notes"].append(note_info)

    return result

@app.on_event("startup")
async def startup_event():
    """服务启动时加载模型"""
    print("服务启动，准备加载模型...")
    load_model()

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "琵琶音识别 API",
        "version": "1.0.0",
        "status": "running" if model_loaded else "model_not_loaded"
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "model_loaded": model_loaded,
        "timestamp": time.time()
    }

@app.post("/recognize")
async def recognize_audio(file: UploadFile = File(...)):
    """音频识别接口"""
    try:
        # 检查模型是否加载
        if not model_loaded or model is None:
            return {"error": "模型未加载", "status": "error"}

        # 读取上传的音频文件
        audio_data = await file.read()

        # 转换为numpy数组
        audio_array = np.frombuffer(audio_data, dtype=np.float32)

        # 提取特征
        features = extract_features(audio_array)
        if features is None:
            return {"error": "特征提取失败", "status": "error"}

        # 模型推理
        with torch.no_grad():
            output = model(features)

        # 格式化结果
        result = format_result(output)

        return {
            "status": "success",
            "data": result
        }

    except Exception as e:
        print(f"识别错误: {e}")
        return {
            "status": "error",
            "error": str(e)
        }

@app.post("/recognize/score")
async def recognize_and_generate_score(file: UploadFile = File(...), format: str = "json"):
    """识别并生成乐谱"""
    try:
        # 先进行音频识别
        recognition_result = await recognize_audio(file)

        if recognition_result["status"] != "success":
            return recognition_result

        # 根据格式生成乐谱
        if format == "json":
            return recognition_result
        elif format == "musicxml":
            # TODO: 实现MusicXML生成
            return {
                "status": "success",
                "format": "musicxml",
                "message": "MusicXML生成功能开发中"
            }
        elif format == "sheet":
            # TODO: 实现简谱生成
            return {
                "status": "success",
                "format": "sheet",
                "message": "简谱生成功能开发中"
            }
        else:
            return {
                "status": "error",
                "error": f"不支持的格式: {format}"
            }

    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }

if __name__ == "__main__":
    # 本地开发运行
    uvicorn.run(app, host="0.0.0.0", port=8000)