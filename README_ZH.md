# 琵琶智能识谱系统 - 云部署版

## 快速开始（5分钟部署）

### 1. 准备工作

确保你已经：
- 安装了 Python 3.8+
- 注册了 Vercel 账号（免费）
- 有 GitHub 仓库

### 2. 部署步骤

#### 步骤一：提交代码到 GitHub

```bash
# 在你的项目根目录执行
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/你的用户名/pipa-recognition.git
git push -u origin main
```

#### 步骤二：部署到 Vercel

1. 登录 [Vercel 控制台](https://vercel.com/dashboard)
2. 点击 "New Project"
3. 选择你刚创建的 GitHub 仓库
4. 点击 "Deploy"

等待几分钟，Vercel 会自动部署！

### 3. 测试 API

部署成功后，你会得到一个 URL（类似 `https://你的项目名.vercel.app`）。

#### 测试服务状态

```bash
curl https://你的项目名.vercel.app/health
```

#### 测试音频识别

使用 Python 测试：

```python
import requests
import json

# 替换成你的 Vercel URL
url = "https://你的项目名.vercel.app/recognize"

# 准备音频文件（WAV格式）
with open("test_audio.wav", "rb") as f:
    files = {"file": f}
    response = requests.post(url, files=files)

print(response.json())
```

## 项目结构说明

```
项目根目录/
├── api/                    # API 代码
│   ├── app.py            # FastAPI 应用
│   └── requirements.txt  # Python 依赖
├── models/               # 模型文件
├── src/                  # 其他源码
├── vercel.json          # Vercel 部署配置
└── README_ZH.md         # 本文档
```

## 本地开发

### 1. 安装依赖

```bash
pip install -r api/requirements.txt
```

### 2. 运行本地服务器

```bash
cd api
python app.py
```

访问 http://localhost:8000 查看 API。

### 3. API 文档

访问 http://localhost:8000/docs 查看 Swagger 文档。

## 接口说明

### 1. 健康检查

```
GET /health
```

响应：
```json
{
    "status": "healthy",
    "model_loaded": true,
    "timestamp": 1641234567.89
}
```

### 2. 音频识别

```
POST /recognize
Content-Type: multipart/form-data
```

参数：`file`（音频文件，WAV格式）

响应：
```json
{
    "status": "success",
    "data": {
        "notes": [
            {
                "note": "C",
                "octave": 4,
                "time": 0.1,
                "confidence": 0.95
            }
        ],
        "confidence": 0.95,
        "timestamp": 1641234567.89,
        "format": "json"
    }
}
```

### 3. 生成乐谱

```
POST /recognize/score?format=xxx
```

支持格式：
- `json`: 返回识别结果
- `musicxml`: 生成 MusicXML 格式（开发中）
- `sheet`: 生成简谱（开发中）

## 常见问题

### Q: Vercel 部署失败怎么办？
A: 查看 Vercel 控制台的构建日志，通常会有详细错误信息。

### Q: 如何更新 API？
A: 提交新代码到 GitHub，Vercel 会自动重新部署。

### Q: 如何添加自定义域名？
A: 在 Vercel 控制台的 "Settings" -> "Domains" 中添加。

### Q: API 限制？
A: Vercel 免费版有请求限制，升级到 Pro 可以获得更高限制。

## 移动端集成

Flutter APP 调用 API 示例：

```dart
import 'package:http/http.dart' as http;
import 'dart:io';

Future<Map<String, dynamic>> recognizeAudio(File audioFile) async {
  var url = Uri.parse('https://你的项目名.vercel.app/recognize');
  var request = http.MultipartRequest('POST', url);
  request.files.add(await http.MultipartFile.fromPath('file', audioFile.path));

  var response = await request.send();
  return await response.stream.bytesToString().then((value) => json.decode(value));
}
```

## 下一步

1. **上传真实模型**：将训练好的 `best_model.pth` 放到 `models/` 目录
2. **完善乐谱生成**：实现 MusicXML 和简谱生成功能
3. **性能优化**：添加缓存、请求限流等
4. **监控日志**：使用 Vercel Analytics 监控 API 使用情况

---

祝你竞赛顺利！如有问题，请随时提问。