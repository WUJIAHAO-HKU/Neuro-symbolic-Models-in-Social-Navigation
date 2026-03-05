#!/bin/bash
# 安装 ultralytics 和 opencv-python 的脚本
# 如果网络较慢，可以尝试使用国内镜像源

echo "尝试安装 ultralytics 和 opencv-python..."

# 方法1: 直接安装（如果网络正常）
pip install --user ultralytics opencv-python --timeout=300 || {
    echo "直接安装失败，尝试使用清华镜像源..."
    # 方法2: 使用清华镜像源
    pip install --user -i https://pypi.tuna.tsinghua.edu.cn/simple ultralytics opencv-python --timeout=300 || {
        echo "清华镜像源也失败，尝试使用阿里云镜像源..."
        # 方法3: 使用阿里云镜像源
        pip install --user -i https://mirrors.aliyun.com/pypi/simple/ ultralytics opencv-python --timeout=300 || {
            echo "所有安装方法都失败，请检查网络连接"
            exit 1
        }
    }
}

echo "安装完成！"
