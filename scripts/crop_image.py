#!/usr/bin/env python3
"""
图片裁剪工具
可以交互式选择裁剪区域，或通过命令行参数指定裁剪区域
"""

import argparse
import cv2
import numpy as np
from pathlib import Path
import sys


def interactive_crop(image_path: str, output_path: str = None):
    """交互式裁剪：在图像上拖动鼠标选择区域"""
    img = cv2.imread(image_path)
    if img is None:
        print(f"❌ 无法读取图片: {image_path}")
        return False
    
    print("📝 使用说明：")
    print("  1. 在图像上按住鼠标左键拖动选择裁剪区域")
    print("  2. 按 'Enter' 或 'Space' 确认裁剪")
    print("  3. 按 'Esc' 或 'q' 取消")
    print("  4. 按 'r' 重置选择")
    print()
    
    # 创建窗口
    window_name = "Image Cropper - Drag to select, Enter to confirm, Esc to cancel"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1200, 800)
    
    # 裁剪状态
    drawing = False
    start_point = None
    end_point = None
    temp_img = img.copy()
    
    def mouse_callback(event, x, y, flags, param):
        nonlocal drawing, start_point, end_point, temp_img
        
        if event == cv2.EVENT_LBUTTONDOWN:
            drawing = True
            start_point = (x, y)
            end_point = (x, y)
            temp_img = img.copy()
        
        elif event == cv2.EVENT_MOUSEMOVE:
            if drawing:
                end_point = (x, y)
                temp_img = img.copy()
                cv2.rectangle(temp_img, start_point, end_point, (0, 255, 0), 2)
                # 显示坐标和尺寸
                if start_point and end_point:
                    w = abs(end_point[0] - start_point[0])
                    h = abs(end_point[1] - start_point[1])
                    cv2.putText(temp_img, f"Size: {w}x{h}", (10, 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        elif event == cv2.EVENT_LBUTTONUP:
            drawing = False
            end_point = (x, y)
    
    cv2.setMouseCallback(window_name, mouse_callback)
    
    while True:
        cv2.imshow(window_name, temp_img)
        key = cv2.waitKey(1) & 0xFF
        
        if key == 13 or key == 32:  # Enter or Space
            if start_point and end_point:
                x1, y1 = start_point
                x2, y2 = end_point
                x_min, x_max = min(x1, x2), max(x1, x2)
                y_min, y_max = min(y1, y2), max(y1, y2)
                
                if x_max > x_min and y_max > y_min:
                    cropped = img[y_min:y_max, x_min:x_max]
                    
                    if output_path is None:
                        # 自动生成输出文件名
                        input_path = Path(image_path)
                        output_path = str(input_path.parent / f"{input_path.stem}_cropped{input_path.suffix}")
                    
                    cv2.imwrite(output_path, cropped)
                    print(f"✅ 已保存裁剪后的图片: {output_path}")
                    print(f"   原始尺寸: {img.shape[1]}x{img.shape[0]}")
                    print(f"   裁剪尺寸: {cropped.shape[1]}x{cropped.shape[0]}")
                    print(f"   裁剪区域: ({x_min}, {y_min}) 到 ({x_max}, {y_max})")
                    cv2.destroyAllWindows()
                    return True
                else:
                    print("⚠️  请选择一个有效的区域")
            else:
                print("⚠️  请先选择一个区域")
        
        elif key == 27 or key == ord('q'):  # Esc or 'q'
            print("❌ 已取消裁剪")
            cv2.destroyAllWindows()
            return False
        
        elif key == ord('r'):  # Reset
            start_point = None
            end_point = None
            temp_img = img.copy()
            print("🔄 已重置选择")
    
    cv2.destroyAllWindows()
    return False


def crop_by_coordinates(image_path: str, x: int, y: int, width: int, height: int, output_path: str = None):
    """通过坐标裁剪图片"""
    img = cv2.imread(image_path)
    if img is None:
        print(f"❌ 无法读取图片: {image_path}")
        return False
    
    h, w = img.shape[:2]
    
    # 确保坐标在有效范围内
    x = max(0, min(x, w))
    y = max(0, min(y, h))
    width = max(1, min(width, w - x))
    height = max(1, min(height, h - y))
    
    cropped = img[y:y+height, x:x+width]
    
    if output_path is None:
        input_path = Path(image_path)
        output_path = str(input_path.parent / f"{input_path.stem}_cropped{input_path.suffix}")
    
    cv2.imwrite(output_path, cropped)
    print(f"✅ 已保存裁剪后的图片: {output_path}")
    print(f"   原始尺寸: {w}x{h}")
    print(f"   裁剪尺寸: {width}x{height}")
    print(f"   裁剪区域: ({x}, {y}) 到 ({x+width}, {y+height})")
    return True


def main():
    parser = argparse.ArgumentParser(description='图片裁剪工具')
    parser.add_argument('input', type=str, help='输入图片路径')
    parser.add_argument('-o', '--output', type=str, default=None, help='输出图片路径（默认：输入文件名_cropped.扩展名）')
    parser.add_argument('-x', '--x', type=int, default=None, help='裁剪起始X坐标（像素）')
    parser.add_argument('-y', '--y', type=int, default=None, help='裁剪起始Y坐标（像素）')
    parser.add_argument('-w', '--width', type=int, default=None, help='裁剪宽度（像素）')
    parser.add_argument('--height', type=int, default=None, help='裁剪高度（像素）')
    parser.add_argument('--interactive', action='store_true', help='交互式裁剪模式（默认）')
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not Path(args.input).exists():
        print(f"❌ 文件不存在: {args.input}")
        return 1
    
    # 如果提供了所有坐标参数，使用坐标模式
    if all([args.x is not None, args.y is not None, args.width is not None, args.height is not None]):
        success = crop_by_coordinates(args.input, args.x, args.y, args.width, args.height, args.output)
        return 0 if success else 1
    else:
        # 否则使用交互式模式
        success = interactive_crop(args.input, args.output)
        return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())

