"""
琵琶音识别系统 - 模型训练脚本
"""

import os
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from torch.utils.data import Dataset, DataLoader
import matplotlib.pyplot as plt
from tqdm import tqdm
import json
import wandb  # 用于实验跟踪

from model_architecture import PipaNoteRecognizer, calculate_model_parameters

# 全局设置
class Config:
    # 数据参数
    sample_rate = 22050
    n_mels = 128
    fmax = 8000
    duration = 10  # 每个样本的秒数

    # 模型参数
    input_dim = 128
    num_notes = 24  # 2个八度
    hidden_size = 256
    num_layers = 2

    # 训练参数
    batch_size = 32
    learning_rate = 0.001
    num_epochs = 100
    device = 'cuda' if torch.cuda.is_available() else 'cpu'

    # 数据路径
    data_dir = 'data/pipa_set'
    output_dir = 'models'

    # 检查点
    checkpoint_interval = 10
    save_best_only = True

class PipaDataset(Dataset):
    """自定义数据集类"""
    def __init__(self, data_files, annotations_file):
        self.data_files = data_files
        self.annotations = self._load_annotations(annotations_file)
        self.transform = DataTransform()

    def __len__(self):
        return len(self.data_files)

    def __getitem__(self, idx):
        # 加载音频
        audio_path = self.data_files[idx]
        audio, _ = librosa.load(audio_path, sr=Config.sample_rate)

        # 提取特征
        features = self.transform(audio)

        # 获取标注
        annotation = self.annotations[os.path.basename(audio_path)]

        return features, annotation

    def _load_annotations(self, annotation_file):
        """加载标注文件"""
        with open(annotation_file, 'r') as f:
            return json.load(f)

class DataTransform:
    """数据转换和增强"""
    def __init__(self):
        self.mel_transform = nn.Sequential(
            nn.ConstantPad1d((0, 128), 0),  # 填充到固定长度
        )

    def __call__(self, audio):
        # 提取MFCC
        mfcc = librosa.feature.mfcc(
            y=audio,
            sr=Config.sample_rate,
            n_mfcc=13
        )

        # 提取频谱特征
        spectrogram = librosa.feature.melspectrogram(
            y=audio,
            sr=Config.sample_rate,
            n_mels=Config.n_mels,
            fmax=Config.fmax
        )

        # 提取色度特征
        chroma = librosa.feature.chroma_cqt(y=audio, sr=Config.sample_rate)

        # 标准化
        mfcc = (mfcc - mfcc.mean()) / (mfcc.std() + 1e-8)
        spectrogram = (spectrogram - spectrogram.mean()) / (spectrogram.std() + 1e-8)
        chroma = (chroma - chroma.mean()) / (chroma.std() + 1e-8)

        # 堆叠特征
        features = np.stack([mfcc, spectrogram, chroma], axis=0)

        # 转换为tensor
        return torch.FloatTensor(features)

class MultiTaskLoss(nn.Module):
    """多任务损失函数"""
    def __init__(self, weights=None):
        super().__init__()
        if weights is None:
            self.weights = {
                'notes': 1.0,
                'rhythm': 0.5,
                'velocity': 0.3,
                'chords': 0.7,
                'techniques': 0.4
            }
        else:
            self.weights = weights

        # 各任务的损失函数
        self.note_loss = nn.BCEWithLogitsLoss()
        self.rhythm_loss = nn.BCEWithLogitsLoss()
        self.velocity_loss = nn.MSELoss()
        self.chord_loss = nn.BCEWithLogitsLoss()
        self.technique_loss = nn.CrossEntropyLoss()

    def forward(self, outputs, targets):
        loss = 0

        # 音符损失
        if 'notes' in targets:
            loss += self.weights['notes'] * self.note_loss(
                outputs['notes'], targets['notes']
            )

        # 节奏损失
        if 'rhythm' in targets:
            loss += self.weights['rhythm'] * self.rhythm_loss(
                outputs['rhythm'], targets['rhythm']
            )

        # 力度损失
        if 'velocity' in targets:
            loss += self.weights['velocity'] * self.velocity_loss(
                outputs['velocity'], targets['velocity']
            )

        # 和弦损失
        if 'chords' in targets:
            loss += self.weights['chords'] * self.chord_loss(
                outputs['chords'], targets['chords']
            )

        # 技巧损失
        if 'techniques' in targets:
            loss += self.weights['techniques'] * self.technique_loss(
                outputs['techniques'], targets['techniques']
            )

        return loss

class Trainer:
    """训练器类"""
    def __init__(self, model, train_loader, val_loader, config):
        self.model = model.to(config.device)
        self.train_loader = train_loader
        self.val_loader = val_loader
        self.config = config
        self.criterion = MultiTaskLoss()
        self.optimizer = optim.Adam(
            model.parameters(),
            lr=config.learning_rate,
            weight_decay=1e-5
        )
        self.scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer,
            mode='min',
            factor=0.5,
            patience=5,
            verbose=True
        )

        # 记录训练历史
        self.train_losses = []
        self.val_losses = []
        self.best_val_loss = float('inf')

        # 初始化wandb
        wandb.init(
            project="pipa-recognition",
            config=config.__dict__,
            name=f"experiment_{len(os.listdir(config.output_dir))}"
        )

    def train_epoch(self):
        """训练一个epoch"""
        self.model.train()
        total_loss = 0

        pbar = tqdm(self.train_loader, desc='Training')
        for batch_idx, (features, targets) in enumerate(pbar):
            # 移动到设备
            features = features.to(self.config.device)
            targets = {k: v.to(self.config.device) for k, v in targets.items()}

            # 前向传播
            self.optimizer.zero_grad()
            outputs = self.model(features)
            loss = self.criterion(outputs, targets)

            # 反向传播
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            self.optimizer.step()

            total_loss += loss.item()
            pbar.set_postfix({'loss': loss.item()})

        return total_loss / len(self.train_loader)

    def validate(self):
        """验证模型"""
        self.model.eval()
        total_loss = 0

        with torch.no_grad():
            for features, targets in self.val_loader:
                features = features.to(self.config.device)
                targets = {k: v.to(self.config.device) for k, v in targets.items()}

                outputs = self.model(features)
                loss = self.criterion(outputs, targets)
                total_loss += loss.item()

        return total_loss / len(self.val_loader)

    def train(self):
        """完整训练流程"""
        print(f"开始训练 - 设备: {self.config.device}")
        print(f"模型参数量: {calculate_model_parameters(self.model):,}")

        for epoch in range(self.config.num_epochs):
            # 训练
            train_loss = self.train_epoch()

            # 验证
            val_loss = self.validate()

            # 记录
            self.train_losses.append(train_loss)
            self.val_losses.append(val_loss)

            # 更新学习率
            self.scheduler.step(val_loss)

            # 记录到wandb
            wandb.log({
                'epoch': epoch,
                'train_loss': train_loss,
                'val_loss': val_loss,
                'lr': self.optimizer.param_groups[0]['lr']
            })

            # 打印进度
            print(f'Epoch {epoch+1}/{self.config.num_epochs}')
            print(f'Train Loss: {train_loss:.4f}')
            print(f'Val Loss: {val_loss:.4f}')
            print('-' * 50)

            # 保存检查点
            if (epoch + 1) % self.config.checkpoint_interval == 0:
                self.save_checkpoint(epoch, val_loss)

            # 保存最佳模型
            if val_loss < self.best_val_loss:
                self.best_val_loss = val_loss
                torch.save({
                    'epoch': epoch,
                    'model_state_dict': self.model.state_dict(),
                    'optimizer_state_dict': self.optimizer.state_dict(),
                    'val_loss': val_loss,
                    'config': self.config.__dict__
                }, os.path.join(self.config.output_dir, 'best_model.pth'))
                print(f'保存最佳模型 - Val Loss: {val_loss:.4f}')

        wandb.finish()

    def save_checkpoint(self, epoch, val_loss):
        """保存检查点"""
        checkpoint = {
            'epoch': epoch,
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'val_loss': val_loss,
            'config': self.config.__dict__,
            'train_losses': self.train_losses,
            'val_losses': self.val_losses
        }

        checkpoint_path = os.path.join(
            self.config.output_dir,
            f'checkpoint_epoch_{epoch+1}.pth'
        )
        torch.save(checkpoint, checkpoint_path)
        print(f'保存检查点: {checkpoint_path}')

    def plot_training_curves(self):
        """绘制训练曲线"""
        plt.figure(figsize=(10, 5))

        plt.subplot(1, 2, 1)
        plt.plot(self.train_losses, label='Training Loss')
        plt.plot(self.val_losses, label='Validation Loss')
        plt.xlabel('Epoch')
        plt.ylabel('Loss')
        plt.legend()
        plt.title('Training and Validation Loss')

        plt.subplot(1, 2, 2)
        plt.plot(np.array(self.train_losses) / np.array(self.val_losses))
        plt.xlabel('Epoch')
        plt.ylabel('Train/Val Loss Ratio')
        plt.title('Overfitting Analysis')

        plt.tight_layout()
        plt.savefig(os.path.join(self.config.output_dir, 'training_curves.png'))
        plt.close()

def prepare_data(config):
    """准备数据"""
    # 这里需要实现数据加载逻辑
    # 包括从PipaSet数据集加载和处理

    # 示例：创建假数据用于测试
    train_data = []  # 训练数据文件列表
    val_data = []    # 验证数据文件列表
    annotation_file = 'data/annotations.json'

    # 创建数据集
    train_dataset = PipaDataset(train_data, annotation_file)
    val_dataset = PipaDataset(val_data, annotation_file)

    # 创建数据加载器
    train_loader = DataLoader(
        train_dataset,
        batch_size=config.batch_size,
        shuffle=True,
        num_workers=4
    )

    val_loader = DataLoader(
        val_dataset,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=4
    )

    return train_loader, val_loader

def main():
    # 创建配置
    config = Config()

    # 创建输出目录
    os.makedirs(config.output_dir, exist_ok=True)

    # 准备数据
    train_loader, val_loader = prepare_data(config)

    # 创建模型
    model = PipaNoteRecognizer(
        input_dim=config.input_dim,
        num_notes=config.num_notes
    )

    # 创建训练器
    trainer = Trainer(model, train_loader, val_loader, config)

    # 开始训练
    trainer.train()

    # 绘制训练曲线
    trainer.plot_training_curves()

    print("训练完成！")

if __name__ == "__main__":
    main()