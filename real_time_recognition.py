"""
实时琵琶音识别系统 - 主推理模块
"""

import torch
import numpy as np
import librosa
import threading
import time
from queue import Queue
import sounddevice as sd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from model_architecture import PipaNoteRecognizer, PostProcessor

class RealTimePipaRecognizer:
    """实时琵琶识别系统"""
    def __init__(self, model_path: str = None, device: str = 'cuda' if torch.cuda.is_available() else 'cpu'):
        self.device = torch.device(device)
        self.sample_rate = 22050
        self.chunk_size = 1024
        self.buffer_duration = 2.0  # 缓冲区2秒音频
        self.buffer_size = int(self.buffer_duration * self.sample_rate)

        # 初始化模型
        self.model = PipaNoteRecognizer().to(self.device)
        self.post_processor = PostProcessor()

        # 加载预训练模型
        if model_path:
            self.load_model(model_path)

        # 音频缓冲区
        self.audio_buffer = np.zeros(self.buffer_size, dtype=np.float32)
        self.buffer_index = 0

        # 控制变量
        self.is_recording = False
        self.is_running = False

        # 输出队列
        self.output_queue = Queue()

        # 谱面显示
        self.current_score_data = None
        self.score_update_callback = None

    def load_model(self, model_path: str):
        """加载预训练模型"""
        checkpoint = torch.load(model_path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        print(f"模型已加载: {model_path}")

    def start_recording(self, callback=None):
        """开始录音"""
        if self.is_recording:
            return

        self.is_recording = True
        self.score_update_callback = callback

        # 启动音频流
        self.audio_stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            blocksize=self.chunk_size,
            callback=self.audio_callback,
            dtype=np.float32
        )

        # 启动处理线程
        self.processing_thread = threading.Thread(target=self.process_audio)
        self.processing_thread.daemon = True
        self.processing_thread.start()

        self.audio_stream.start()
        print("开始录音...")

    def stop_recording(self):
        """停止录音"""
        if not self.is_recording:
            return

        self.is_recording = False
        self.audio_stream.stop()
        self.audio_stream.close()
        print("停止录音...")

    def audio_callback(self, indata, frames, time, status):
        """音频回调函数"""
        if status:
            print(f"音频流状态: {status}")

        # 将音频数据写入缓冲区（循环缓冲）
        audio_chunk = indata[:, 0]  # 取单声道
        chunk_size = len(audio_chunk)

        # 写入缓冲区
        remaining = chunk_size
        while remaining > 0:
            write_size = min(remaining, self.buffer_size - self.buffer_index)
            self.audio_buffer[self.buffer_index:self.buffer_index + write_size] = audio_chunk[:write_size]
            self.buffer_index = (self.buffer_index + write_size) % self.buffer_size
            remaining -= write_size

    def process_audio(self):
        """处理音频数据"""
        while self.is_recording:
            # 获取最新的音频块
            current_pos = self.buffer_index
            if current_pos < self.buffer_size // 2:
                # 如果当前索引在中间之前，取从当前位置到末尾
                audio_chunk = self.audio_buffer[current_pos:]
                # 取从开头到当前位置的部分
                if current_pos > 0:
                    audio_chunk = np.concatenate([audio_chunk, self.audio_buffer[:current_pos]])
            else:
                # 如果当前索引在中间之后，取从中间位置到当前位置的音频
                audio_chunk = self.audio_buffer[self.buffer_size//2:current_pos]

            if len(audio_chunk) < 1024:
                time.sleep(0.01)
                continue

            # 提取特征
            features = self.extract_features(audio_chunk)

            # 模型推理
            with torch.no_grad():
                input_tensor = torch.FloatTensor(features).unsqueeze(0).to(self.device)
                outputs = self.model(input_tensor)

                # 后处理
                score_data = self.post_processor.process_outputs(outputs)

                # 更新谱面
                self.update_score_display(score_data)

    def extract_features(self, audio: np.ndarray) -> np.ndarray:
        """提取音频特征"""
        # 转换为频谱图
        spectrogram = librosa.feature.melspectrogram(
            y=audio,
            sr=self.sample_rate,
            n_mels=128,
            fmax=8000  # 琵琶主要频率范围
        )

        # 转换为dB
        spectrogram = librosa.power_to_db(spectrogram, ref=np.max)

        # 标准化
        spectrogram = (spectrogram - spectrogram.mean()) / (spectrogram.std() + 1e-8)

        return spectrogram.T  # 转置为 (time, freq)

    def update_score_display(self, score_data: dict):
        """更新谱面显示"""
        self.current_score_data = score_data

        if self.score_update_callback:
            self.score_update_callback(score_data)

    def export_score(self, format: str = 'musicxml') -> str:
        """导出乐谱"""
        if not self.current_score_data:
            return ""

        if format == 'musicxml':
            return self.generate_musicxml()
        elif format == 'midi':
            return self.generate_midi()
        elif format == 'sheet_music':
            return self.generate_sheet_music()

    def generate_musicxml(self) -> str:
        """生成MusicXML格式的乐谱"""
        # 实现MusicXML生成逻辑
        pass

    def generate_midi(self) -> str:
        """生成MIDI文件"""
        # 实现MIDI生成逻辑
        pass

    def generate_sheet_music(self) -> str:
        """生成简谱/五线谱"""
        # 实现简谱生成逻辑
        pass


class ScoreDisplay:
    """谱面显示类"""
    def __init__(self):
        self.fig, self.ax = plt.subplots(figsize=(12, 8))
        self.ax.set_title('实时琵琶乐谱')
        self.ax.set_xlabel('时间 (秒)')
        self.ax.set_ylabel('音高')

        # 初始化空图
        self.note_plots = []
        self.chord_plots = []

    def update_score(self, score_data: dict):
        """更新谱面显示"""
        self.ax.clear()
        self.ax.set_title('实时琵琶乐谱')

        # 绘制音符
        if 'notes' in score_data:
            for note in score_data['notes']:
                y_pos = self.note_to_pitch(note['note'], note['octave'])
                circle = plt.Circle((note['time'], y_pos), 0.1,
                                  color='blue' if note['confidence'] > 0.8 else 'lightblue')
                self.ax.add_patch(circle)

        # 绘制和弦
        if 'chords' in score_data:
            for chord in score_data['chords']:
                # 绘制和弦符号
                pass

        self.ax.set_xlim(0, max(10, score_data.get('tempo', 120)))
        self.ax.set_ylim(0, 12)
        self.ax.grid(True, alpha=0.3)

        # 添加音高标签
        note_names = ['C', 'D', 'E', 'F', 'G', 'A', 'B']
        for i, note in enumerate(note_names):
            self.ax.axhline(y=i+1, color='gray', linestyle='--', alpha=0.5)

    def note_to_pitch(self, note_name: str, octave: int) -> float:
        """将音符转换为音高数值"""
        note_to_num = {'C': 0, 'D': 1, 'E': 2, 'F': 3, 'G': 4, 'A': 5, 'B': 6}
        return octave * 7 + note_to_num.get(note_name, 0)

    def show(self):
        """显示谱面"""
        plt.show()


def main():
    """测试实时识别系统"""
    recognizer = RealTimePipaRecognizer()
    display = ScoreDisplay()

    def update_callback(score_data):
        display.update_score(score_data)
        display.fig.canvas.draw()

    # 开始录音
    recognizer.start_recording(update_callback)

    # 等待用户输入
    input("按回车键停止录音...")

    recognizer.stop_recording()

    # 显示最终结果
    print("最终识别结果:")
    print(recognizer.export_score('sheet_music'))

if __name__ == "__main__":
    main()