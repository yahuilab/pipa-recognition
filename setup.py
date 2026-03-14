#!/usr/bin/env python3
"""
琵琶音识别系统 - 安装脚本
"""

from setuptools import setup, find_packages
import os

# 读取README文件
with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

# 读取requirements.txt
with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="pipa-recognition",
    version="1.0.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="基于深度学习的实时琵琶音识别系统",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/pipa-recognition",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Multimedia :: Sound/Audio :: Analysis",
        "Topic :: Education",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=6.2.0",
            "black>=22.0.0",
            "flake8>=4.0.0",
            "isort>=5.10.0",
        ],
        "mobile": [
            "flutter>=3.0.0",
        ],
        "docs": [
            "sphinx>=4.0.0",
            "sphinx-rtd-theme>=1.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "pipa-train=train_model:main",
            "pipa-recognize=real_time_recognition:main",
            "pipa-process=scripts.process_data:main",
        ],
    },
    include_package_data=True,
    package_data={
        "pipa_recognition": [
            "models/*.pth",
            "data/*.*",
        ],
    },
    zip_safe=False,
    keywords="pipa music-recognition deep-learning audio-processing chinese-music",
    project_urls={
        "Bug Reports": "https://github.com/yourusername/pipa-recognition/issues",
        "Source": "https://github.com/yourusername/pipa-recognition",
        "Documentation": "https://pipa-recognition.readthedocs.io/",
    },
)